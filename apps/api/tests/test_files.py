import zipfile
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from urllib.parse import quote

import pytest
from conftest import COMPANY, PROPOSAL, Client
from test_projects import accept, ana, room  # noqa: F401

from app.core.uploads import MAX_BYTES
from app.main import app
from app.routes import files

PDF = b"%PDF-1.7\n1 0 obj"


def office(*parts: str) -> bytes:
    out = BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for part in ("[Content_Types].xml", *parts):
            z.writestr(part, "x")
    return out.getvalue()


def share(client, room: str, name: str, data: bytes = PDF, status: int = 201) -> dict:  # noqa: F811
    response = client.post(f"/api/v1{room}/files", content=data, headers={"X-File-Name": quote(name)})
    assert response.status_code == status, response.text
    return response.json()


def test_share_and_download(company, ana, room):  # noqa: F811
    sent = share(ana, room, "Übersicht “März”.PDF")
    assert sent["name"] == "Übersicht “März”.PDF" and sent["size_bytes"] == len(PDF) and sent["mine"]
    seen = company.api("GET", f"{room}/files", status=200)
    assert [(f["sender"], f["mine"], f["can_delete"]) for f in seen] == [("Ana", False, True)]
    got = company.get(f"/api/v1{room}/files/{sent['id']}")
    assert got.content == PDF and got.headers["content-type"] == "application/pdf"
    assert got.headers["content-disposition"] == f"attachment; filename*=UTF-8''{quote(sent['name'], safe='')}"
    assert got.headers["x-content-type-options"] == "nosniff" and "sandbox" in got.headers["content-security-policy"]


def test_outsiders_cannot_reach_files(join, company, admin, challenge, ana, room):  # noqa: F811
    sent = share(ana, room, "plan.pdf")
    waiting = join("bo")
    waiting.api("POST", f"/challenges/{challenge['id']}/proposals", PROPOSAL, 201)
    rival = join("rival", COMPANY | {"name": "Rival Works"})
    for outsider, status in ((waiting, 404), (rival, 404), (admin, 404), (Client(app), 401)):
        outsider.api("GET", f"{room}/files", status=status)
        outsider.api("GET", f"{room}/files/{sent['id']}", status=status)
        outsider.api("DELETE", f"{room}/files/{sent['id']}", status=status)
        share(outsider, room, "x.pdf", status=status)
    company.api("PATCH", ana.accepted, {"status": "under_review"}, 200)
    ana.api("GET", f"{room}/files/{sent['id']}", status=404)
    assert company.get(f"/api/v1{room}/files/{sent['id']}").content == PDF


def test_a_file_is_only_reachable_through_its_own_workspace(join, company, ana, room):  # noqa: F811
    from conftest import CHALLENGE
    sent = share(company, room, "secret.pdf")
    other = company.api("POST", "/challenges", CHALLENGE | {"title": "Another furnace problem"}, 201)
    company.api("POST", f"/challenges/{other['id']}/status", {"status": "published"}, 200)
    bo = join("bo")
    accept(company, other, bo)
    mine = f"/projects/{bo.api('GET', '/projects')[0]['id']}"
    assert mine != room
    bo.api("GET", f"{mine}/files/{sent['id']}", status=404)
    bo.api("DELETE", f"{mine}/files/{sent['id']}", status=404)


@pytest.mark.parametrize(("name", "data", "status"), [
    ("a.png", b"\x89PNG\r\n\x1a\n...", 201), ("a.jpg", b"\xff\xd8\xff\xe0", 201), ("a.jpeg", b"\xff\xd8\xff\xe1", 201),
    ("a.webp", b"RIFF\x10\0\0\0WEBPVP8 ", 201), ("a.csv", "größe;1".encode("cp1252"), 201), ("a.txt", b"hi", 201),
    ("a.docx", office("word/document.xml"), 201), ("a.xlsx", office("xl/workbook.xml"), 201),
    ("a.pptx", office("ppt/presentation.xml"), 201),
    ("a.docx", office("word/document.xml", "word/vbaProject.bin"), 415), ("a.docx", office("xl/workbook.xml"), 415),
    ("a.docx", b"PK\x03\x04 broken", 415), ("a.pdf", b"MZ\x90\0", 415), ("a.png", b"<svg onload=x>", 415),
    ("a.txt", b"MZ\x90\0", 415), ("a.svg", b"<svg/>", 415), ("a.html", b"<p>", 415), ("a.exe", b"MZ", 415),
    ("a.pdf.exe", PDF, 415), ("pdf", PDF, 415), ("", PDF, 415), ("a.pdf", b"", 422),
])
def test_types(ana, room, name, data, status):  # noqa: F811
    share(ana, room, name, data, status)


@pytest.mark.parametrize(("name", "kept"), [
    ("../../etc/plan.pdf", "plan.pdf"), ("C:\\Users\\me\\plan.pdf", "plan.pdf"), ("a\r\nX: 1.pdf", "aX_ 1.pdf"),
    ("invoice\u202efdp.pdf", "invoicefdp.pdf"), (".pdf", "file.pdf"), ("x" * 400 + ".pdf", "x" * 146 + ".pdf"),
])
def test_names_are_made_safe(ana, room, name, kept):  # noqa: F811
    assert share(ana, room, name)["name"] == kept


def test_size_limits(monkeypatch, ana, room):  # noqa: F811
    share(ana, room, "big.txt", b"a" * MAX_BYTES)
    share(ana, room, "bigger.txt", b"a" * (MAX_BYTES + 1), 413)
    monkeypatch.setattr(files, "MAX_TOTAL", MAX_BYTES + 5)
    share(ana, room, "fits.txt", b"12345")
    share(ana, room, "over.txt", b"1", 409)


def test_parallel_uploads_stay_within_the_limit(monkeypatch, ana, room):  # noqa: F811
    monkeypatch.setattr(files, "MAX_FILES", 3)

    def upload(i: int) -> int:
        return ana.post(f"/api/v1{room}/files", content=PDF, headers={"X-File-Name": f"{i}.pdf"}).status_code
    with ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(upload, range(8))) == [201] * 3 + [409] * 5


def test_deleting_and_finished_workspaces(join, company, challenge, ana, room):  # noqa: F811
    bo = join("bo")
    accept(company, challenge, bo)
    first, second, third = (share(ana, room, f"{i}.pdf")["id"] for i in range(3))
    bo.api("DELETE", f"{room}/files/{first}", status=403)
    ana.api("DELETE", f"{room}/files/{first}", status=204)
    company.api("DELETE", f"{room}/files/{second}", status=204)
    company.api("PATCH", f"{room}/status", {"status": "completed"}, 200)
    share(ana, room, "late.pdf", status=409)
    ana.api("DELETE", f"{room}/files/{third}", status=409)
    assert bo.get(f"/api/v1{room}/files/{third}").content == PDF


def test_new_files_raise_one_counted_alert(company, ana, room):  # noqa: F811
    company.api("POST", "/notifications/read", {"up_to": "2100-01-01T00:00:00Z"}, 200)
    share(ana, room, "1.pdf")
    share(ana, room, "2.pdf")
    ana.api("POST", f"{room}/messages", {"body": "Two files"}, 201)
    news = [(n["type"], n["payload"]["count"]) for n in company.api("GET", "/notifications") if not n["read_at"]]
    assert news == [("message", 1), ("file", 2)]
    left = company.api("POST", "/notifications/read", {"project_id": room.split("/")[-1]}, 200)
    assert left == {"unread": 0}
    share(company, room, "3.pdf")
    company.api("PATCH", ana.accepted, {"status": "under_review"}, 200)
    assert "file" not in [n["type"] for n in ana.api("GET", "/notifications")]
