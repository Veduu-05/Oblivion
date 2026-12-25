from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.deps import AdminUser, Db, audit
from app.models import AuthToken, Challenge, Message, Organization, ProjectFile, Report, User
from app.notify import company_people, forget, notify
from app.routes.challenges import take_down
from app.routes.files import as_download
from app.schemas import AccountOut, AccountStatusIn, DecisionIn, OrganizationOut, ReportOut, VerificationIn

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/organizations")
def organizations(_: AdminUser, db: Db) -> list[OrganizationOut]:
    # shortcut: newest 200 companies, add paging when the list outgrows one screen.
    rows = db.scalars(select(Organization).order_by(Organization.created_at.desc()).limit(200))
    return [OrganizationOut.model_validate(o) for o in rows]


@router.patch("/organizations/{organization_id}/verification")
def decide(organization_id: UUID, body: VerificationIn, user: AdminUser, db: Db) -> OrganizationOut:
    organization = db.get(Organization, organization_id, with_for_update=True)
    if not organization:
        raise HTTPException(404, "Company not found.")
    audit(db, user, "organization.verification", organization,
          previous=organization.verification_status, new=body.status)
    if body.status != organization.verification_status and body.status != "pending":
        notify(db, company_people(db, organization.id), f"company_{body.status}", organization.id,
               name=organization.name)
    organization.verification_status = body.status
    db.commit()
    return OrganizationOut.model_validate(organization)


@router.get("/reports")
def reports(_: AdminUser, db: Db) -> list[ReportOut]:
    """Those still waiting. Longest waiting first, at most 100 at a time."""
    rows = db.scalars(select(Report).where(Report.status == "open").order_by(Report.created_at).limit(100))
    return [ReportOut.model_validate(r) for r in rows]


@router.get("/reports/{report_id}/file")
def reported_file(report_id: UUID, user: AdminUser, db: Db) -> Response:
    report = db.get(Report, report_id)
    file = db.get(ProjectFile, report.target_id) if report and report.target_type == "file" else None
    if not report or not file:
        raise HTTPException(404, "This file was deleted.")
    audit(db, user, "report.file_opened", report)
    db.commit()
    return as_download(file)


def remove(db: Session, user: User, report: Report) -> None:
    if report.target_type == "challenge":
        take_down(db, user, db.get_one(Challenge, report.target_id, with_for_update={"of": Challenge}))
    elif report.target_type == "message":
        message = db.get(Message, report.target_id)
        if message:  # the row stays, because open pages ask for "messages after this one"
            message.body = "Removed by an administrator."
    elif report.target_type == "file":
        db.execute(delete(ProjectFile).where(ProjectFile.id == report.target_id))
    else:
        raise HTTPException(409, "Proposals can't be removed. The company can decline it, or suspend the account.")


@router.patch("/reports/{report_id}", status_code=204)
def close_report(report_id: UUID, body: DecisionIn, user: AdminUser, db: Db) -> None:
    report = db.get(Report, report_id)
    if not report:
        raise HTTPException(404, "Report not found.")
    query = select(Report).where(Report.status == "open").order_by(Report.id).with_for_update(of=Report)
    if body.status == "removed":  # settles every report about the same thing
        query = query.where(Report.target_type == report.target_type, Report.target_id == report.target_id)
    else:
        query = query.where(Report.id == report.id)
    closing = list(db.scalars(query.execution_options(populate_existing=True)))
    if report not in closing:
        raise HTTPException(409, "This report was already handled.")
    if body.status == "removed":
        remove(db, user, report)
    for each in closing:
        each.status, each.reviewed_by, each.reviewed_at = body.status, user.id, datetime.now(UTC)
        audit(db, user, f"report.{body.status}", each)
        forget(db, "report_received", each.id)
        notify(db, [each.reporter_id], "report_reviewed", each.id, title=each.challenge.title)
    db.commit()


@router.get("/users")
def accounts(_: AdminUser, db: Db, q: Annotated[str, Query(max_length=120)] = "") -> list[AccountOut]:
    """People whose name or email contains `q`. Without it, the suspended accounts."""
    words = q.strip()
    query = select(User).where(or_(User.full_name.icontains(words, autoescape=True),
                                   User.email.icontains(words, autoescape=True))
                               if words else User.status == "suspended")
    return [AccountOut.model_validate(u) for u in db.scalars(query.order_by(User.full_name, User.id).limit(50))]


@router.patch("/users/{user_id}/status")
def change_account(user_id: UUID, body: AccountStatusIn, user: AdminUser, db: Db) -> AccountOut:
    person = db.get(User, user_id, with_for_update=True)
    if not person:
        raise HTTPException(404, "Account not found.")
    if person.role == "admin":
        raise HTTPException(403, "Administrators can't be suspended.")
    suspending = body.status == "suspended"
    if suspending and not body.reason:
        raise HTTPException(422, "Write why. They see it when they try to sign in.")
    person.status, person.suspension_reason = body.status, body.reason if suspending else None
    if suspending:  # sessions and emailed links, so nothing old works if the account comes back
        db.execute(delete(AuthToken).where(AuthToken.user_id == person.id))
    audit(db, user, "user.suspended" if suspending else "user.restored", person, reason=body.reason)
    db.commit()
    return AccountOut.model_validate(person)
