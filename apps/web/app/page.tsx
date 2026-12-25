import Link from "next/link";
import { Assistant } from "@/components/Assistant";
import { ChallengeRow } from "@/components/ChallengeRow";
import { Machine } from "@/components/Machine";
import type { Page } from "@/lib/api";
import { getUser, load } from "@/lib/server";

const SIDES = [
  { title: "You can fix things", href: "/challenges", cta: "Find a challenge", steps: ["Search by skill, industry or plain words.", "Question the brief before you commit any time.", "Send your approach, timeline and assumptions.", "If it’s accepted, build it with the company."] },
  { title: "You have something broken", href: "/post", cta: "Post a challenge", steps: ["Register your company and get verified.", "Describe the problem, the limits and what good looks like.", "Read the proposals side by side.", "Accept the ones worth building."] },
];

export default async function Home() {
  // The landing page still opens when the API is down, just without challenges.
  const { items } = await load<Page>("/challenges?size=50").catch((): Page => ({ items: [], total: 0 }));
  const user = await getUser();
  return (
    <>
      <div className="-mt-16"><Machine challenges={items} /></div>

      {items[0] && (
      <section className="shell py-24 md:py-32">
        <div className="mb-10 flex flex-wrap items-end justify-between gap-6">
          <h2 className="text-[clamp(2.4rem,5vw,4.4rem)]">Broken right now</h2>
          <Link href="/challenges" className="btn btn-line">See all challenges</Link>
        </div>
        <ul>{items.slice(0, 5).map((c) => <ChallengeRow key={c.slug} challenge={c} />)}</ul>
      </section>
      )}

      <section className="grid md:grid-cols-2">
        {SIDES.map((side, i) => (
          <div key={side.title} className={`flex flex-col items-start px-[clamp(1.1rem,4vw,3.5rem)] py-16 md:py-24 ${i ? "bg-coal" : "bg-red"}`}>
            <h2 className="mb-10 max-w-[10ch] text-[clamp(2.4rem,5vw,4.4rem)]">{side.title}</h2>
            <ol className="mb-12 w-full max-w-lg flex-1">
              {side.steps.map((s, n) => (
                <li key={s} className={`flex gap-5 border-t-2 py-4 text-xl leading-snug ${i ? "border-seam" : "border-ink/40"}`}><span aria-hidden="true" className="w-5 shrink-0">{n + 1}</span>{s}</li>
              ))}
            </ol>
            <Link href={side.href} className={`btn ${i ? "" : "btn-ink"}`}>{side.cta}</Link>
          </div>
        ))}
      </section>

      {items[0] && (
      <section className="shell grid items-start gap-10 py-24 md:grid-cols-[1fr_1.25fr] md:gap-16 md:py-32">
        <div>
          <h2 className="mb-6 text-[clamp(2.4rem,5vw,4.4rem)]">Interrogate the brief</h2>
          <p className="max-w-md text-xl leading-snug text-ash">Every challenge has an assistant that answers only from what the company wrote. If the answer isn’t there, it tells you. Try it on “{items[0].title}”.</p>
        </div>
        <Assistant challenge={items[0]} written={user?.email_verified} />
      </section>
      )}
    </>
  );
}
