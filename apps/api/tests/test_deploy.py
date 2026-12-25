"""What changes when the site runs on a host such as Render."""

import pytest

from app.core.config import Settings, settings
from tests.conftest import PASSWORD, token_in


@pytest.mark.parametrize("given", ["postgres://u:p@host/db", "postgresql://u:p@host/db", "postgresql+psycopg://u:p@host/db"])
def test_database_addresses_from_a_host_work(given):
    assert Settings(database_url=given, web_origin="http://a.test/", environment="test").database_url \
        == "postgresql+psycopg://u:p@host/db"


def test_health_is_reachable_through_the_website(join):
    assert join("ana").api("GET", "/health", status=200) == {"status": "ok"}


def test_admin_email_becomes_administrator_only_after_confirming(join, inbox, monkeypatch):
    monkeypatch.setattr(settings, "admin_email", "Boss@test.example")
    boss = join("boss", confirm=False)
    assert boss.api("GET", "/users/me")["role"] == "contributor"
    boss.api("POST", "/auth/verify-email", {"token": token_in(inbox[-1][1])}, 204)
    assert boss.api("GET", "/users/me")["role"] == "admin"
    assert join("ana").api("GET", "/users/me")["role"] == "contributor"


def test_visitors_are_told_apart_by_the_hosts_header(join, monkeypatch):
    ana = join("ana")

    def search(address: str) -> int:
        return ana.get("/api/v1/challenges?q=seal", headers={"cf-connecting-ip": address}).status_code

    def sign_in(address: str, person: int) -> int:
        body = {"email": f"nobody{person}@test.example", "password": PASSWORD}
        return ana.post("/api/v1/auth/login", json=body, headers={"cf-connecting-ip": address}).status_code

    monkeypatch.setattr("app.routes.auth.password_matches", lambda *_: False)
    assert {search("1.1.1.1") for _ in range(70)} == {200}, "without the setting the header means nothing"
    monkeypatch.setattr(settings, "client_ip_header", "CF-Connecting-IP")
    assert [search("1.1.1.1") for _ in range(61)][-2:] == [200, 429]
    assert search("2.2.2.2") == 200
    assert [sign_in("1.1.1.1", i) for i in range(101)][-2:] == [401, 429]
    assert sign_in("2.2.2.2", 0) == 401
