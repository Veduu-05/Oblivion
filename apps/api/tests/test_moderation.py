from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import COMPANY, PASSWORD, PROPOSAL, Client
from sqlalchemy import text
from test_projects import accept, ana, bodies, room  # noqa: F401

from app.core.db import engine
from app.main import app


def report(client, kind: str, target: str, status: int = 204, **more) -> None:
    client.api("POST", "/reports", {"target_type": kind, "target_id": target, "reason": "spam"} | more, status)


def user_id(client) -> str:
    return client.api("GET", "/users/me", status=200)["id"]


def suspend(admin, client) -> str:
    path = f"/admin/users/{user_id(client)}/status"
    admin.api("PATCH", path, {"status": "suspended", "reason": "Sent spam"}, 200)
    return path


def sign_in(name: str, status: int) -> dict:
    return Client(app).api("POST", "/auth/login", {"email": f"{name}@test.example", "password": PASSWORD}, status)


def test_people_report_only_what_they_can_see(join, company, admin, challenge, ana, room):  # noqa: F811
    message = ana.api("POST", f"{room}/messages", {"body": "Buy my watches"}, 201)["id"]
    file = ana.post(f"/api/v1{room}/files", content=b"notes", headers={"X-File-Name": "a.txt"}).json()["id"]
    proposal = ana.api("GET", "/users/me/proposals")[0]["id"]
    bo, rival = join("bo"), join("rival", COMPANY | {"name": "Rival Works"})
    for outsider in (bo, rival, admin):
        for kind, target in (("message", message), ("file", file), ("proposal", proposal)):
            report(outsider, kind, target, 404)
    report(Client(app), "challenge", challenge["id"], 401)
    report(join("cy", confirm=False), "challenge", challenge["id"], 403)
    report(bo, "message", challenge["id"], 404)  # an id of another kind
    for kind, target in (("message", message), ("file", file)):
        report(ana, kind, target, 403)  # their own
    report(company, "challenge", challenge["id"], 403)
    report(company, "message", message, 422, reason="other")
    report(company, "message", message, 422, reason="boring")

    for kind, target in (("message", message), ("file", file), ("proposal", proposal)):
        report(company, kind, target)
    report(company, "message", message, 409)
    report(ana, "challenge", challenge["id"], reason="other", details="Not a real problem")
    seen = admin.api("GET", "/admin/reports", status=200)
    assert [(r["target_type"], r["author"]["full_name"], r["reporter"]["full_name"]) for r in seen] == [
        ("message", "Ana", "Owner"), ("file", "Ana", "Owner"), ("proposal", "Ana", "Owner"),
        ("challenge", "Owner", "Ana")]
    assert seen[0]["content"] == "Buy my watches" and PROPOSAL["approach"] in seen[2]["content"]
    for person in (ana, company):
        person.api("GET", "/admin/reports", status=403)
        person.api("PATCH", f"/admin/reports/{seen[0]['id']}", {"status": "dismissed"}, 403)
        person.api("GET", f"/admin/reports/{seen[1]['id']}/file", status=403)
    opened = admin.get(f"/api/v1/admin/reports/{seen[1]['id']}/file")
    assert opened.content == b"notes" and opened.headers["content-disposition"].startswith("attachment")
    admin.api("GET", f"/admin/reports/{seen[0]['id']}/file", status=404)
    admin.api("GET", room, status=404)  # a report doesn't open the workspace


def test_the_same_report_sent_twice_at_once_is_kept_once(join, challenge, admin):
    bo = join("bo")
    body = {"target_type": "challenge", "target_id": challenge["id"], "reason": "spam"}
    with ThreadPoolExecutor(4) as pool:
        codes = sorted(pool.map(lambda _: bo.post("/api/v1/reports", json=body).status_code, range(4)))
    assert codes == [204, 409, 409, 409] and len(admin.api("GET", "/admin/reports")) == 1


def test_decisions_remove_content_and_tell_the_reporter(join, company, admin, challenge, ana, room):  # noqa: F811
    bo = join("bo")
    accept(company, challenge, bo)
    message = ana.api("POST", f"{room}/messages", {"body": "Buy my watches"}, 201)["id"]
    file = ana.post(f"/api/v1{room}/files", content=b"notes", headers={"X-File-Name": "a.txt"}).json()["id"]
    for person in (company, bo):
        report(person, "message", message)
    report(bo, "file", file)
    report(bo, "challenge", challenge["id"])
    unread = [n["type"] for n in admin.api("GET", "/notifications")]
    assert unread == ["report_received"] * 4
    first, second, third, fourth = (f"/admin/reports/{r['id']}" for r in admin.api("GET", "/admin/reports"))

    admin.api("PATCH", first, {"status": "removed"}, 204)
    admin.api("PATCH", second, {"status": "dismissed"}, 409)  # the same message, so it was settled as well
    assert bodies(bo, f"{room}/messages") == ["Removed by an administrator."]
    ana.api("DELETE", f"{room}/files/{file}", status=204)
    admin.api("GET", f"{third}/file", status=404)
    admin.api("PATCH", third, {"status": "removed"}, 204)  # already gone, which is fine
    admin.api("PATCH", fourth, {"status": "removed"}, 204)
    Client(app).api("GET", f"/challenges/{challenge['slug']}", status=404)
    assert admin.api("GET", "/admin/reports") == [] and admin.api("GET", "/notifications/unread") == {"unread": 0}
    assert [n["type"] for n in bo.api("GET", "/notifications")].count("report_reviewed") == 3
    assert "report_reviewed" not in [n["type"] for n in ana.api("GET", "/notifications")]
    with engine.connect() as db:
        actions = db.execute(text("SELECT action FROM audit_logs")).scalars().all()
    assert actions.count("report.removed") == 4 and "challenge.taken_down" in actions


def test_dismissed_things_stay_and_can_be_reported_again(join, company, admin, challenge, ana):  # noqa: F811
    bo = join("bo")
    report(bo, "challenge", challenge["id"])
    proposal = ana.api("GET", "/users/me/proposals")[0]["id"]
    report(company, "proposal", proposal)
    first, second = (f"/admin/reports/{r['id']}" for r in admin.api("GET", "/admin/reports"))
    admin.api("PATCH", first, {"status": "dismissed"}, 204)
    admin.api("PATCH", first, {"status": "removed"}, 409)
    Client(app).api("GET", f"/challenges/{challenge['slug']}", status=200)
    report(bo, "challenge", challenge["id"])
    admin.api("PATCH", second, {"status": "removed"}, 409)
    admin.api("PATCH", second, {"status": "resolved"}, 204)


def test_suspending_signs_out_and_lifting_lets_back_in(join, admin, company, challenge):
    ana = join("ana")  # noqa: F811
    sent = ana.api("POST", f"/challenges/{challenge['id']}/proposals", PROPOSAL, 201)
    org = company.api("GET", "/users/me")["organization"]["id"]
    path = f"/admin/users/{user_id(ana)}/status"
    company.api("PATCH", path, {"status": "suspended", "reason": "x"}, 403)
    admin.api("PATCH", path, {"status": "suspended", "reason": " "}, 422)
    admin.api("PATCH", f"/admin/users/{user_id(admin)}/status", {"status": "suspended", "reason": "x"}, 403)
    old = ana.cookies["session"]
    suspend(admin, ana)
    ana.api("GET", "/users/me", status=401)
    assert "Sent spam" in sign_in("ana", 403)["error"]["message"]
    assert "Sent spam" not in Client(app).api(
        "POST", "/auth/login", {"email": "ana@test.example", "password": "wrong wrong"}, 401)["error"]["message"]
    assert company.api("GET", f"/organizations/{org}/proposals") == []
    company.api("PATCH", f"/proposals/{sent['id']}/status", {"status": "accepted"}, 409)
    assert [a["email"] for a in admin.api("GET", "/admin/users")] == ["ana@test.example"]

    restored = admin.api("PATCH", path, {"status": "active"}, 200)
    assert restored["suspension_reason"] is None and admin.api("GET", "/admin/users") == []
    assert ana.cookies["session"] == old
    ana.api("GET", "/users/me", status=401)  # the old session stays dead
    sign_in("ana", 200)
    assert len(company.api("GET", f"/organizations/{org}/proposals")) == 1


def test_suspending_a_company_account_hides_its_challenges(join, admin, company, challenge):
    bo = join("bo")
    bo.api("PUT", f"/challenges/{challenge['id']}/bookmark", status=204)
    path = suspend(admin, company)
    bo.api("GET", f"/challenges/{challenge['slug']}", status=404)
    bo.api("POST", f"/challenges/{challenge['id']}/proposals", PROPOSAL, 404)
    for query in ("", "?saved=true", "?q=furnace"):
        assert bo.api("GET", f"/challenges{query}")["total"] == 0
    admin.api("PATCH", path, {"status": "active"}, 200)
    assert bo.api("GET", "/challenges?saved=true")["total"] == 1


def test_accounts_are_found_by_name_or_email(join, admin):
    join("ana"), join("bo")
    find = lambda q: [a["full_name"] for a in admin.api("GET", f"/admin/users?q={q}", status=200)]  # noqa: E731
    assert find("AN") == ["Ana"] and find("bo@test") == ["Bo"] and find("%25") == [] and find("_") == []
    join("cy").api("GET", "/admin/users?q=a", status=403)


@pytest.mark.parametrize("answer", [{}, {"adult": False}, {"adult": None}])
def test_signing_up_needs_the_18_confirmation(answer):
    body = {"email": "kid@test.example", "password": PASSWORD, "full_name": "Kid"}
    Client(app).api("POST", "/auth/register", body | answer, 422)
    Client(app).api("POST", "/auth/register", body | {"adult": True}, 201)
    with engine.connect() as db:
        assert db.execute(text("SELECT adult_confirmed_at FROM users")).scalar_one()
