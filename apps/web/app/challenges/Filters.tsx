"use client";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useRef, useState, useTransition } from "react";
import { FILTERS } from "./options";

export function Filters({ total }: { total: number }) {
  const params = useSearchParams();
  const path = usePathname();
  const router = useRouter();
  const [pending, start] = useTransition();
  const [text, setText] = useState(params.get("q") ?? "");
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const go = (query: string) => start(() => router.replace(query ? `${path}?${query}` : path, { scroll: false }));
  const set = (key: string, value: string) => {
    // Read the live address: a delayed search must not undo a filter picked meanwhile.
    const next = new URLSearchParams(window.location.search);
    if (value) next.set(key, value); else next.delete(key);
    next.delete("page");
    go(next.toString());
  };

  return (
    <>
      <form role="search" onSubmit={(e) => { e.preventDefault(); clearTimeout(timer.current); set("q", text); }} className="grid grid-cols-2 gap-4 lg:grid-cols-6">
        <label className="col-span-2">Search
          <input type="search" className="field mt-1" value={text} maxLength={200} placeholder="bearing vibration, heat, Python" onChange={(e) => {
            const value = e.target.value;
            setText(value);
            clearTimeout(timer.current);
            timer.current = setTimeout(() => set("q", value), 300);
          }} />
        </label>
        {FILTERS.map(([key, label, options]) => (
          <label key={key}>{label}
            <select className="field mt-1" value={params.get(key) ?? ""} onChange={(e) => set(key, e.target.value)}>
              <option value="">Any</option>
              {options.map(([v, name]) => <option key={v} value={v}>{name}</option>)}
            </select>
          </label>
        ))}
      </form>
      <div className="mb-6 mt-5 flex min-h-11 flex-wrap items-center gap-x-8">
        <label className="flex min-h-11 items-center gap-3"><input type="checkbox" className="size-5 accent-red" checked={params.get("saved") === "true"} onChange={(e) => set("saved", e.target.checked ? "true" : "")} />Saved only</label>
        <p role="status" className="text-ash">{pending ? "Searching" : `${total} ${total === 1 ? "challenge" : "challenges"}`}</p>
        {params.size > 0 && <button type="button" className="min-h-11 underline underline-offset-4" onClick={() => { clearTimeout(timer.current); setText(""); go(""); }}>Clear filters</button>}
      </div>
    </>
  );
}
