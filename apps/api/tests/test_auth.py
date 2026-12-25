from conftest import PASSWORD, Client, token_in
from sqlalchemy import text

from app.core.db import engine
from app.main import app


def test_register_login_logout(join):
    ana = join("ana", skills=("Python", "python", "CAD"))
    me = ana.api("GET", "/users/me", status=200)
    assert me["email_verified"] and me["skills"] == ["Python", "CAD"] and "password_hash" not in me
    old_cookie = ana.cookies["session"]
    ana.api("POST", "/auth/logout", status=204)
    ana.cookies.set("session", old_cookie)
    ana.api("GET", "/users/me", status=401)  # signing out kills the session, not just the cookie

    fresh = Client(app)
    wrong = fresh.api("POST", "/auth/login", {"email": "ana@test.example", "password": "nope nope nope"}, 401)
    unknown = fresh.api("POST", "/auth/login", {"email": "nobody@test.example", "password": "nope nope nope"}, 401)
    assert wrong["error"]["message"] == unknown["error"]["message"]
    response = fresh.post("/api/v1/auth/login", json={"email": "ANA@test.example", "password": PASSWORD})
    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie


def test_secrets_are_hashed_and_role_cannot_be_chosen(join):
    ana = join("ana")
    with engine.connect() as db:
        stored = db.execute(text("SELECT password_hash FROM users")).scalar_one()
        tokens = db.execute(text("SELECT token_hash FROM auth_tokens")).scalars().all()
    assert stored.startswith("$argon2id$") and ana.cookies["session"] not in tokens
    ana.api("PATCH", "/users/me", {"full_name": "Ana", "skills": [], "role": "admin"}, 200)
    assert ana.api("GET", "/users/me")["role"] == "contributor"
    ana.api("GET", "/admin/organizations", status=403)


def test_duplicate_email_and_weak_password(join):
    join("ana")
    body = {"email": "Ana@test.example", "password": PASSWORD, "full_name": "Other", "adult": True}
    Client(app).api("POST", "/auth/register", body, 409)
    error = Client(app).api("POST", "/auth/register", body | {"password": "short"}, 422)["error"]
    assert error["details"][0]["field"] == "password" and error["request_id"] and "short" not in str(error)


def test_password_reset_is_single_use_and_ends_sessions(join, inbox):
    ana = join("ana")
    inbox.clear()
    Client(app).api("POST", "/auth/forgot-password", {"email": "nobody@test.example"}, 202)
    assert inbox == []
    Client(app).api("POST", "/auth/forgot-password", {"email": "ana@test.example"}, 202)
    token = token_in(inbox[0][1])
    ana.api("POST", "/auth/verify-email", {"token": token}, 400)  # a reset link is not a confirmation link
    ana.api("POST", "/auth/reset-password", {"token": token, "password": "another long one"}, 204)
    ana.api("POST", "/auth/reset-password", {"token": token, "password": "a third long one"}, 400)
    ana.api("GET", "/users/me", status=401)
    ana.api("POST", "/auth/login", {"email": "ana@test.example", "password": PASSWORD}, 401)
    ana.api("POST", "/auth/login", {"email": "ana@test.example", "password": "another long one"}, 200)


def test_expired_sessions_and_suspended_accounts_are_refused(join):
    ana, bo = join("ana"), join("bo")
    with engine.begin() as db:
        db.execute(text("UPDATE users SET status = 'suspended' WHERE email = 'ana@test.example'"))
        db.execute(text("UPDATE auth_tokens SET expires_at = now() - interval '1 second' "
                        "WHERE user_id = (SELECT id FROM users WHERE email = 'bo@test.example')"))
    ana.api("GET", "/users/me", status=401)
    ana.api("POST", "/auth/login", {"email": "ana@test.example", "password": PASSWORD}, 403)
    bo.api("GET", "/users/me", status=401)


def test_login_is_rate_limited(join):
    join("ana")
    guess = {"email": "ana@test.example", "password": "wrong wrong"}
    # Pretending to be a different visitor each time does not help.
    codes = [Client(app).post("/api/v1/auth/login", json=guess, headers={"X-Forwarded-For": f"9.9.9.{i}"}).status_code
             for i in range(11)]
    assert codes == [401] * 10 + [429]


def test_requests_from_other_sites_are_refused(join):
    ana = join("ana")
    body = {"full_name": "Mallory", "skills": []}
    assert ana.patch("/api/v1/users/me", json=body, headers={"Origin": "https://evil.example"}).status_code == 403
    assert ana.patch("/api/v1/users/me", json=body, headers={"Origin": "http://web.test"}).status_code == 200
