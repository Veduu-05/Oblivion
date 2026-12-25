"""Files shared in a workspace. They are never public: every download checks that the reader may enter."""

from typing import Annotated
from urllib.parse import quote, unquote
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.limits import limit
from app.core.uploads import MAX_BYTES, check, clean_name
from app.deps import ConfirmedUser, CurrentUser, Db
from app.models import Project, ProjectFile, User
from app.notify import notify_counted
from app.routes.projects import entered, everyone_else, open_to
from app.schemas import FileOut

router = APIRouter(prefix="/projects/{project_id}/files", tags=["files"])

# shortcut: contents live in PostgreSQL, move them to object storage when they outgrow the database.
MAX_FILES = 50
MAX_TOTAL = 100 * 1024 * 1024


def file_out(file: ProjectFile, user: User, company: bool) -> FileOut:
    mine = file.uploaded_by == user.id
    return FileOut(id=file.id, name=file.name, size_bytes=file.size_bytes, sender=file.uploader.full_name, mine=mine,
                   can_delete=mine or company, created_at=file.created_at)


def file_in(db: Session, project: Project, file_id: UUID) -> ProjectFile:
    file = db.scalar(select(ProjectFile).where(ProjectFile.id == file_id, ProjectFile.project_id == project.id))
    if not file:
        raise HTTPException(404, "File not found.")
    return file


def as_download(file: ProjectFile) -> Response:
    # Always a download, never a page: a browser must not run anything a file contains on our site.
    return Response(file.content, media_type=file.mime_type, headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(file.name, safe='')}",
        "Content-Security-Policy": "sandbox; default-src 'none'"})


def may_upload(
    project_id: UUID, user: ConfirmedUser, db: Db, x_file_name: Annotated[str, Header()],
) -> str | HTTPException:
    """Decides before the upload is read, then frees the database while a slow upload arrives."""
    name = unquote(x_file_name)
    try:
        limit(f"file:{user.id}", 30, 600)
        open_to(db, user, project_id)
        clean_name(name)
        return name
    except HTTPException as refusal:
        return refusal
    finally:
        db.commit()


async def uploaded(
    request: Request, decision: Annotated[str | HTTPException, Depends(may_upload)],
) -> tuple[str, bytes]:
    data, size = bytearray(), 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_BYTES:
            raise HTTPException(413, "This file is larger than 10 MB.")
        if isinstance(decision, str):
            data += chunk
    # Hanging up in the middle of an upload would hide the reason behind a connection error.
    if isinstance(decision, HTTPException):
        raise decision
    return decision, bytes(data)


@router.get("")
def list_files(project_id: UUID, user: CurrentUser, db: Db) -> list[FileOut]:
    _, company = entered(db, user, project_id)
    rows = db.scalars(select(ProjectFile).where(ProjectFile.project_id == project_id)
                      .order_by(ProjectFile.created_at.desc()))
    return [file_out(f, user, company) for f in rows]


@router.post("", status_code=201)
def share_file(
    project_id: UUID, upload: Annotated[tuple[str, bytes], Depends(uploaded)], user: ConfirmedUser, db: Db,
) -> FileOut:
    name, mime_type = check(*upload)
    content = upload[1]
    project = open_to(db, user, project_id)  # its lock keeps parallel uploads within the limits below
    count, total = db.execute(select(func.count(), func.coalesce(func.sum(ProjectFile.size_bytes), 0))
                              .where(ProjectFile.project_id == project.id)).one()
    if count >= MAX_FILES or total + len(content) > MAX_TOTAL:
        raise HTTPException(409, f"A workspace holds up to {MAX_FILES} files and 100 MB. Delete a file first.")
    file = ProjectFile(project_id=project.id, uploaded_by=user.id, name=name, mime_type=mime_type,
                       size_bytes=len(content), content=content)
    db.add(file)
    notify_counted(db, "file", everyone_else(db, project, user), project.id, project.challenge.title, user.full_name)
    db.commit()
    db.refresh(file, ["created_at", "uploader"])
    return file_out(file, user, company=False)


@router.get("/{file_id}")
def download(project_id: UUID, file_id: UUID, user: CurrentUser, db: Db) -> Response:
    project, _ = entered(db, user, project_id)
    return as_download(file_in(db, project, file_id))


@router.delete("/{file_id}", status_code=204)
def delete_file(project_id: UUID, file_id: UUID, user: ConfirmedUser, db: Db) -> None:
    _, company = entered(db, user, project_id)
    file = file_in(db, open_to(db, user, project_id), file_id)
    if not (company or file.uploaded_by == user.id):
        raise HTTPException(403, "Only the person who shared this file or the company can delete it.")
    db.delete(file)
    db.commit()
