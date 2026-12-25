from concurrent.futures import ThreadPoolExecutor

from conftest import COMPANY, PROPOSAL
from test_projects import accept, ana, room  # noqa: F401


def alerts(client, only_new: bool = True) -> list[tuple]:
    return [(n["type"], n["payload"].get("name"), n["payload"].get("count"))
            for n in client.api("GET", "/notifications", status=200) if not (only_new and n["read_at"])]


def unread(client) -> int:
    count = client.api("GET", "/notifications/unread", status=200)["unread"]
    assert count == client.api("GET", "/users/me", status=200)["unread"]
    return count


def see_all(client) -> None:
    newest = client.api("GET", "/notifications", status=200)[0]["created_at"]
    assert client.api("POST", "/notifications/read", {"up_to": newest}, 200) == {"unread": 0}


def test_proposals_and_decisions(join, company, challenge):
    see_all(company)  # the verification
    bo, other = join("bo"), join("other")
    sent = bo.api("POST", f"/challenges/{challenge['id']}/proposals", PROPOSAL, 201)
    path = f"/proposals/{sent['id']}/status"
    assert alerts(company) == [("proposal_received", "Bo", None)]
    company.api("PATCH", path, {"status": "rejected"}, 200)
    company.api("PATCH", path, {"status": "under_review"}, 200)
    company.api("PATCH", path, {"status": "under_review"}, 200)  # nothing changed, nothing to say
    company.api("PATCH", path, {"status": "accepted"}, 200)
    kinds = [kind for kind, *_ in alerts(bo)]
    assert kinds == ["proposal_accepted", "proposal_under_review", "proposal_rejected"]
    target = bo.api("GET", "/notifications")[0]["target_id"]
    bo.api("GET", f"/projects/{target}", status=200)
    assert unread(bo) == 3 and unread(company) == 1 and unread(other) == 0
    see_all(bo)
    assert alerts(bo) == [] and len(alerts(bo, only_new=False)) == 3
    assert unread(company) == 1, "reading yours must not touch anyone else's"


def test_withdrawing_takes_the_alert_back(join, company, challenge):
    see_all(company)
    bo = join("bo")
    sent = bo.api("POST", f"/challenges/{challenge['id']}/proposals", PROPOSAL, 201)
    bo.api("POST", f"/challenges/{challenge['id']}/proposals", PROPOSAL, 409)
    assert unread(company) == 1
    bo.api("PATCH", f"/proposals/{sent['id']}/status", {"status": "withdrawn"}, 200)
    assert unread(company) == unread(bo) == 0


def test_messages_are_counted_until_the_workspace_is_read(join, company, challenge, ana, room):  # noqa: F811
    bo = join("bo")
    accept(company, challenge, bo)
    for client in (ana, bo, company):
        see_all(client)
    company.api("POST", f"{room}/messages", {"body": "One"}, 201)
    bo.api("POST", f"{room}/messages", {"body": "Two"}, 201)
    assert alerts(ana) == [("message", "Bo", 2)]
    assert alerts(bo) == [("message", "Owner", 1)] and alerts(company) == [("message", "Bo", 1)]
    seen = ana.api("GET", "/notifications")[0]["created_at"]
    bo.api("POST", f"{room}/messages", {"body": "Three"}, 201)
    ana.api("POST", "/notifications/read", {"up_to": seen}, 200)
    assert alerts(ana) == [("message", "Bo", 3)], "a message that came after the page was shown stays new"
    ana.api("POST", "/notifications/read", {"project_id": room.split("/")[-1]}, 200)
    assert unread(ana) == 0 and unread(bo) == 1
    bo.api("POST", f"{room}/messages", {"body": "Four"}, 201)
    assert alerts(ana) == [("message", "Bo", 1)]


def test_messages_at_the_same_time_are_all_counted(company, ana, room):  # noqa: F811
    see_all(company)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda i: ana.api("POST", f"{room}/messages", {"body": str(i)}, 201), range(12)))
    assert alerts(company) == [("message", "Ana", 12)]


def test_losing_access_removes_the_workspace_alerts(company, ana, room):  # noqa: F811
    company.api("POST", f"{room}/messages", {"body": "One"}, 201)
    assert {kind for kind, *_ in alerts(ana)} == {"message", "proposal_accepted"}
    company.api("PATCH", ana.accepted, {"status": "under_review"}, 200)
    assert [kind for kind, *_ in alerts(ana)] == ["proposal_under_review"]
    company.api("POST", f"{room}/messages", {"body": "Two"}, 201)
    assert unread(ana) == 1


def test_admin_decisions_reach_the_company(join, admin, company, challenge):
    assert alerts(company) == [("company_verified", "Test Forge", None)]
    admin.api("POST", f"/challenges/{challenge['id']}/status", {"status": "archived"}, 200)
    admin.api("POST", f"/challenges/{challenge['id']}/status", {"status": "archived"}, 200)
    assert [kind for kind, *_ in alerts(company)] == ["challenge_taken_down", "company_verified"]
    rival = join("rival", COMPANY | {"name": "Rival Works"})
    organization = rival.api("GET", "/users/me")["organization"]["id"]
    for status in ("rejected", "pending"):
        admin.api("PATCH", f"/admin/organizations/{organization}/verification", {"status": status}, 200)
    assert alerts(rival) == [("company_rejected", "Rival Works", None)] and unread(company) == 2


def test_reading_needs_one_clear_choice(join):
    bo = join("bo")
    bo.api("POST", "/notifications/read", {}, 422)
    bo.api("POST", "/notifications/read", {"up_to": "2026-01-01T00:00:00"}, 422)  # no time zone
    bo.api("GET", "/notifications", status=200)
    bo.cookies.clear()
    for method, path in (("GET", ""), ("GET", "/unread"), ("POST", "/read")):
        bo.api(method, f"/notifications{path}", {"project_id": "0" * 32} if method == "POST" else None, 401)


def test_changes_alert_both_sides_and_go_away_when_settled(join, company, challenge):
    see_all(company)
    bo = join("bo")
    sent = bo.api("POST", f"/challenges/{challenge['id']}/proposals", PROPOSAL, 201)
    path = f"/proposals/{sent['id']}"
    see_all(company)
    ask = {"status": "needs_changes", "feedback": "Add a budget"}
    company.api("PATCH", f"{path}/status", ask, 200)
    assert alerts(bo) == [("proposal_needs_changes", "Test Forge", None)] and unread(company) == 0
    bo.api("PUT", path, PROPOSAL, 200)
    assert alerts(company) == [("proposal_resubmitted", "Bo", None)] and unread(bo) == 0
    company.api("PATCH", f"{path}/status", ask, 200)
    bo.api("PATCH", f"{path}/status", {"status": "withdrawn"}, 200)
    assert unread(company) == unread(bo) == 0
