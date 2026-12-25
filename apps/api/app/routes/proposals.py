from uuid import UUID

from fastapi import APIRouter, HTTPException

from app.core.limits import limit
from app.deps import ConfirmedUser, CurrentUser, Db, can_manage
from app.models import Proposal
from app.notify import company_people, forget, notify
from app.routes.projects import admit, dismiss
from app.schemas import ProposalIn, ProposalOut, ProposalStatusIn

router = APIRouter(prefix="/proposals", tags=["proposals"])

OPEN = {"submitted", "under_review"}


@router.put("/{proposal_id}")
def resubmit(proposal_id: UUID, body: ProposalIn, user: ConfirmedUser, db: Db) -> ProposalOut:
    """The author's new version, once the company has asked for changes."""
    limit(f"proposal:{user.id}", 20, 3600)
    proposal = db.get(Proposal, proposal_id, with_for_update={"of": Proposal})
    if not proposal or proposal.contributor_id != user.id:
        raise HTTPException(404, "Proposal not found.")
    if proposal.status != "needs_changes":
        raise HTTPException(409, "You can only edit a proposal while the company is waiting for changes.")
    if proposal.challenge.status in ("resolved", "archived"):
        raise HTTPException(409, "This challenge isn't taking proposals any more.")
    for field, value in body.model_dump().items():
        setattr(proposal, field, value)
    proposal.status = "submitted"  # the feedback stays, so the company can check the new version against it
    forget(db, "proposal_needs_changes", proposal.id)
    notify(db, company_people(db, proposal.challenge.organization_id), "proposal_resubmitted", proposal.id,
           title=proposal.challenge.title, name=user.full_name)
    db.commit()
    return ProposalOut.model_validate(proposal)


@router.patch("/{proposal_id}/status")
def change_status(proposal_id: UUID, body: ProposalStatusIn, user: CurrentUser, db: Db) -> ProposalOut:
    proposal = db.get(Proposal, proposal_id, with_for_update={"of": Proposal})
    author = proposal is not None and proposal.contributor_id == user.id
    if not proposal or not (author or can_manage(db, user, proposal.challenge.organization_id)):
        raise HTTPException(404, "Proposal not found.")
    if author != (body.status == "withdrawn"):
        raise HTTPException(403, "Only the author can withdraw, and only the company can decide.")
    if proposal.contributor.status != "active":
        raise HTTPException(409, "The account that sent this proposal is suspended.")
    if body.status == "needs_changes" and not body.feedback:
        raise HTTPException(422, "Write what you would like them to change.")
    # A decision or a request for changes can be taken back. A withdrawn proposal stays withdrawn.
    reopening = body.status == "under_review" and proposal.status in ("accepted", "rejected", "needs_changes")
    withdrawing = author and proposal.status == "needs_changes"
    if proposal.status not in OPEN and not reopening and not withdrawing:
        raise HTTPException(409, "This proposal is waiting for changes." if proposal.status == "needs_changes"
                            else f"This proposal is already {proposal.status}.")
    target_id = proposal.id
    if body.status == "accepted":
        target_id = admit(db, proposal)  # the notification leads to the workspace
    elif proposal.status == "accepted":
        dismiss(db, proposal)
    if author:
        for kind in ("proposal_received", "proposal_resubmitted", "proposal_needs_changes"):
            forget(db, kind, proposal.id)
    elif body.status != proposal.status:
        notify(db, [proposal.contributor_id], f"proposal_{body.status}", target_id, title=proposal.challenge.title,
               name=proposal.challenge.organization.name)
    proposal.status = body.status
    if not author:
        proposal.organization_feedback = body.feedback
    db.commit()
    return ProposalOut.model_validate(proposal)
