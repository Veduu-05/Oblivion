from datetime import date, datetime
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    model_validator,
)

Category = Literal["Manufacturing", "Quality", "Automation", "Energy", "Maintenance", "Data"]
Industry = Literal["Automotive", "Food processing", "Metals", "Textiles", "Pharmaceuticals", "Water", "Logistics"]
Difficulty = Literal["beginner", "intermediate", "advanced"]
ChallengeStatus = Literal["draft", "published", "paused", "in_review", "resolved", "archived"]
Verification = Literal["pending", "verified", "rejected"]
ProjectStatus = Literal["active", "completed"]
Target = Literal["challenge", "proposal", "message", "file"]
Reason = Literal["spam", "abusive", "misleading", "confidential", "other"]
MilestoneStatus = Literal["planned", "in_progress", "done"]


def text(low: int, high: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=low, max_length=high)


def unique(values: list[str]) -> list[str]:
    return list({v.lower(): v for v in reversed(values)}.values())[::-1]


Email = Annotated[EmailStr, AfterValidator(str.lower)]
Password = Annotated[str, Field(min_length=10, max_length=128)]
Name = Annotated[str, text(2, 120)]
Body = Annotated[str, text(1, 4000)]
Skills = Annotated[list[Annotated[str, text(1, 60)]], Field(max_length=20), AfterValidator(unique)]


class OrganizationIn(BaseModel):
    name: Annotated[str, text(2, 180)]
    industry: Industry
    website: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200,
                                              pattern=r"^(https?://)?[\w-]+(\.[\w-]+)+(/\S*)?$")]


class RegisterIn(BaseModel):
    email: Email
    password: Password
    full_name: Name
    skills: Skills = []
    organization: OrganizationIn | None = None
    adult: Literal[True]  # they confirm they are 18 or older


class LoginIn(BaseModel):
    email: Email
    password: Annotated[str, Field(max_length=128)]


class EmailIn(BaseModel):
    email: Email


class TokenIn(BaseModel):
    token: Annotated[str, Field(max_length=200)]


class ResetIn(TokenIn):
    password: Password


class ProfileIn(BaseModel):
    full_name: Name
    skills: Skills


class ChallengeIn(BaseModel):
    title: Annotated[str, text(10, 140)]
    problem_statement: Annotated[str, text(40, 4000)]
    context: Body
    constraints: Body
    expected_outcome: Body
    industry: Industry
    category: Category
    difficulty: Difficulty
    skills: Annotated[Skills, Field(min_length=1)]


class SuggestIn(BaseModel):
    title: Annotated[str, text(0, 140)]
    problem_statement: Annotated[str, text(40, 4000)]


class SuggestOut(BaseModel):
    category: Category | None


class QuestionIn(BaseModel):
    question: Annotated[str, text(2, 300)]


class CitationOut(BaseModel):
    source: str
    quote: str


class AnswerOut(BaseModel):
    """`answer` is null when the brief doesn't say. [1] in it points to the first citation."""
    answer: str | None
    citations: list[CitationOut] = []


class ChallengeStatusIn(BaseModel):
    status: ChallengeStatus


class ProposalIn(BaseModel):
    title: Annotated[str, text(10, 140)]
    approach: Annotated[str, text(40, 4000)]
    skills: Annotated[Skills, Field(min_length=1)]
    estimated_timeline: Annotated[str, text(1, 100)]
    assumptions: Annotated[str, text(0, 1000)] = ""


class ProposalStatusIn(BaseModel):
    status: Literal["under_review", "needs_changes", "accepted", "rejected", "withdrawn"]
    feedback: Annotated[str, text(0, 2000)] = ""


class VerificationIn(BaseModel):
    status: Verification


class AccountStatusIn(BaseModel):
    status: Literal["active", "suspended"]
    reason: Annotated[str, text(0, 500)] = ""


class ReportIn(BaseModel):
    target_type: Target
    target_id: UUID
    reason: Reason
    details: Annotated[str, text(0, 1000)] = ""


class DecisionIn(BaseModel):
    status: Literal["dismissed", "resolved", "removed"]


class ProjectStatusIn(BaseModel):
    status: ProjectStatus


class MessageIn(BaseModel):
    body: Body


class MilestoneIn(BaseModel):
    title: Annotated[str, text(2, 140)]
    due_date: date | None = None


class MilestoneStatusIn(BaseModel):
    status: MilestoneStatus


class ReadIn(BaseModel):
    up_to: AwareDatetime | None = None
    project_id: UUID | None = None

    @model_validator(mode="after")
    def exactly_one(self) -> Self:
        if (self.up_to is None) == (self.project_id is None):
            raise ValueError("Send either up_to or project_id")
        return self


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class OrganizationOut(Out):
    id: UUID
    name: str
    industry: str
    website: str
    verification_status: Verification


class UserOut(Out):
    id: UUID
    email: str
    full_name: str
    skills: list[str]
    role: Literal["contributor", "admin"]
    email_verified: bool
    organization: OrganizationOut | None
    unread: int


class UnreadOut(BaseModel):
    unread: int


class NotificationOut(Out):
    id: UUID
    type: str
    target_id: UUID
    payload: dict[str, Any]
    read_at: datetime | None
    created_at: datetime


class PublicOrganization(Out):
    id: UUID
    name: str
    verification_status: Verification


class ChallengeOut(Out):
    id: UUID
    slug: str
    title: str
    organization: PublicOrganization
    problem_statement: str
    context: str
    constraints: str
    expected_outcome: str
    industry: str
    category: str
    difficulty: str
    skills: list[str]
    status: ChallengeStatus
    published_at: datetime | None
    saved: bool = False


class ChallengePage(BaseModel):
    items: list[ChallengeOut]
    total: int


class ChallengeRef(Out):
    slug: str
    title: str


class Person(Out):
    full_name: str


class AccountOut(Out):
    id: UUID
    full_name: str
    email: str
    status: Literal["active", "suspended"]
    suspension_reason: str | None


class ReportOut(Out):
    id: UUID
    target_type: Target
    challenge: ChallengeRef
    content: str
    reason: Reason
    details: str
    reporter: Person
    author: AccountOut
    created_at: datetime


class ProposalOut(Out):
    id: UUID
    challenge: ChallengeRef
    contributor: Person
    title: str
    approach: str
    skills: list[str]
    estimated_timeline: str
    assumptions: str
    status: str
    organization_feedback: str
    created_at: datetime


class MessageOut(BaseModel):
    id: UUID
    sender: str
    mine: bool
    body: str
    created_at: datetime


class FileOut(Out):
    id: UUID
    name: str
    size_bytes: int
    sender: str
    mine: bool
    can_delete: bool
    created_at: datetime


class MilestoneOut(Out):
    id: UUID
    title: str
    due_date: date | None
    status: MilestoneStatus


class ProjectSummary(Out):
    id: UUID
    status: ProjectStatus
    challenge: ChallengeRef
    organization: PublicOrganization
    last_message_at: datetime | None


class ProjectOut(Out):
    id: UUID
    status: ProjectStatus
    challenge: ChallengeRef
    organization: PublicOrganization
    contributors: list[Person]
    milestones: list[MilestoneOut]
    is_company: bool
