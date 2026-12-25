"use client";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { Field, formValues, splitList } from "@/components/Field";
import { send, type Organization } from "@/lib/api";
import { CATEGORIES, DIFFICULTIES, INDUSTRIES, type Category, type Challenge } from "@/lib/challenges";
import { useAction } from "@/lib/useAction";

export function PostForm({ organization, challenge }: { organization: Organization; challenge?: Challenge }) {
  const router = useRouter();
  const { busy, error, run } = useAction();
  // Remembered so that retrying after a failed publish updates the draft instead of creating a second one.
  const id = useRef(challenge?.id);
  const [suggested, setSuggested] = useState<Category | null>(null);
  // A hint only: if it fails, the form works the same without it.
  const suggest = async (form: HTMLFormElement) => {
    const { title, problem_statement, category: chosen } = formValues(form);
    if (problem_statement.length < 40) return;
    const { category } = await send<{ category: Category | null }>("POST", "/challenges/suggest-category", { title, problem_statement }).catch(() => ({ category: null }));
    setSuggested(category === chosen ? null : category);
  };
  const verified = organization.verification_status === "verified";
  const canPublish = verified && (!challenge || challenge.status === "draft" || challenge.status === "paused");

  return (
    <form className="max-w-3xl space-y-6" onSubmit={async (e) => {
      e.preventDefault();
      const v = formValues(e.currentTarget);
      const publish = (e.nativeEvent as SubmitEvent).submitter?.getAttribute("value") === "publish";
      const done = await run(async () => {
        const body = { ...v, skills: splitList(v.skills) };
        const saved = await send<Challenge>(id.current ? "PATCH" : "POST", id.current ? `/challenges/${id.current}` : "/challenges", body);
        id.current = saved.id;
        if (publish) await send("POST", `/challenges/${saved.id}/status`, { status: "published" });
      });
      if (done) { router.push("/dashboard"); router.refresh(); }
    }}>
      {!verified && <p className="border-l-4 border-red bg-coal p-4">{organization.name} isn’t verified yet. You can save a draft now and publish once an administrator approves the company.</p>}
      <Field label="Title" name="title" required minLength={10} maxLength={140} defaultValue={challenge?.title} hint="Say what goes wrong, in 10 to 140 characters." />
      <Field label="Problem" name="problem_statement" long onBlur={(e) => { if (e.currentTarget.form) void suggest(e.currentTarget.form); }} required minLength={40} maxLength={4000} defaultValue={challenge?.problem_statement} hint="What happens now, and what it costs you. At least 40 characters." />
      <div className="grid gap-5 sm:grid-cols-3">
        <Field label="Category" name="category" options={CATEGORIES} required defaultValue={challenge?.category} />
        <Field label="Industry" name="industry" options={INDUSTRIES} required defaultValue={challenge?.industry ?? organization.industry} />
        <Field label="Difficulty" name="difficulty" options={DIFFICULTIES} required defaultValue={challenge?.difficulty} />
      </div>
      <p role="status" className={suggested ? "" : "hidden"}>
        {suggested && <>This reads like {suggested}. <button type="button" className="min-h-11 underline decoration-red decoration-2 underline-offset-4" onClick={(e) => { (e.currentTarget.form!.elements.namedItem("category") as HTMLSelectElement).value = suggested; setSuggested(null); }}>Use this category</button></>}
      </p>
      <Field label="Context" name="context" long required maxLength={4000} defaultValue={challenge?.context} hint="Equipment, volumes, data you can share. Leave out anything confidential." />
      <Field label="Constraints" name="constraints" long required maxLength={4000} defaultValue={challenge?.constraints} hint="Space, budget, safety rules, things that can’t change." />
      <Field label="Expected outcome" name="expected_outcome" long required maxLength={4000} defaultValue={challenge?.expected_outcome} hint="What a useful answer would show you." />
      <Field label="Useful skills" name="skills" required maxLength={300} defaultValue={challenge?.skills.join(", ")} hint="Separate them with commas." />
      {error && <p role="alert" className="text-ember">{error}</p>}
      <div className="flex flex-wrap gap-3">
        {canPublish && <button className="btn" value="publish" disabled={busy}>Publish challenge</button>}
        <button className={`btn ${canPublish ? "btn-line" : ""}`} value="save" disabled={busy}>{challenge ? "Save changes" : "Save draft"}</button>
      </div>
    </form>
  );
}
