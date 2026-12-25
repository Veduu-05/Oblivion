from concurrent.futures import ThreadPoolExecutor

from alembic import command
from alembic.config import Config
from conftest import CHALLENGE, COMPANY, PROPOSAL, Client
from sqlalchemy import text

from app.core.db import engine
from app.main import app


def test_unverified_company_can_draft_but_not_publish(join, admin):
    owner = join("owner", COMPANY)
    draft = owner.api("POST", "/challenges", CHALLENGE, 201)
    assert draft["status"] == "draft"
    owner.api("POST", f"/challenges/{draft['id']}/status", {"status": "published"}, 403)
    for stranger in (Client(app), join("ana")):
        stranger.api("GET", f"/challenges/{draft['slug']}", status=404)
        assert stranger.api("GET", "/challenges")["total"] == 0


def test_unconfirmed_email_cannot_write(join, challenge):
    ana = join("ana", confirm=False)
    ana.api("POST", f"/challenges/{challenge['id']}/proposals", PROPOSAL, 403)
    ana.api("POST", "/organizations", COMPANY | {"name": "Ana Works"}, 403)


def test_other_companies_see_and_change_nothing(join, company, challenge):
    rival = join("rival", COMPANY | {"name": "Rival Works"})
    org = company.api("GET", "/users/me")["organization"]["id"]
    rival.api("PATCH", f"/challenges/{challenge['id']}", CHALLENGE, 404)
    rival.api("POST", f"/challenges/{challenge['id']}/status", {"status": "paused"}, 404)
    rival.api("GET", f"/organizations/{org}/proposals", status=404)
    rival.api("GET", f"/organizations/{org}/challenges", status=404)
    rival.api("PATCH", f"/admin/organizations/{org}/verification", {"status": "rejected"}, 403)

    ana, bo = join("ana"), join("bo")
    proposal = ana.api("POST", f"/challenges/{challenge['id']}/proposals", PROPOSAL, 201)
    for outsider in (rival, bo):
        outsider.api("PATCH", f"/proposals/{proposal['id']}/status", {"status": "accepted"}, 404)
    ana.api("PATCH", f"/proposals/{proposal['id']}/status", {"status": "accepted"}, 403)
    company.api("PATCH", f"/proposals/{proposal['id']}/status", {"status": "withdrawn"}, 403)
    assert bo.api("GET", "/users/me/proposals") == []


def test_proposal_lifecycle(join, company, challenge):
    path = f"/challenges/{challenge['id']}/proposals"
    company.api("POST", path, PROPOSAL, 403)  # not on your own challenge
    ana = join("ana")
    sent = ana.api("POST", path, PROPOSAL, 201)
    ana.api("POST", path, PROPOSAL, 409)
    status = f"/proposals/{sent['id']}/status"
    company.api("PATCH", status, {"status": "accepted", "feedback": "Start Monday"}, 200)
    mine = ana.api("GET", "/users/me/proposals")[0]
    assert (mine["status"], mine["organization_feedback"]) == ("accepted", "Start Monday")
    company.api("PATCH", status, {"status": "rejected"}, 409)
    company.api("PATCH", status, {"status": "under_review"}, 200)
    ana.api("PATCH", status, {"status": "withdrawn"}, 200)
    company.api("PATCH", status, {"status": "under_review"}, 409)
    ana.api("POST", path, PROPOSAL, 201)  # withdrawing frees the slot
    company.api("POST", f"/challenges/{challenge['id']}/status", {"status": "paused"}, 200)
    join("bo").api("POST", path, PROPOSAL, 404)


def test_parallel_proposals_create_one(join, challenge):
    ana = join("ana")
    send = lambda _: ana.post(f"/api/v1/challenges/{challenge['id']}/proposals", json=PROPOSAL).status_code  # noqa: E731
    with ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(send, range(4))) == [201, 409, 409, 409]


def test_takedown_and_lost_verification_hide_challenges(company, admin, challenge):
    org = company.api("GET", "/users/me")["organization"]["id"]
    admin.api("PATCH", f"/admin/organizations/{org}/verification", {"status": "rejected"}, 200)
    Client(app).api("GET", f"/challenges/{challenge['slug']}", status=404)
    company.api("POST", f"/organizations/{org}/verification", COMPANY, 200)
    admin.api("PATCH", f"/admin/organizations/{org}/verification", {"status": "verified"}, 200)
    Client(app).api("GET", f"/challenges/{challenge['slug']}", status=200)

    path = f"/challenges/{challenge['id']}/status"
    admin.api("POST", path, {"status": "archived"}, 200)
    company.api("POST", path, {"status": "published"}, 409)
    with engine.connect() as db:
        actions = db.execute(text("SELECT action FROM audit_logs ORDER BY created_at")).scalars().all()
    assert actions[-1] == "challenge.taken_down" and actions.count("organization.verification") == 3


def test_search_filters_bookmarks_and_matches(join, company, challenge):
    second = company.api("POST", "/challenges", CHALLENGE | {
        "title": "Recover heat from dye baths", "category": "Energy", "skills": ["C++", "Thermodynamics"]}, 201)
    company.api("POST", f"/challenges/{second['id']}/status", {"status": "published"}, 200)
    ana = join("ana", skills=("python", "c++"))

    def titles(query):
        return [c["title"] for c in ana.api("GET", f"/challenges?{query}", status=200)["items"]]

    assert titles("q=how do I recover some heat")[0] == second["title"]
    assert titles("q=zzqx") == [] and titles("q=the") == [] and titles("q=' %26 | ! (") == []
    assert titles("category=Energy") == [second["title"]] and len(titles("size=1&page=2")) == 1
    ana.api("GET", "/challenges?status=draft", status=422)
    ana.api("GET", "/challenges?size=1000", status=422)

    ana.api("PUT", f"/challenges/{second['id']}/bookmark", status=204)
    ana.api("PUT", f"/challenges/{second['id']}/bookmark", status=204)
    assert titles("saved=true") == [second["title"]]
    assert ana.api("GET", f"/challenges/{second['slug']}")["saved"]
    assert not Client(app).api("GET", f"/challenges/{second['slug']}")["saved"]
    ana.api("DELETE", f"/challenges/{second['id']}/bookmark", status=204)
    assert titles("saved=true") == []

    assert {c["title"] for c in ana.api("GET", "/users/me/matches")} == {challenge["title"], second["title"]}
    ana.api("POST", f"/challenges/{second['id']}/proposals", PROPOSAL, 201)
    assert [c["title"] for c in ana.api("GET", "/users/me/matches")] == [challenge["title"]]
    assert join("bo", skills=("C",)).api("GET", "/users/me/matches") == []


def test_one_company_per_account_and_unique_names(join, company):
    company.api("POST", "/organizations", COMPANY | {"name": "Second"}, 409)
    join("ana").api("POST", "/organizations", COMPANY | {"name": "TEST forge"}, 409)
    join("bo").api("POST", "/organizations", COMPANY | {"name": "Bo", "website": "javascript:alert(1)"}, 422)


def test_models_match_the_migration_and_it_reverses():
    from sqlalchemy import inspect

    from app.models import Base

    found = inspect(engine)
    for table in Base.metadata.sorted_tables:
        assert {c.name for c in table.columns} <= {c["name"] for c in found.get_columns(table.name)}, table.name
    command.downgrade(Config("alembic.ini"), "base")
    command.upgrade(Config("alembic.ini"), "head")


def test_changes_are_requested_and_resubmitted(join, company, challenge):
    ana, bo = join("ana"), join("bo")
    path = f"/challenges/{challenge['id']}/proposals"
    sent = ana.api("POST", path, PROPOSAL, 201)
    proposal, status = f"/proposals/{sent['id']}", f"/proposals/{sent['id']}/status"
    better = PROPOSAL | {"title": "Ceramic seal, tested at 900 C", "estimated_timeline": "5 weeks"}
    ana.api("PUT", proposal, better, 409)  # nobody asked for changes yet
    company.api("PATCH", status, {"status": "needs_changes", "feedback": "  "}, 422)
    ana.api("PATCH", status, {"status": "needs_changes", "feedback": "Mine"}, 403)
    company.api("PATCH", status, {"status": "needs_changes", "feedback": "How hot can it get?"}, 200)
    for decision in ("accepted", "rejected", "needs_changes"):
        company.api("PATCH", status, {"status": decision, "feedback": "x"}, 409)
    ana.api("POST", path, PROPOSAL, 409)  # still the same proposal, not a second one

    for outsider in (bo, company):
        outsider.api("PUT", proposal, better, 404)
    ana.api("PUT", proposal, better | {"approach": "Too short"}, 422)
    ana.api("PUT", proposal, better, 200)
    ana.api("PUT", proposal, better, 409)
    org = company.api("GET", "/users/me")["organization"]["id"]
    [seen] = company.api("GET", f"/organizations/{org}/proposals", status=200)
    assert seen | better == seen and seen["id"] == sent["id"]
    assert (seen["status"], seen["organization_feedback"]) == ("submitted", "How hot can it get?")
    company.api("PATCH", status, {"status": "needs_changes", "feedback": "And the cost?"}, 200)
    ana.api("PUT", proposal, better, 200)
    company.api("PATCH", status, {"status": "accepted"}, 200)
    ana.api("PUT", proposal, better, 409)


def test_a_request_for_changes_can_end_without_a_new_version(join, company, challenge):
    ana, bo = join("ana"), join("bo")
    ask = {"status": "needs_changes", "feedback": "Add a budget"}
    path = f"/challenges/{challenge['id']}/proposals"
    first, second = (p.api("POST", path, PROPOSAL, 201)["id"] for p in (ana, bo))
    for proposal in (first, second):
        company.api("PATCH", f"/proposals/{proposal}/status", ask, 200)
    company.api("PATCH", f"/proposals/{first}/status", {"status": "under_review"}, 200)
    ana.api("PUT", f"/proposals/{first}", PROPOSAL, 409)
    company.api("PATCH", f"/proposals/{first}/status", ask, 200)
    ana.api("PATCH", f"/proposals/{first}/status", {"status": "withdrawn"}, 200)
    ana.api("PUT", f"/proposals/{first}", PROPOSAL, 409)

    company.api("POST", f"/challenges/{challenge['id']}/status", {"status": "paused"}, 200)
    bo.api("PUT", f"/proposals/{second}", PROPOSAL, 200)  # the company is still waiting for this one
    company.api("PATCH", f"/proposals/{second}/status", ask, 200)
    company.api("POST", f"/challenges/{challenge['id']}/status", {"status": "archived"}, 200)
    bo.api("PUT", f"/proposals/{second}", PROPOSAL, 409)
