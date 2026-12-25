from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Cookie, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import mail
from app.core.config import settings
from app.core.limits import limit
from app.core.security import LIFETIME, hash_password, issue_token, password_matches, spend_token
from app.deps import CurrentUser, Db, audit, visitor
from app.models import AuthToken, User
from app.routes.organizations import create_organization
from app.routes.users import describe
from app.schemas import EmailIn, LoginIn, RegisterIn, ResetIn, TokenIn, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


def start_session(db: Session, response: Response, user: User) -> None:
    response.set_cookie("session", issue_token(db, user, "session"), httponly=True, samesite="lax",
                        secure=settings.production, max_age=int(LIFETIME["session"].total_seconds()))


def mail_confirmation(db: Session, tasks: BackgroundTasks, user: User) -> None:
    # The token sits after the #, so it never reaches server logs or Referer headers.
    link = f"{settings.web_origin}/verify-email#{issue_token(db, user, 'verify_email')}"
    tasks.add_task(mail.send, user.email, "Confirm your email", f"Open this link to confirm your email:\n{link}")


@router.post("/register", status_code=201)
def register(body: RegisterIn, request: Request, response: Response, tasks: BackgroundTasks, db: Db) -> UserOut:
    limit(f"register:{visitor(request)}", 20, 3600)
    user = User(email=body.email, password_hash=hash_password(body.password), full_name=body.full_name,
                skills=body.skills, adult_confirmed_at=datetime.now(UTC))
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        raise HTTPException(409, "That email already has an account. Sign in instead.") from exc
    if body.organization:
        create_organization(db, user, body.organization)
    mail_confirmation(db, tasks, user)
    start_session(db, response, user)
    db.commit()
    return describe(db, user)


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Db) -> UserOut:
    # Per account first: a forwarded address can be faked, the account being guessed cannot.
    limit(f"login:{body.email}", 10, 900)
    limit(f"login:{visitor(request)}", 100, 900)
    user = db.scalar(select(User).where(User.email == body.email))
    if not password_matches(user, body.password) or user is None:
        raise HTTPException(401, "Email or password is wrong.")
    if user.status != "active":
        why = f" The reason given: {user.suspension_reason}" if user.suspension_reason else ""
        raise HTTPException(403, f"This account is suspended.{why}")
    start_session(db, response, user)
    db.commit()
    return describe(db, user)


@router.post("/logout", status_code=204)
def logout(response: Response, db: Db, session: str | None = Cookie(None)) -> None:
    if session:
        spend_token(db, session, "session")
        db.commit()
    response.delete_cookie("session")


@router.post("/verify-email", status_code=204)
def verify_email(body: TokenIn, db: Db) -> None:
    user = spend_token(db, body.token, "verify_email")
    if not user:
        raise HTTPException(400, "This link has expired or was already used.")
    user.email_verified_at = datetime.now(UTC)
    if settings.admin_email and user.email == settings.admin_email.strip().lower() and user.role != "admin":
        user.role = "admin"
        audit(db, user, "user.made_admin", user)
    db.commit()


@router.post("/resend-verification", status_code=202)
def resend_verification(user: CurrentUser, tasks: BackgroundTasks, db: Db) -> None:
    limit(f"resend:{user.id}", 5, 3600)
    if not user.email_verified_at:
        mail_confirmation(db, tasks, user)
        db.commit()


@router.post("/forgot-password", status_code=202)
def forgot_password(body: EmailIn, request: Request, tasks: BackgroundTasks, db: Db) -> None:
    """Always answers the same way, so it cannot be used to find out who has an account."""
    limit(f"forgot:{visitor(request)}", 20, 3600)
    limit(f"forgot:{body.email}", 5, 3600)
    user = db.scalar(select(User).where(User.email == body.email, User.status == "active"))
    if user:
        link = f"{settings.web_origin}/reset-password#{issue_token(db, user, 'reset_password')}"
        tasks.add_task(mail.send, user.email, "Reset your password",
                       f"Open this link within an hour to choose a new password:\n{link}")
        db.commit()


@router.post("/reset-password", status_code=204)
def reset_password(body: ResetIn, db: Db) -> None:
    user = spend_token(db, body.token, "reset_password")
    if not user:
        raise HTTPException(400, "This link has expired or was already used.")
    user.password_hash = hash_password(body.password)
    # The link went to their inbox, so it proves the address too.
    user.email_verified_at = user.email_verified_at or datetime.now(UTC)
    db.execute(delete(AuthToken).where(AuthToken.user_id == user.id))
    audit(db, user, "password.reset", user)
    db.commit()
