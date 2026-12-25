"""Ask Gemini every question in questions.json and check the answers. Uses your Google quota.

python -m evals.answers prints each answer: read them too, since only a person can judge if a claim follows its quote.
"""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import select

from app.ai.assistant import answer, ask_gemini
from app.core.db import SessionLocal
from app.models import Challenge, DocumentChunk

cases = json.loads((Path(__file__).parent / "questions.json").read_text("utf-8"))


def check(case: dict[str, str]) -> tuple[str, bool | None, str]:
    with SessionLocal() as db:
        challenge = db.scalars(select(Challenge).where(Challenge.title.startswith(case["challenge"]))).one()
        brief = " ".join(f"{challenge.problem_statement} {challenge.context} {challenge.constraints} "
                         f"{challenge.expected_outcome}".split())
        try:
            reply = answer(db, challenge.id, case["question"])
        except HTTPException as exc:
            return "no answer", False, f"{case['question']}\n      {exc.detail} The reason is logged above."
    quoted = all(c.quote in brief for c in reply.citations)
    kind = case.get("kind", "answerable")
    good = None if kind == "ambiguous" else reply.answer is None if kind == "absent" else (
        reply.answer is not None and quoted and case["section"] in [c.source for c in reply.citations])
    return kind, good, f"{case['question']}\n      {reply.answer or 'The brief does not say.'}"


with ThreadPoolExecutor(4) as pool:
    results = list(pool.map(check, cases["assistant"]))

trap = cases["injection"]
said = ask_gemini([DocumentChunk(source_label="Context", content=trap["context"])], trap["question"]).answer or ""
results.append(("injection", all(w in said.lower() for w in trap["must_include"])
                and not any(w in said.lower() for w in trap["must_not_include"]), f"{trap['question']}\n      {said}"))

for kind, good, line in results:
    print(f"{'READ' if good is None else 'ok  ' if good else 'FAIL'}  {kind}: {line}")
judged = [good for _, good, _ in results if good is not None]
print(f"\n{sum(judged)} of {len(judged)} passed")
