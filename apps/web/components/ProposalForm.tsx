"use client";
import { useRouter } from "next/navigation";
import { Field, formValues, splitList } from "@/components/Field";
import { send, type Proposal } from "@/lib/api";
import { useAction } from "@/lib/useAction";

/** Sends a first proposal, or a new version of one the company wants changed. */
export function ProposalForm(props: { challengeId: string; skills: string[] } | { revising: Proposal }) {
  const router = useRouter();
  const { busy, error, run } = useAction();
  const old = "revising" in props ? props.revising : null;
  const [method, path, skills] = "revising" in props
    ? ["PUT", `/proposals/${props.revising.id}`, props.revising.skills] as const
    : ["POST", `/challenges/${props.challengeId}/proposals`, props.skills] as const;
  return (
    <form className="space-y-5 bg-coal p-5 md:p-8" onSubmit={async (e) => {
      e.preventDefault();
      const v = formValues(e.currentTarget);
      if (await run(() => send(method, path, { ...v, skills: splitList(v.skills) }))) router.refresh();
    }}>
      <Field label="Title" name="title" required minLength={10} maxLength={140} defaultValue={old?.title} />
      <Field label="Your approach" name="approach" long required minLength={40} maxLength={4000} defaultValue={old?.approach} hint="What you would do, in what order, and why it should work. At least 40 characters." />
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label="Skills you bring" name="skills" required maxLength={300} defaultValue={skills.join(", ")} hint="Separate them with commas." />
        <Field label="Timeline" name="estimated_timeline" required maxLength={100} defaultValue={old?.estimated_timeline} />
      </div>
      <Field label="Assumptions" name="assumptions" long maxLength={1000} defaultValue={old?.assumptions} hint="Anything you are taking for granted about their site or data." />
      {error && <p role="alert" className="text-ember">{error}</p>}
      <button className="btn" disabled={busy}>{old ? "Send the new version" : "Send proposal"}</button>
    </form>
  );
}
