from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import CHALLENGE, COMPANY, PROPOSAL, Client
from sqlalchemy import text

from app.core.db import engine
from app.main import app
from app.routes import projects


def accept(company, challenge, contributor) -> str:
    """Send and accept a proposal. Returns the proposal's status path."""
    sent = contributor.api("POST", f"/challenges/{challenge['id']}/proposals", PROPOSAL, 201)
    path = f"/proposals/{sent['id']}/status"
    company.api("PATCH", path, {"status": "accepted"}, 200)
    return path


@pytest.fixture
def ana(join, company, challenge):
    client = join("ana")
    client.accepted = accept(company, challenge, client)
    return client


@pytest.fixture
def room(ana) -> str:
    return f"/projects/{ana.api('GET', '/projects', status=200)[0]['id']}"


def bodies(client, path: str) -> list[str]:
    return [m["body"] for m in client.api("GET", path, status=200)]


def test_only_the_company_and_accepted_people_get_in(join, company, admin, challenge, ana, room):
    note = ana.api("POST", f"{room}/messages", {"body": "Hello"}, 201)
    step = ana.api("POST", f"{room}/milestones", {"title": "First sample"}, 201)
    waiting = join("bo")
    waiting.api("POST", f"/challenges/{challenge['id']}/proposals", PROPOSAL, 201)
    rival = join("rival", COMPANY | {"name": "Rival Works"})
    for outsider, status in ((waiting, 404), (rival, 404), (admin, 404), (Client(app), 401)):
        for method, path, body in (
            ("GET", "", None), ("GET", "/messages", None), ("POST", "/messages", {"body": "x"}),
            ("PATCH", "/status", {"status": "completed"}), ("POST", "/milestones", {"title": "Mine"}),
            ("PATCH", f"/milestones/{step['id']}", {"status": "done"}), ("DELETE", f"/milestones/{step['id']}", None),
        ):
            outsider.api(method, room + path, body, status)
    assert waiting.api("GET", "/projects") == rival.api("GET", "/projects") == admin.api("GET", "/projects") == []

    seen = company.api("GET", room, status=200)
    assert [p["full_name"] for p in seen["contributors"]] == ["Ana"] and seen["is_company"]
    assert not ana.api("GET", room)["is_company"] and "@" not in str(seen)
    assert company.api("GET", f"{room}/messages")[0] == note | {"mine": False} and note["mine"]


def test_undoing_an_acceptance_closes_the_door(company, ana, room):
    ana.api("POST", f"{room}/messages", {"body": "Hello"}, 201)
    company.api("PATCH", ana.accepted, {"status": "under_review"}, 200)
    ana.api("GET", room, status=404)
    ana.api("POST", f"{room}/messages", {"body": "Still here"}, 404)
    assert bodies(company, f"{room}/messages") == ["Hello"]
    company.api("PATCH", ana.accepted, {"status": "accepted"}, 200)
    assert bodies(ana, f"{room}/messages") == ["Hello"]


def test_everyone_accepted_shares_one_workspace(join, company, challenge, ana, room):
    company.api("PATCH", f"{room}/status", {"status": "completed"}, 200)
    bo = join("bo")
    accept(company, challenge, bo)
    seen = bo.api("GET", room, status=200)
    assert [p["full_name"] for p in seen["contributors"]] == ["Ana", "Bo"] and len(company.api("GET", "/projects")) == 1
    assert seen["status"] == "active", "someone new can't work in a finished workspace"


def test_accepting_two_people_at_once(join, company, challenge):
    people = [join(name) for name in ("ana", "bo", "cy")]
    paths = [f"/proposals/{p.api('POST', f'/challenges/{challenge["id"]}/proposals', PROPOSAL, 201)['id']}/status"
             for p in people]
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda path: company.api("PATCH", path, {"status": "accepted"}, 200), paths))
    assert len({p.api("GET", "/projects", status=200)[0]["id"] for p in people}) == 1


def test_messages_page_both_ways(company, ana, room):
    path = f"{room}/messages"
    sent = [(ana if i % 2 else company).api("POST", path, {"body": f" m{i} "}, 201) for i in range(5)]
    assert bodies(ana, path) == ["m0", "m1", "m2", "m3", "m4"]
    assert bodies(ana, f"{path}?size=2") == ["m3", "m4"]
    assert bodies(ana, f"{path}?size=2&before={sent[3]['id']}") == ["m1", "m2"]
    assert bodies(ana, f"{path}?size=2&after={sent[0]['id']}") == ["m1", "m2"]
    assert bodies(ana, f"{path}?after={sent[4]['id']}") == []
    ana.api("GET", f"{path}?after={room.split('/')[-1]}", status=404)
    for bad in ("", "   ", "x" * 4001):
        ana.api("POST", path, {"body": bad}, 422)
    assert ana.api("GET", "/projects")[0]["last_message_at"] == sent[4]["created_at"]


def test_a_reader_never_misses_a_message(company, ana, room):
    """Two people write at once while a third request keeps asking for what came after the last one seen."""
    path = f"{room}/messages"
    last = ana.api("POST", path, {"body": "start"}, 201)["id"]
    seen = []
    with ThreadPoolExecutor(4) as pool:
        writes = [pool.submit((ana, company)[i % 2].api, "POST", path, {"body": str(i)}, 201) for i in range(30)]
        while not all(w.done() for w in writes) or len(seen) < 30:
            new = company.api("GET", f"{path}?after={last}", status=200)
            if not new and all(w.done() for w in writes):
                break
            seen += [m["body"] for m in new]
            last = new[-1]["id"] if new else last
    assert sorted(seen, key=int) == [str(i) for i in range(30)]


def test_milestones(company, ana, room, monkeypatch):
    path = f"{room}/milestones"
    later = ana.api("POST", path, {"title": "Pilot", "due_date": "2027-03-01"}, 201)
    company.api("POST", path, {"title": "Someday"}, 201)
    company.api("POST", path, {"title": "Site visit", "due_date": "2027-01-15"}, 201)
    ana.api("POST", path, {"title": "Bad", "due_date": "soon"}, 422)
    assert [m["title"] for m in ana.api("GET", room)["milestones"]] == ["Site visit", "Pilot", "Someday"]
    assert company.api("PATCH", f"{path}/{later['id']}", {"status": "done"}, 200)["status"] == "done"
    ana.api("PATCH", f"{path}/{later['id']}", {"status": "lost"}, 422)
    monkeypatch.setattr(projects, "MILESTONES", 3)
    ana.api("POST", path, {"title": "One too many"}, 409)
    ana.api("DELETE", f"{path}/{later['id']}", status=204)
    ana.api("DELETE", f"{path}/{later['id']}", status=404)


def test_a_milestone_of_another_workspace_is_out_of_reach(join, company, ana, room):
    second = company.api("POST", "/challenges", CHALLENGE | {"title": "Recover heat from dye baths"}, 201)
    company.api("POST", f"/challenges/{second['id']}/status", {"status": "published"}, 200)
    bo = join("bo")
    accept(company, second, bo)
    other = f"/projects/{bo.api('GET', '/projects')[0]['id']}"
    step = bo.api("POST", f"{other}/milestones", {"title": "Private"}, 201)
    note = bo.api("POST", f"{other}/messages", {"body": "Private"}, 201)
    ana.api("PATCH", f"{room}/milestones/{step['id']}", {"status": "done"}, 404)
    ana.api("DELETE", f"{room}/milestones/{step['id']}", status=404)
    ana.api("GET", f"{room}/messages?after={note['id']}", status=404)


def test_a_finished_workspace_is_read_only(company, ana, room):
    ana.api("POST", f"{room}/messages", {"body": "Done"}, 201)
    ana.api("PATCH", f"{room}/status", {"status": "completed"}, 403)
    company.api("PATCH", f"{room}/status", {"status": "completed"}, 200)
    ana.api("POST", f"{room}/messages", {"body": "More"}, 409)
    company.api("POST", f"{room}/milestones", {"title": "More"}, 409)
    assert bodies(ana, f"{room}/messages") == ["Done"]
    company.api("PATCH", f"{room}/status", {"status": "active"}, 200)
    ana.api("POST", f"{room}/messages", {"body": "More"}, 201)


def test_upgrade_opens_workspaces_for_earlier_acceptances(company, ana):
    from alembic import command
    from alembic.config import Config

    command.downgrade(Config("alembic.ini"), "0002")
    command.upgrade(Config("alembic.ini"), "head")
    assert len(ana.api("GET", "/projects", status=200)) == len(company.api("GET", "/projects", status=200)) == 1
    with engine.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM project_members")) == 1
