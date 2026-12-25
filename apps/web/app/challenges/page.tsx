import type { Metadata } from "next";
import Link from "next/link";
import { ChallengeRow } from "@/components/ChallengeRow";
import type { Page } from "@/lib/api";
import { load } from "@/lib/server";
import { Filters } from "./Filters";
import { FILTERS } from "./options";

export const metadata: Metadata = { title: "Challenges" };
const SIZE = 20;

export default async function Challenges({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const asked = await searchParams;
  const query = new URLSearchParams();
  // Hand-edited addresses can hold anything, so only known values go to the API.
  for (const [key, , options] of FILTERS) if (options.some(([v]) => v === asked[key])) query.set(key, String(asked[key]));
  if (typeof asked.q === "string" && asked.q) query.set("q", asked.q.slice(0, 200));
  if (asked.saved === "true") query.set("saved", "true");
  const page = Math.min(Math.max(Math.trunc(Number(asked.page)) || 1, 1), 1000);
  const { items, total } = await load<Page>(`/challenges?${query}&page=${page}&size=${SIZE}`);
  const pageLink = (n: number) => `/challenges?${new URLSearchParams([...query, ["page", String(n)]])}`;

  return (
    <div className="shell pt-14 md:pt-20">
      <h1 className="mb-10 text-[clamp(2.8rem,7vw,6rem)]">Pick your fight</h1>
      <Filters total={total} />
      {items.length > 0
        ? <ul>{items.map((c) => <ChallengeRow key={c.id} challenge={c} />)}</ul>
        : <p className="border-t-2 border-seam py-14 text-2xl">{query.has("saved") && query.size === 1 ? "Nothing saved yet. Use the bookmark on any challenge to keep it here." : "Nothing matches. Try other words or clear a filter."}</p>}
      {total > SIZE && (
        <nav aria-label="Pages" className="flex items-center gap-6 border-t-2 border-seam pt-6">
          {page > 1 && <Link href={pageLink(page - 1)} className="btn btn-line">Previous</Link>}
          <p className="text-ash">Page {page} of {Math.ceil(total / SIZE)}</p>
          {page * SIZE < total && <Link href={pageLink(page + 1)} className="btn btn-line">Next</Link>}
        </nav>
      )}
    </div>
  );
}
