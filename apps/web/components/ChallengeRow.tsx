"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { STATUS_LABEL, type Challenge } from "@/lib/challenges";
import { ApiError, send } from "@/lib/api";

export function BookmarkButton({ challenge, className = "" }: { challenge: Challenge; className?: string }) {
  const router = useRouter();
  const [saved, setSaved] = useState(challenge.saved);
  const toggle = async () => {
    setSaved(!saved);
    try {
      await send(saved ? "DELETE" : "PUT", `/challenges/${challenge.id}/bookmark`);
      router.refresh();
    } catch (e) {
      setSaved(saved);
      if (e instanceof ApiError && e.status === 401) router.push(`/sign-in?next=/challenges/${challenge.slug}`);
    }
  };
  return (
    <button type="button" aria-pressed={saved} aria-label={`Save ${challenge.title}`} onClick={toggle}
      className={`inline-flex size-11 shrink-0 items-center justify-center hover:text-ember ${saved ? "text-ember" : ""} ${className}`}>
      <svg viewBox="0 0 24 24" className="size-6" fill={saved ? "currentColor" : "none"} stroke="currentColor" strokeWidth="2.2" aria-hidden="true"><path d="M6 3h12v18l-6-5-6 5z" /></svg>
    </button>
  );
}

export function ChallengeRow({ challenge: c, note }: { challenge: Challenge; note?: string }) {
  return (
    <li className="group relative grid grid-cols-[1fr_auto] gap-x-4 border-t-2 border-seam py-6 transition-colors hover:border-red md:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)_auto] md:gap-x-10">
      <div>
        <h3 className="text-2xl md:text-[1.9rem]">
          <Link href={`/challenges/${c.slug}`} className="after:absolute after:inset-0 group-hover:text-ember">{c.title}</Link>
        </h3>
        <p className="mt-2 text-ash">{c.organization.name}, {c.industry.toLowerCase()}</p>
      </div>
      <dl className="col-start-1 mt-3 text-ash md:col-start-2 md:mt-1">
        <dt className="sr-only">Type</dt><dd className="text-bone">{c.category}, {c.difficulty}{c.status !== "published" && ` (${STATUS_LABEL[c.status].toLowerCase()})`}</dd>
        <dt className="sr-only">{note ? "Why this is here" : "Skills"}</dt><dd>{note ?? c.skills.join(", ")}</dd>
      </dl>
      <BookmarkButton challenge={c} className="relative z-10 col-start-2 row-start-1 md:col-start-3" />
    </li>
  );
}
