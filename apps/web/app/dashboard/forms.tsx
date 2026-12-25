"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ActionButton } from "@/components/ActionButton";
import { Field, formValues, splitList } from "@/components/Field";
import { ProposalForm } from "@/components/ProposalForm";
import { send, type Account, type Proposal, type User } from "@/lib/api";
import { useAction } from "@/lib/useAction";

export function ReviewForm({ proposalId }: { proposalId: string }) {
  const router = useRouter();
  const { busy, error, run } = useAction();
  return (
    <form className="space-y-3" onSubmit={async (e) => {
      e.preventDefault();
      const status = (e.nativeEvent as SubmitEvent).submitter?.getAttribute("value");
      const { feedback } = formValues(e.currentTarget);
      if (await run(() => send("PATCH", `/proposals/${proposalId}/status`, { status, feedback }))) router.refresh();
    }}>
      <Field label="Message to them" name="feedback" long maxLength={2000} hint="Needed when you ask for changes. Accepting opens a workspace shared by everyone you accept for this challenge." />
      {error && <p role="alert" className="text-ember">{error}</p>}
      <div className="flex flex-wrap gap-3"><button className="btn" value="accepted" disabled={busy}>Accept</button><button className="btn btn-line" value="needs_changes" disabled={busy}>Ask for changes</button><button className="btn btn-line" value="rejected" disabled={busy}>Decline</button></div>
    </form>
  );
}

/** Opens the proposal for editing after the company asked for changes. */
export function Revise({ proposal }: { proposal: Proposal }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="mt-3 w-full max-w-4xl space-y-5">
      <button type="button" className={open ? "btn btn-line" : "btn"} aria-expanded={open} aria-label={open ? undefined : `Revise proposal: ${proposal.title}`} onClick={() => setOpen(!open)}>{open ? "Close without sending" : "Revise proposal"}</button>
      {open && <ProposalForm revising={proposal} />}
    </div>
  );
}

export function ProfileForm({ user }: { user: User }) {
  const router = useRouter();
  const { busy, error, run } = useAction();
  const [saved, setSaved] = useState(false);
  return (
    <form className="max-w-2xl space-y-5" onChange={() => setSaved(false)} onSubmit={async (e) => {
      e.preventDefault();
      const v = formValues(e.currentTarget);
      if (await run(() => send("PATCH", "/users/me", { full_name: v.full_name, skills: splitList(v.skills) }))) { setSaved(true); router.refresh(); }
    }}>
      <Field label="Your name" name="full_name" required minLength={2} maxLength={120} autoComplete="name" defaultValue={user.full_name} />
      <Field label="Skills" name="skills" maxLength={600} defaultValue={user.skills.join(", ")} hint="Separate them with commas." />
      {error && <p role="alert" className="text-ember">{error}</p>}
      <div className="flex items-center gap-5"><button className="btn" disabled={busy}>Save details</button>{saved && <p role="status" className="text-ash">Saved</p>}</div>
    </form>
  );
}

/** For actions that can't be undone: asks once more before running. */
export function Confirm({ label, about, sure, keep = "Keep it", ...action }: { label: string; about: string; sure: string; keep?: string } & Pick<React.ComponentProps<typeof ActionButton>, "method" | "path" | "body">) {
  const [asking, setAsking] = useState(false);
  if (!asking) return <button type="button" className="btn btn-line" aria-label={`${label}: ${about}`} onClick={() => setAsking(true)}>{label}</button>;
  return (
    <div className="flex flex-wrap items-start gap-3">
      <ActionButton {...action}>{sure}</ActionButton>
      <button type="button" className="btn btn-line" onClick={() => setAsking(false)}>{keep}</button>
    </div>
  );
}

/** Suspends an account with a reason, or lets a suspended one back in. */
export function AccountStatus({ account }: { account: Account }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const { busy, error, run } = useAction();
  const path = `/admin/users/${account.id}/status`;
  if (account.status === "suspended") return <ActionButton method="PATCH" path={path} body={{ status: "active" }} className="btn btn-line">Lift suspension</ActionButton>;
  if (!open) return <button type="button" className="btn btn-line" aria-label={`Suspend ${account.full_name}`} onClick={() => setOpen(true)}>Suspend account</button>;
  return (
    <form className="w-full max-w-md space-y-3" onSubmit={async (e) => {
      e.preventDefault();
      const { reason } = formValues(e.currentTarget);
      if (await run(() => send("PATCH", path, { status: "suspended", reason }))) { setOpen(false); router.refresh(); }
    }}>
      <Field label={`Why suspend ${account.full_name}?`} name="reason" long required maxLength={500} hint="They see this when they try to sign in. They are signed out at once. If this is a company’s only account, its challenges are hidden too." />
      {error && <p role="alert" className="text-ember">{error}</p>}
      <div className="flex flex-wrap gap-3"><button className="btn" disabled={busy}>Suspend</button><button type="button" className="btn btn-line" onClick={() => setOpen(false)}>Cancel</button></div>
    </form>
  );
}
