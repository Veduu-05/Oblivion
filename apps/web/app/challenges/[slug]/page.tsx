import type { Metadata } from "next";
import Link from "next/link";
import { cache } from "react";
import { Assistant } from "@/components/Assistant";
import { BookmarkButton } from "@/components/ChallengeRow";
import { PartPreview } from "@/components/PartPreview";
import { ProposalForm } from "@/components/ProposalForm";
import type { Proposal } from "@/lib/api";
import { ReportButton } from "@/components/ReportButton";
import { SECTIONS, STATUS_LABEL, type Challenge } from "@/lib/challenges";
import { getUser, load } from "@/lib/server";

type Props = { params: Promise<{ slug: string }> };
const getChallenge = cache((slug: string) => load<Challenge>(`/challenges/${encodeURIComponent(slug)}`));
const link = "underline decoration-red decoration-2 underline-offset-4";

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const c = await getChallenge((await params).slug);
  return { title: c.title, description: c.problem_statement.slice(0, 200) };
}

export default async function ChallengePage({ params }: Props) {
  const [c, user] = [await getChallenge((await params).slug), await getUser()];
  const mine = user?.organization?.id === c.organization.id;
  const sent = user && (await load<Proposal[]>("/users/me/proposals")).find((p) => p.challenge.slug === c.slug && p.status !== "withdrawn");

  return (
    <article>
      <header className="bg-red">
        <div className="shell grid items-center gap-6 py-10 md:grid-cols-[1.5fr_1fr] md:py-14">
          <div>
            <h1 className="break-words text-[clamp(2.4rem,5.2vw,4.8rem)]">{c.title}</h1>
            <p className="mt-6 text-xl">{c.organization.name}{c.organization.verification_status === "verified" ? ", verified" : " (not verified yet)"}</p>
          </div>
          <div className="h-64 md:h-96"><PartPreview category={c.category} /></div>
        </div>
      </header>

      <div className="shell grid gap-12 pt-14 md:grid-cols-[1fr_19rem] md:gap-20">
        <div className="min-w-0 space-y-12">
          {SECTIONS.map(([key, title]) => (
            <section key={key}>
              <h2 className="mb-3 text-3xl">{title}</h2>
              <p className="max-w-[62ch] whitespace-pre-line break-words text-xl leading-normal text-[#dccfca]">{c[key]}</p>
            </section>
          ))}
          <section><h2 className="mb-5 text-3xl">Ask the brief</h2><Assistant challenge={c} written={user?.email_verified && ["published", "in_review", "resolved"].includes(c.status) && c.organization.verification_status === "verified"} /></section>
          <section id="propose">
            <h2 className="mb-5 text-3xl">Send a proposal</h2>
            {sent?.status === "needs_changes" ? <p className="text-xl">{c.organization.name} asked for changes to your proposal. <Link href="/dashboard" className={link}>Revise it in your account</Link>.</p>
              : sent ? <p className="text-xl">Your proposal is with {c.organization.name}. <Link href="/dashboard" className={link}>Track it in your account</Link>.</p>
              : c.status !== "published" ? <p className="text-xl text-ash">This challenge isn’t taking proposals right now.</p>
              : !user ? <p className="text-xl"><Link href={`/join?next=/challenges/${c.slug}`} className={link}>Join</Link> or <Link href={`/sign-in?next=/challenges/${c.slug}`} className={link}>sign in</Link> to send a proposal.</p>
              : mine || user.role === "admin" ? <p className="text-xl text-ash">You can’t answer this challenge from this account.</p>
              : !user.email_verified ? <p className="text-xl"><Link href="/dashboard" className={link}>Confirm your email</Link> to send a proposal.</p>
              : <ProposalForm challengeId={c.id} skills={user.skills} />}
          </section>
          {user && !mine && user.role !== "admin" && <ReportButton type="challenge" id={c.id} what="this challenge" />}
        </div>
        <aside className="row-start-1 md:col-start-2">
          <dl className="grid grid-cols-2 gap-x-6 gap-y-5 md:sticky md:top-24 md:grid-cols-1">
            {[["Status", STATUS_LABEL[c.status]], ["Category", c.category], ["Industry", c.industry], ["Difficulty", c.difficulty[0].toUpperCase() + c.difficulty.slice(1)], ["Useful skills", c.skills.join(", ")]].map(([k, v]) => (
              <div key={k}><dt className="text-ash">{k}</dt><dd className="break-words text-xl leading-tight">{v}</dd></div>
            ))}
            <div className="col-span-full flex items-center gap-3">
              {mine ? <Link href={`/post?edit=${c.slug}`} className="btn">Edit</Link> : c.status === "published" && !sent && <a href="#propose" className="btn">Send a proposal</a>}
              <BookmarkButton challenge={c} />
            </div>
          </dl>
        </aside>
      </div>
    </article>
  );
}
