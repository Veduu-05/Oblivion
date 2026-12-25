"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Bell } from "./Bell";
import { Wordmark } from "./Wordmark";

export function SiteHeader({ unread }: { unread: number | null }) {
  const path = usePathname();
  const signedIn = unread !== null;
  const links = [["/challenges", "Challenges"], ["/post", "Post"], signedIn ? ["/dashboard", "Account"] : ["/sign-in", "Sign in"]];
  return (
    <header className="sticky top-0 z-40 bg-ink">
      <div className="shell flex h-16 items-center justify-between gap-3">
        <Link href="/" className="flex min-h-11 items-center"><Wordmark className={signedIn ? "w-[clamp(3.8rem,21vw,11.5rem)]" : "w-[clamp(4.6rem,28vw,11.5rem)]"} label="OBLIVION home" /></Link>
        <nav aria-label="Main" className="flex gap-3 text-[0.88rem] max-[359px]:gap-2 max-[359px]:text-[0.8rem] sm:gap-8 sm:text-lg">
          {links.map(([href, label]) => (
            <Link key={href} href={href} aria-current={path.startsWith(href) ? "page" : undefined}
              className="flex min-h-11 items-center border-b-2 border-transparent text-ash hover:text-bone aria-[current]:border-red aria-[current]:text-bone">
              {label}
            </Link>
          ))}
          {signedIn && <Bell first={unread} />}
        </nav>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="mt-24 overflow-hidden bg-red pt-14">
      <div className="shell flex flex-wrap items-end justify-between gap-6 pb-12">
        <p className="max-w-md text-2xl leading-tight">Somebody’s line is down right now. Yours might be the idea that restarts it.</p>
        <Link href="/challenges" className="btn btn-ink">Find a challenge</Link>
      </div>
      <Wordmark className="mx-auto mb-[2vw] block w-[96vw] text-ink" />
    </footer>
  );
}
