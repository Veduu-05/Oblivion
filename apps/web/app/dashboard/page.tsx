import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { CompanyForm } from "@/components/AccountForms";
import { ActionButton } from "@/components/ActionButton";
import { ChallengeRow } from "@/components/ChallengeRow";
import { ReportButton } from "@/components/ReportButton";
import { When } from "@/components/When";
import { REASONS, type Account, type Organization, type Page, type Proposal, type Report, type User, type WorkspaceSummary } from "@/lib/api";
import { STATUS_LABEL, sharedSkills, type Challenge } from "@/lib/challenges";
import { getUser, load } from "@/lib/server";
import { AccountStatus, Confirm, ProfileForm, ReviewForm, Revise } from "./forms";

export const metadata: Metadata = { title: "Account" };

const PROPOSAL_LABEL = { submitted: "Waiting for review", under_review: "Being reviewed", needs_changes: "Changes requested", accepted: "Accepted", rejected: "Declined", withdrawn: "Withdrawn" };
const ORG_LABEL = { pending: "waiting for verification", verified: "verified", rejected: "not approved" };
const row = "border-t-2 border-seam py-6";
const split = `${row} flex flex-wrap items-center justify-between gap-4`;
const quiet = "min-h-11 text-ash underline underline-offset-4 hover:text-bone";
const link = "text-bone underline decoration-red decoration-2 underline-offset-4";

export default async function Dashboard({ searchParams }: { searchParams: Promise<{ person?: string | string[] }> }) {
  const user = await getUser();
  if (!user) redirect("/sign-in");
  return (
    <div className="shell pt-14 md:pt-20">
      <div className="mb-14 flex flex-wrap items-end justify-between gap-6">
        <h1 className="break-words text-[clamp(2.6rem,6vw,5rem)]">{user.organization?.name ?? user.full_name}</h1>
        <ActionButton path="/auth/logout" goTo="/" className="btn btn-line">Sign out</ActionButton>
      </div>
      <div className="space-y-20">
        {!user.email_verified && (
          <div className="flex flex-wrap items-center justify-between gap-6 bg-red p-6 md:p-8">
            <p className="max-w-lg text-2xl leading-tight">Confirm your email to send proposals or post challenges. The link went to {user.email}.</p>
            <ActionButton path="/auth/resend-verification" className="btn btn-ink">Send it again</ActionButton>
          </div>
        )}
        {user.role === "admin" ? <Admin person={String((await searchParams).person ?? "").slice(0, 120)} /> : user.organization ? <Company org={user.organization} /> : <Contributor user={user} />}
      </div>
    </div>
  );
}

function Block({ title, empty, children }: { title: string; empty: React.ReactNode; children: React.ReactNode[] }) {
  return (
    <section>
      <h2 className="mb-6 text-3xl md:text-4xl">{title}</h2>
      {children.length ? <ul>{children}</ul> : <p className="border-t-2 border-seam py-6 text-xl text-ash">{empty}</p>}
    </section>
  );
}

function Workspaces({ list }: { list: WorkspaceSummary[] }) {
  if (!list.length) return null;
  return (
    <Block title="Workspaces" empty="">
      {list.map((w) => (
        <li key={w.id} className={split}>
          <div className="min-w-0">
            <h3 className="break-words text-2xl"><Link href={`/workspaces/${w.id}`} className="hover:text-ember">{w.challenge.title}</Link></h3>
            <p className="mt-1 text-ash">{w.organization.name}. {w.status === "completed" ? "Finished" : w.last_message_at ? <>Last message <When at={w.last_message_at} /></> : "No messages yet"}</p>
          </div>
          <Link href={`/workspaces/${w.id}`} className="btn" aria-label={`Open the workspace for ${w.challenge.title}`}>Open</Link>
        </li>
      ))}
    </Block>
  );
}

async function Contributor({ user }: { user: User }) {
  const [workspaces, proposals, matches, saved] = await Promise.all([
    load<WorkspaceSummary[]>("/projects"), load<Proposal[]>("/users/me/proposals"), load<Challenge[]>("/users/me/matches"), load<Page>("/challenges?saved=true&size=50"),
  ]);
  return (
    <>
      <Workspaces list={workspaces} />
      <Block title="Your proposals" empty={<>None yet. <Link href="/challenges" className={link}>Find a challenge to answer</Link>.</>}>
        {proposals.map((p) => (
          <li key={p.id} className={`${row} flex flex-wrap justify-between gap-x-10 gap-y-2`}>
            <div className="min-w-0">
              <h3 className="break-words text-2xl">{p.title}</h3>
              <Link href={`/challenges/${p.challenge.slug}`} className="mt-1 inline-flex min-h-11 items-center text-ash hover:text-bone">{p.challenge.title}</Link>
              {p.organization_feedback && <p className="mt-2 max-w-[62ch] whitespace-pre-line break-words">“{p.organization_feedback}”</p>}
            </div>
            <div className="flex items-start gap-6">
              <p className={`flex min-h-11 items-center ${p.status === "accepted" || p.status === "needs_changes" ? "text-bone" : "text-ash"}`}>{PROPOSAL_LABEL[p.status]}</p>
              {(p.status === "submitted" || p.status === "under_review" || p.status === "needs_changes") && <ActionButton method="PATCH" path={`/proposals/${p.id}/status`} body={{ status: "withdrawn" }} className={quiet}>Withdraw</ActionButton>}
            </div>
            {p.status === "needs_changes" && <Revise proposal={p} />}
          </li>
        ))}
      </Block>
      <Block title="Matches your skills" empty={user.skills.length ? "No open challenge uses your skills right now." : "Add your skills below to see matches here."}>
        {matches.map((c) => <ChallengeRow key={c.id} challenge={c} note={`You both list ${sharedSkills(c, user.skills).join(" and ")}`} />)}
      </Block>
      <Block title="Saved" empty="Bookmark a challenge to keep it here.">
        {saved.items.map((c) => <ChallengeRow key={c.id} challenge={c} />)}
      </Block>
      <section><h2 className="mb-6 text-3xl md:text-4xl">Your details</h2><ProfileForm user={user} /></section>
    </>
  );
}

async function Company({ org }: { org: Organization }) {
  const [workspaces, own, received] = await Promise.all([
    load<WorkspaceSummary[]>("/projects"), load<Challenge[]>(`/organizations/${org.id}/challenges`), load<Proposal[]>(`/organizations/${org.id}/proposals`),
  ]);
  const verified = org.verification_status === "verified";
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-6 bg-red p-6 md:p-8">
        <p className="max-w-lg text-2xl leading-tight">{verified ? "Your company is verified. Challenges go live as soon as you publish them." : `Your company is ${ORG_LABEL[org.verification_status]}. Drafts can’t be published yet.`}</p>
        <Link href="/post" className="btn btn-ink">Post a challenge</Link>
      </div>
      {org.verification_status === "rejected" && <section><h2 className="mb-6 text-3xl md:text-4xl">Correct your company details</h2><CompanyForm rejected={org} /></section>}
      <Workspaces list={workspaces} />
      <Block title="Proposals to review" empty="No proposals yet. They appear here as soon as someone answers one of your challenges.">
        {received.map((p) => (
          <li key={p.id} className={`${row} grid gap-6 md:grid-cols-[1fr_20rem]`}>
            <div className="min-w-0 break-words">
              <h3 className="text-2xl">{p.title}</h3>
              <p className="mt-1 text-ash">{p.contributor.full_name}, for “{p.challenge.title}”</p>
              <p className="mt-4 max-w-[62ch] whitespace-pre-line text-lg">{p.approach}</p>
              <p className="mt-3 max-w-[62ch] text-ash">{p.estimated_timeline}. {p.skills.join(", ")}.{p.assumptions && ` Assumes: ${p.assumptions}`}</p>
              {p.organization_feedback && <p className="mt-4 max-w-[62ch] whitespace-pre-line">{p.status === "submitted" ? "This is a new version. You asked: " : "You wrote: "}“{p.organization_feedback}”</p>}
              <ReportButton type="proposal" id={p.id} what={`the proposal ${p.title}`} />
            </div>
            {p.status === "accepted" || p.status === "rejected" || p.status === "needs_changes" ? (
              <div className="flex items-start gap-4 md:justify-end"><p className="flex min-h-11 items-center">{PROPOSAL_LABEL[p.status]}</p><ActionButton method="PATCH" path={`/proposals/${p.id}/status`} body={{ status: "under_review" }} className={quiet}>Undo</ActionButton></div>
            ) : <ReviewForm proposalId={p.id} />}
          </li>
        ))}
      </Block>
      <Block title="Your challenges" empty="You haven’t posted anything yet.">
        {own.map((c) => {
          const status = (to: Challenge["status"], label: string, className: string, disabled = false) =>
            <ActionButton path={`/challenges/${c.id}/status`} body={{ status: to }} className={className} disabled={disabled}>{label}</ActionButton>;
          return (
            <li key={c.id} className={split}>
              <div className="min-w-0"><h3 className="break-words text-2xl"><Link href={`/challenges/${c.slug}`} className="hover:text-ember">{c.title}</Link></h3><p className="mt-1 text-ash">{STATUS_LABEL[c.status]}</p></div>
              <div className="flex flex-wrap items-start gap-x-5 gap-y-3">
                {c.status !== "archived" && c.status !== "resolved" && <Link href={`/post?edit=${c.slug}`} className={`${quiet} inline-flex items-center`}>Edit</Link>}
                {(c.status === "published" || c.status === "in_review") && status("resolved", "Mark solved", quiet)}
                {c.status === "published" && status("paused", "Pause", "btn btn-line")}
                {(c.status === "draft" || c.status === "paused") && status("published", "Publish", "btn", !verified)}
              </div>
            </li>
          );
        })}
      </Block>
    </>
  );
}

const WHAT = { challenge: "Challenge", proposal: "Proposal for", message: "Message in", file: "File in" };

async function Admin({ person }: { person: string }) {
  // shortcut: first 50 live challenges, add paging when moderation outgrows one screen.
  const [reports, accounts, orgs, live] = await Promise.all([
    load<Report[]>("/admin/reports"), load<Account[]>(`/admin/users?q=${encodeURIComponent(person)}`), load<Organization[]>("/admin/organizations"), load<Page>("/challenges?size=50"),
  ]);
  const decide = (o: Organization, status: Organization["verification_status"], label: string, className: string) =>
    <ActionButton method="PATCH" path={`/admin/organizations/${o.id}/verification`} body={{ status }} className={className}>{label}</ActionButton>;
  return (
    <>
      <Block title="Reports to review" empty="Nothing has been reported.">
        {reports.map((r) => {
          const path = `/admin/reports/${r.id}`;
          return (
            <li key={r.id} className={`${row} space-y-4`}>
              <div>
                <h3 className="break-words text-2xl">{WHAT[r.target_type]} “{r.challenge.title}”</h3>
                <p className="mt-1 break-words text-ash">By {r.author.full_name} ({r.author.email}{r.author.status === "suspended" && ", suspended"}). Reported by {r.reporter.full_name}, <When at={r.created_at} />.</p>
              </div>
              <p className="max-w-[62ch] whitespace-pre-line break-words text-lg">{REASONS[r.reason]}{r.details && `: ${r.details}`}</p>
              <div tabIndex={0} role="region" aria-label="What was reported" className="max-h-60 max-w-[70ch] overflow-y-auto whitespace-pre-line break-words bg-coal p-4">{r.content}</div>
              <div className="flex flex-wrap items-start gap-3">
                {r.target_type === "file" && <a href={`/api/v1${path}/file`} download className="btn btn-line">Download the file</a>}
                {r.target_type === "challenge" && <Link href={`/challenges/${r.challenge.slug}`} className="btn btn-line">Open it</Link>}
                {r.target_type !== "proposal" && <Confirm label="Remove it" about={r.challenge.title} sure="Remove for good" method="PATCH" path={path} body={{ status: "removed" }} />}
                {r.author.status === "active" && <AccountStatus account={r.author} />}
                <ActionButton method="PATCH" path={path} body={{ status: "resolved" }} className="btn btn-line">Mark as handled</ActionButton>
                <ActionButton method="PATCH" path={path} body={{ status: "dismissed" }} className={quiet}>Nothing wrong</ActionButton>
              </div>
            </li>
          );
        })}
      </Block>
      <section>
        <h2 className="mb-6 text-3xl md:text-4xl">Accounts</h2>
        <form action="/dashboard" className="mb-6 flex max-w-xl flex-wrap items-end gap-3">
          <label className="min-w-0 grow">Name or email<input name="person" type="search" defaultValue={person} maxLength={120} className="field mt-1" /></label>
          <button className="btn">Find</button>
        </form>
        {accounts.length === 0 && <p className="border-t-2 border-seam py-6 text-xl text-ash">{person ? "No account matches." : "Nobody is suspended. Search to find an account."}</p>}
        <ul>
          {accounts.map((a) => (
            <li key={a.id} className={split}>
              <div className="min-w-0 break-words"><h3 className="text-2xl">{a.full_name}</h3><p className="mt-1 text-ash">{a.email}{a.status === "suspended" && `, suspended: ${a.suspension_reason ?? "no reason given"}`}</p></div>
              <AccountStatus account={a} />
            </li>
          ))}
        </ul>
      </section>
      <Block title="Companies to verify" empty="Nobody is waiting.">
        {orgs.filter((o) => o.verification_status === "pending").map((o) => (
          <li key={o.id} className={split}>
            <div><h3 className="text-2xl">{o.name}</h3><p className="mt-1 text-ash">{o.industry}, {o.website}</p></div>
            <div className="flex gap-3">{decide(o, "verified", "Verify", "btn")}{decide(o, "rejected", "Reject", "btn btn-line")}</div>
          </li>
        ))}
      </Block>
      <Block title="Decided" empty="No decisions yet.">
        {orgs.filter((o) => o.verification_status !== "pending").map((o) => (
          <li key={o.id} className={split}><p className="text-xl">{o.name}, <span className="text-ash">{ORG_LABEL[o.verification_status]}</span></p>{decide(o, "pending", "Reopen", quiet)}</li>
        ))}
      </Block>
      <Block title="Live challenges" empty="Nothing is published.">
        {live.items.map((c) => (
          <li key={c.id} className={split}>
            <div><h3 className="text-xl"><Link href={`/challenges/${c.slug}`} className="hover:text-ember">{c.title}</Link></h3><p className="text-ash">{c.organization.name}</p></div>
            <Confirm label="Take down" about={c.title} sure="Take down for good" path={`/challenges/${c.id}/status`} body={{ status: "archived" }} />
          </li>
        ))}
      </Block>
    </>
  );
}
