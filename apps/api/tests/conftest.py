import os
import re
from collections.abc import Callable, Iterator

import pytest

URL = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://oblivion:oblivion@localhost:5433/oblivion_test")
assert URL.endswith("_test"), "Tests erase their database, so its name must end in _test"
os.environ.update(ENVIRONMENT="test", DATABASE_URL=URL, WEB_ORIGIN="http://web.test", SMTP_HOST="")

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core import limits, mail  # noqa: E402
from app.core.db import engine  # noqa: E402
from app.main import app  # noqa: E402

PASSWORD = "a long test password"
COMPANY = {"name": "Test Forge", "industry": "Metals", "website": "forge.example"}
CHALLENGE = {
    "title": "Furnace door seals burn out", "context": "Two furnaces.", "constraints": "No hot work.",
    "problem_statement": "Door seals burn out every few weeks and stop the whole furnace line.",
    "expected_outcome": "A seal that lasts a year.", "industry": "Metals", "category": "Maintenance",
    "difficulty": "beginner", "skills": ["Python", "Materials"],
}
PROPOSAL = {
    "title": "Ceramic seal with a guard", "skills": ["Materials"], "estimated_timeline": "3 weeks",
    "approach": "Swap the seal for a ceramic braid and shield it from the flame.",
}


@pytest.fixture(scope="session", autouse=True)
def schema() -> None:
    with engine.begin() as db:
        db.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def clean(schema: None) -> None:
    limits.reset()
    with engine.begin() as db:
        db.execute(text("TRUNCATE users, organizations CASCADE"))


@pytest.fixture
def inbox(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(mail, "send", lambda to, subject, body: sent.append((to, body)))
    return sent


def token_in(message: str) -> str:
    match = re.search(r"#(\S+)", message)
    assert match
    return match[1]


class Client(TestClient):
    """A browser: keeps its own cookies and talks to /api/v1."""

    def api(self, method: str, path: str, body: object = None, status: int | None = None):  # type: ignore[no-untyped-def]
        response = self.request(method, f"/api/v1{path}", json=body)
        if status:
            assert response.status_code == status, response.text
        return response.json() if response.content else None


@pytest.fixture
def join(inbox: list[tuple[str, str]]) -> Iterator[Callable[..., Client]]:
    def make(name: str, company: dict[str, str] | None = None, confirm: bool = True,
             skills: tuple[str, ...] = ()) -> Client:
        client = Client(app, base_url="http://testserver")
        client.api("POST", "/auth/register", {
            "email": f"{name}@test.example", "password": PASSWORD, "full_name": name.title(),
            "skills": list(skills), "organization": company, "adult": True}, 201)
        if confirm:
            client.api("POST", "/auth/verify-email", {"token": token_in(inbox[-1][1])}, 204)
        return client
    yield make


@pytest.fixture
def admin(join: Callable[..., Client]) -> Client:
    client = join("admin")
    with engine.begin() as db:
        db.execute(text("UPDATE users SET role = 'admin' WHERE email = 'admin@test.example'"))
    return client


@pytest.fixture
def company(join: Callable[..., Client], admin: Client) -> Client:
    """A verified company."""
    client = join("owner", COMPANY)
    organization = client.api("GET", "/users/me")["organization"]
    admin.api("PATCH", f"/admin/organizations/{organization['id']}/verification", {"status": "verified"}, 200)
    return client


@pytest.fixture
def challenge(company: Client) -> dict[str, str]:
    created = company.api("POST", "/challenges", CHALLENGE, 201)
    return company.api("POST", f"/challenges/{created['id']}/status", {"status": "published"}, 200)
