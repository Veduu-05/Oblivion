"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ActionButton } from "@/components/ActionButton";
import { Field, formValues } from "@/components/Field";
import { send, type Milestone } from "@/lib/api";
import { useAction } from "@/lib/useAction";

const LABEL = { planned: "Planned", in_progress: "In progress", done: "Done" } as const;
const day = (iso: string) => new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

export function Milestones({ path, list, open }: { path: string; list: Milestone[]; open: boolean }) {
  const router = useRouter();
  const { busy, error, run } = useAction();
  const done = list.filter((m) => m.status === "done").length;
  return (
    <section aria-labelledby="milestones" className="min-w-0">
      <h2 id="milestones" className="text-3xl md:text-4xl">Milestones</h2>
      <p className="mb-6 mt-2 text-ash">{list.length ? `${done} of ${list.length} done` : "Break the work into steps you can both check."}</p>
      <ul>{list.map((m) => <Row key={m.id} path={`${path}/milestones/${m.id}`} milestone={m} open={open} />)}</ul>
      {open && (
        <form className="space-y-4 border-t-2 border-seam pt-6" onSubmit={async (e) => {
          e.preventDefault();
          const form = e.currentTarget;
          const { title, due_date } = formValues(form);
          if (await run(() => send("POST", `${path}/milestones`, { title, due_date: due_date || null }))) { form.reset(); router.refresh(); }
        }}>
          <Field label="New milestone" name="title" required minLength={2} maxLength={140} />
          <Field label="Due" name="due_date" type="date" />
          {error && <p role="alert" className="text-ember">{error}</p>}
          <button className="btn btn-line" disabled={busy}>Add milestone</button>
        </form>
      )}
    </section>
  );
}

function Row({ path, milestone: m, open }: { path: string; milestone: Milestone; open: boolean }) {
  const router = useRouter();
  const { busy, error, run } = useAction();
  const [asking, setAsking] = useState(false);
  const quiet = "min-h-11 text-ash underline underline-offset-4 hover:text-bone";
  return (
    <li className="border-t-2 border-seam py-4">
      <h3 className={`break-words text-xl ${m.status === "done" ? "text-ash line-through" : ""}`}>{m.title}</h3>
      {m.due_date && <p className="mt-1 text-ash">Due {day(m.due_date)}</p>}
      {!open ? <p className="mt-1 text-ash">{LABEL[m.status]}</p> : (
        <div className="mt-2 flex flex-wrap items-center gap-x-5 gap-y-2">
          <select aria-label={`Progress of ${m.title}`} className="field !w-auto" value={m.status} disabled={busy} onChange={async (e) => {
            const status = e.target.value;
            if (await run(() => send("PATCH", path, { status }))) router.refresh();
          }}>{Object.entries(LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select>
          {asking ? (
            <>
              <ActionButton method="DELETE" path={path} className={quiet}>Delete for good</ActionButton>
              <button type="button" className={quiet} onClick={() => setAsking(false)}>Keep it</button>
            </>
          ) : <button type="button" className={quiet} aria-label={`Delete ${m.title}`} onClick={() => setAsking(true)}>Delete</button>}
        </div>
      )}
      {error && <p role="alert" className="mt-2 text-ember">{error}</p>}
    </li>
  );
}
