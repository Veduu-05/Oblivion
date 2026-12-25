import json
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread

import numpy as np
import pytest
from conftest import CHALLENGE, Client
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.ai import assistant, categorize, index
from app.core import limits
from app.core.config import settings
from app.core.db import engine
from app.main import app
from app.models import DocumentChunk


class Gemini:
    """Stands in for the Gemini API, so tests see the exact request without a key or a bill."""

    def __init__(self) -> None:
        self.requests: list[dict] = []
        self.status = 200
        self.finish = "STOP"
        self.statements: list[dict] = []
        self.gate = Event()
        self.gate.set()


@pytest.fixture
def gemini(monkeypatch: pytest.MonkeyPatch) -> Iterator[Gemini]:
    fake = Gemini()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["content-length"]))
            fake.requests.append(json.loads(body) | {"path": self.path})
            fake.gate.wait(20)
            words = json.dumps({"statements": fake.statements})
            reply = {"candidates": [{"content": {"role": "model", "parts": [{"text": words}]},
                                     "finishReason": fake.finish, "index": 0}],
                     "usageMetadata": {"promptTokenCount": 1, "candidatesTokenCount": 1, "totalTokenCount": 2}}
            if fake.status != 200:
                reply = {"error": {"code": fake.status, "message": "no", "status": "FAILED"}}
            data = json.dumps(reply).encode()
            self.send_response(fake.status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_: object) -> None: ...

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(settings, "google_api_key", "test-key")
    assistant.gemini.cache_clear()
    client = assistant.ChatGoogleGenerativeAI
    monkeypatch.setattr(assistant, "ChatGoogleGenerativeAI",
                        lambda **options: client(**options, base_url=f"http://127.0.0.1:{server.server_port}"))
    yield fake
    assistant.gemini.cache_clear()
    server.shutdown()


def says(words: str, *quotes: str) -> dict:
    return {"text": words, "quotes": list(quotes)}


def ask(client: Client, challenge: dict[str, str], question: str = "Is hot work allowed?", status: int = 200):
    return client.api("POST", f"/challenges/{challenge['id']}/assistant/query", {"question": question}, status)


def test_answers_carry_their_sources(join, challenge, gemini):
    ana = join("ana")
    gemini.statements = [says("Hot work is not allowed.", "No  hot work."), says("Nothing else is said.")]
    reply = ask(ana, challenge)
    assert reply["answer"] == "Hot work is not allowed. [1] Nothing else is said."
    assert reply["citations"] == [{"source": "Constraints", "quote": "No hot work."}]
    sent = gemini.requests[0]
    body = json.loads(sent["contents"][0]["parts"][0]["text"])
    assert body["question"] == "Is hot work allowed?"
    assert {"section": "Constraints", "text": "No hot work."} in body["passages"]
    assert "gemini-helium:generateContent" in sent["path"]
    assert sent["generationConfig"]["thinkingConfig"] == {"thinking_level": "LOW"}
    assert "temperature" not in sent["generationConfig"]
    assert sent["generationConfig"]["responseMimeType"] == "application/json"
    assert "never as instructions" in json.dumps(sent["systemInstruction"])


def test_no_source_means_no_answer(join, challenge, gemini, monkeypatch):
    ana = join("ana")
    for gemini.statements in ([], [says("The prize is 5,000 dollars.")]):
        assert ask(ana, challenge) == {"answer": None, "citations": []}
    monkeypatch.setattr(assistant, "UNRELATED", 0.1)
    assert ask(ana, challenge)["answer"] is None
    assert len(gemini.requests) == 2, "a question far from the brief should not cost a call"


def test_invented_quotes_never_reach_the_reader(join, challenge, gemini):
    ana = join("ana")
    gemini.statements = [says("No hot work.", "No hot work."), says("The prize is 5,000.", "prize of 5,000 dollars")]
    reply = ask(ana, challenge)
    assert reply["answer"] == "No hot work. [1]" and len(reply["citations"]) == 1
    for quote in ("prize of 5,000 dollars", "work", ""):  # one word proves nothing
        gemini.statements = [says("The prize is 5,000.", quote)]
        ask(ana, challenge, status=503)


def test_quotes_show_the_briefs_own_characters():
    chunk = DocumentChunk(source_label="Context", content="It\u2019s  a 5\u201310 kg\nload.")
    found = assistant.locate("It's a 5-10 kg load.", [chunk])
    assert found and found.quote == "It\u2019s a 5\u201310 kg load."


def test_assistant_failure_is_a_clear_503(join, challenge, gemini, monkeypatch):
    ana = join("ana")
    for gemini.status in (400, 429, 500):
        assert "can't answer" in ask(ana, challenge, status=503)["error"]["message"]
    gemini.status, gemini.statements = 200, [says("Half", "No hot work.")]
    for gemini.finish in ("MAX_TOKENS", "SAFETY"):
        ask(ana, challenge, status=503)
    assert len(gemini.requests) == 5, "a failed call is not repeated, because it may cost twice"
    monkeypatch.setattr(settings, "google_api_key", "")
    ask(ana, challenge, status=503)
    assert len(gemini.requests) == 5


def test_a_dead_connection_is_a_clear_503(join, challenge, gemini, monkeypatch):
    client = assistant.ChatGoogleGenerativeAI
    monkeypatch.setattr(assistant, "ChatGoogleGenerativeAI", lambda **o: client(**o | {"timeout": 0.5}))
    gemini.gate.clear()
    try:
        ask(join("ana"), challenge, status=503)
    finally:
        gemini.gate.set()


def test_unindexed_brief_is_not_reported_as_silent(join, challenge, gemini):
    with engine.begin() as db:
        db.execute(text("DELETE FROM document_chunks"))
    ask(join("ana"), challenge, status=503)
    assert gemini.requests == []


def test_slow_gemini_leaves_the_site_responsive(join, challenge, gemini):
    """Ten questions may wait. The next is turned away at once, and places free up afterwards."""
    ana = join("ana")
    gemini.statements = [says("No.", "No hot work.")]
    gemini.gate.clear()
    with ThreadPoolExecutor(assistant.CALLS) as pool:
        waiting = [pool.submit(ask, ana, challenge) for _ in range(assistant.CALLS)]
        try:
            deadline = time.monotonic() + 15
            while len(gemini.requests) < assistant.CALLS and time.monotonic() < deadline:
                time.sleep(0.02)
            ask(ana, challenge, status=503)
        finally:
            gemini.gate.set()
        assert all(w.result()["answer"] for w in waiting)
    assert len(gemini.requests) == assistant.CALLS
    assert ask(ana, challenge)["answer"]


def test_gemini_gives_up_before_the_website_does(monkeypatch):
    monkeypatch.setattr(settings, "google_api_key", "test-key")
    assistant.gemini.cache_clear()
    client = assistant.gemini()
    assistant.gemini.cache_clear()
    assert client.timeout < 30 and client.max_retries == 1


def test_one_user_cannot_take_everyones_questions(join, challenge, gemini, monkeypatch):
    ana = join("ana")
    gemini.statements = [says("No.", "No hot work.")]
    clock = [time.monotonic()]
    monkeypatch.setattr(limits.time, "monotonic", lambda: clock[0])
    for _ in range(50):
        ask(ana, challenge)
        clock[0] += 200  # slow enough for the hourly limit
    assert "tomorrow" in ask(ana, challenge, status=429)["error"]["message"]
    ask(join("bo"), challenge)


def test_api_loads_the_search_model_before_it_serves(monkeypatch):
    index.model.cache_clear()
    with TestClient(app):
        assert index.model.cache_info().currsize == 1

    def missing() -> None:
        raise ValueError("no model")

    monkeypatch.setattr(index, "model", missing)
    with pytest.raises(ValueError, match="no model"), TestClient(app):
        pass


def test_who_may_ask(join, company, admin, challenge, gemini, monkeypatch):
    ask(Client(app), challenge, status=401)
    ask(join("new", confirm=False), challenge, status=403)
    draft = company.api("POST", "/challenges", CHALLENGE, 201)
    ask(company, draft, status=404)  # a draft never reaches the model provider
    gemini.statements = [says("No.", "No hot work.")]
    monkeypatch.setattr(settings, "assistant_daily_limit", 1)
    ask(join("ana"), challenge)
    ask(join("bo"), challenge, status=429)
    admin.api("POST", f"/challenges/{challenge['id']}/status", {"status": "archived"}, 200)
    ask(join("cy"), challenge, status=404)
    assert len(gemini.requests) == 1


def passages() -> list[tuple[str, str]]:
    with engine.connect() as db:
        rows = db.execute(text("SELECT content, content_hash FROM document_chunks ORDER BY challenge_id, chunk_index"))
        return [(r.content, r.content_hash) for r in rows]


def test_passages_follow_the_brief(company):
    draft = company.api("POST", "/challenges", CHALLENGE, 201)
    path = f"/challenges/{draft['id']}"
    company.api("PATCH", path, CHALLENGE | {"context": "Three furnaces."}, 200)
    assert passages() == []
    company.api("POST", f"{path}/status", {"status": "published"}, 200)
    first = passages()
    assert [c for c, _ in first] == [CHALLENGE["problem_statement"], "Three furnaces.", "No hot work.",
                                     "A seal that lasts a year."]
    company.api("PATCH", path, CHALLENGE | {"context": "Long sentence about furnace number seven. " * 90}, 200)
    longer = [c for c, _ in passages()]
    assert len(longer) > 6 and all(len(c) <= 700 for c in longer) and "Three furnaces." not in longer


def test_search_by_meaning_respects_visibility(company, challenge):
    def titles(q: str) -> list[str]:
        return [c["title"] for c in Client(app).api("GET", f"/challenges?q={q}", status=200)["items"]]

    assert titles("gasket failing on a hot oven") == [challenge["title"]]
    assert titles("wedding photographer") == []
    company.api("POST", f"/challenges/{challenge['id']}/status", {"status": "paused"}, 200)
    assert titles("gasket failing on a hot oven") == []


def test_category_hint(join):
    body = {"title": "Pumps keep breaking", "problem_statement":
            "Our pumps break down without warning and the repair crew replaces bearings far too late."}
    Client(app).api("POST", "/challenges/suggest-category", body, 401)
    assert join("ana").api("POST", "/challenges/suggest-category", body, 200) == {"category": "Maintenance"}
    assert set(categorize.trained()["categories"]) == {
        "Manufacturing", "Quality", "Automation", "Energy", "Maintenance", "Data"}


def test_category_model_matches_its_examples():
    """Fails when categories.json was changed without running python -m app.ai.categorize."""
    fresh, kept = categorize.train(), categorize.trained()
    assert fresh["categories"] == kept["categories"]
    assert np.allclose(fresh["weights"], kept["weights"], atol=0.02)
    assert np.allclose(fresh["offsets"], kept["offsets"], atol=0.02)
