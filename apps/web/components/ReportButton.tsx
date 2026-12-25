"use client";
import { useState } from "react";
import { REASONS, send, type Report } from "@/lib/api";
import { useAction } from "@/lib/useAction";
import { Field, formValues } from "./Field";

/** A quiet link that opens a short form. `what` completes "Report …" for screen readers. */
export function ReportButton({ type, id, what }: { type: Report["target_type"]; id: string; what: string }) {
  const [step, setStep] = useState<"closed" | "open" | "sent">("closed");
  const { busy, error, run } = useAction();
  const quiet = "min-h-11 text-ash underline underline-offset-4 hover:text-bone";
  if (step === "sent") return <p role="status" className="py-2 text-ash">Reported. An administrator will look at it.</p>;
  if (step === "closed") return <button type="button" className={quiet} aria-label={`Report ${what}`} onClick={() => setStep("open")}>Report</button>;
  return (
    <form className="mt-3 w-full max-w-md space-y-3" onSubmit={async (e) => {
      e.preventDefault();
      const v = formValues(e.currentTarget);
      const reason = Object.entries(REASONS).find(([, label]) => label === v.reason)?.[0];
      if (await run(() => send("POST", "/reports", { target_type: type, target_id: id, reason, details: v.details }))) setStep("sent");
    }}>
      <Field label="What is wrong?" name="reason" options={Object.values(REASONS)} required />
      <Field label="Details" name="details" long maxLength={1000} hint={`An administrator will see this ${type} and your name. The person who wrote it won’t be told who reported it.`} />
      {error && <p role="alert" className="text-ember">{error}</p>}
      <div className="flex flex-wrap gap-x-5 gap-y-2"><button className="btn" disabled={busy}>Send report</button><button type="button" className={quiet} onClick={() => setStep("closed")}>Cancel</button></div>
    </form>
  );
}
