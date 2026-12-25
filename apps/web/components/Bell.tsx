"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { send } from "@/lib/api";

const CHANGED = "alerts-read";
const EVERY = 30_000;

/** Marks alerts as read and tells the bell. A failure only leaves them new, so nobody needs to hear about it. */
export async function markRead(what: { up_to: string } | { project_id: string }) {
  const result = await send<{ unread: number }>("POST", "/notifications/read", what).catch(() => null);
  if (result) window.dispatchEvent(new CustomEvent(CHANGED, { detail: result.unread }));
}

export function Bell({ first }: { first: number }) {
  const path = usePathname();
  const [unread, setUnread] = useState(first);

  useEffect(() => {
    const check = () => {
      if (!document.hidden) send<{ unread: number }>("GET", "/notifications/unread").then((r) => setUnread(r.unread), () => {});
    };
    const set = (e: Event) => setUnread((e as CustomEvent<number>).detail);
    check();
    const timer = setInterval(check, EVERY);
    document.addEventListener("visibilitychange", check);
    window.addEventListener(CHANGED, set);
    return () => { clearInterval(timer); document.removeEventListener("visibilitychange", check); window.removeEventListener(CHANGED, set); };
  }, [path]);

  return (
    <Link href="/alerts" aria-label={unread ? `Alerts, ${unread} new` : "Alerts"} aria-current={path === "/alerts" ? "page" : undefined}
      className="relative flex min-h-11 w-8 items-center justify-center border-b-2 border-transparent text-ash hover:text-bone aria-[current]:border-red aria-[current]:text-bone sm:w-11">
      <svg viewBox="0 0 24 24" className="size-6" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinejoin="round" aria-hidden="true">
        <path d="M6 10a6 6 0 0 1 12 0v4l2 4H4l2-4zM10 21h4" />
      </svg>
      {unread > 0 && <span aria-hidden="true" className="absolute right-0 top-0.5 min-w-5 bg-red px-1 text-center text-[0.72rem] leading-5 text-bone">{unread > 9 ? "9+" : unread}</span>}
    </Link>
  );
}
