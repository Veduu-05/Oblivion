"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { send, safeNext, type Organization } from "@/lib/api";
import { INDUSTRIES } from "@/lib/challenges";
import { useAction } from "@/lib/useAction";
import { Field, formValues, splitList } from "./Field";

const link = "inline-flex min-h-11 items-center underline decoration-red decoration-2 underline-offset-4";
const Problem = ({ text }: { text: string }) => (text ? <p role="alert" className="text-ember">{text}</p> : null);
const NewPassword = () => <Field label="Password" name="password" type="password" autoComplete="new-password" required minLength={10} maxLength={128} hint="At least 10 characters. A short sentence works well." />;

function useEnter() {
  const router = useRouter();
  const next = useSearchParams().get("next");
  return { next, enter: () => { router.push(safeNext(next)); router.refresh(); } };
}

export function SignInForm() {
  const { next, enter } = useEnter();
  const { busy, error, run } = useAction();
  return (
    <form className="max-w-lg space-y-5" onSubmit={async (e) => {
      e.preventDefault();
      const v = formValues(e.currentTarget);
      if (await run(() => send("POST", "/auth/login", v))) enter();
    }}>
      <Field label="Email" name="email" type="email" autoComplete="email" required />
      <Field label="Password" name="password" type="password" autoComplete="current-password" required maxLength={128} />
      <Problem text={error} />
      <button className="btn" disabled={busy}>Sign in</button>
      <p className="flex flex-wrap gap-x-8"><Link href={next ? `/join?next=${encodeURIComponent(next)}` : "/join"} className={link}>Create an account</Link><Link href="/forgot-password" className={link}>Forgot your password?</Link></p>
    </form>
  );
}

const CompanyFields = ({ value }: { value?: Organization }) => (
  <>
    <Field label="Company name" name="company" required minLength={2} maxLength={180} autoComplete="organization" defaultValue={value?.name} />
    <Field label="Industry" name="industry" options={INDUSTRIES} required defaultValue={value?.industry} />
    <Field label="Company website" name="website" required maxLength={200} defaultValue={value?.website} hint="We use it to check that the company is real." />
  </>
);
const companyBody = (v: Record<string, string>) => ({ name: v.company, industry: v.industry, website: v.website });

export function JoinForm() {
  const { next, enter } = useEnter();
  const [company, setCompany] = useState(next === "/post");
  const { busy, error, run } = useAction();
  return (
    <form className="max-w-2xl space-y-5" onSubmit={async (e) => {
      e.preventDefault();
      const v = formValues(e.currentTarget);
      const body = { email: v.email, password: v.password, full_name: v.full_name, skills: company ? [] : splitList(v.skills), organization: company ? companyBody(v) : null, adult: v.adult === "on" };
      if (await run(() => send("POST", "/auth/register", body))) enter();
    }}>
      <fieldset className="grid grid-cols-2">
        <legend className="sr-only">Account type</legend>
        {([["I solve problems", false], ["I have a problem", true]] as const).map(([label, value]) => (
          <label key={label} className="flex min-h-20 cursor-pointer items-center justify-center bg-coal px-3 text-center text-xl leading-tight text-ash has-checked:bg-red has-checked:text-bone has-focus-visible:outline-3 has-focus-visible:outline-bone">
            <input type="radio" name="side" className="sr-only" checked={company === value} onChange={() => setCompany(value)} />{label}
          </label>
        ))}
      </fieldset>
      <Field label="Your name" name="full_name" required minLength={2} maxLength={120} autoComplete="name" />
      <Field label={company ? "Work email" : "Email"} name="email" type="email" autoComplete="email" required />
      <NewPassword />
      {company ? <CompanyFields /> : <Field label="Skills" name="skills" maxLength={300} hint="Separate them with commas. We match them to challenges." />}
      <label className="flex min-h-11 cursor-pointer items-center gap-3"><input type="checkbox" name="adult" required className="size-6 shrink-0 accent-red" />I am 18 or older</label>
      <Problem text={error} />
      <button className="btn" disabled={busy}>Create account</button>
      <p><Link href={next ? `/sign-in?next=${encodeURIComponent(next)}` : "/sign-in"} className={link}>I already have an account</Link></p>
    </form>
  );
}

/** Registers a company for someone already signed in, or sends corrected details after a rejection. */
export function CompanyForm({ rejected }: { rejected?: Organization }) {
  const router = useRouter();
  const { busy, error, run } = useAction();
  return (
    <form className="max-w-2xl space-y-5" onSubmit={async (e) => {
      e.preventDefault();
      const body = companyBody(formValues(e.currentTarget));
      if (await run(() => send("POST", rejected ? `/organizations/${rejected.id}/verification` : "/organizations", body))) router.refresh();
    }}>
      <CompanyFields value={rejected} />
      <Problem text={error} />
      <button className="btn" disabled={busy}>{rejected ? "Ask for another review" : "Register company"}</button>
    </form>
  );
}

export function ForgotForm() {
  const [sent, setSent] = useState(false);
  const { busy, error, run } = useAction();
  if (sent) return <p role="status" className="max-w-lg text-xl">If that email has an account, a reset link is on its way. It works for one hour.</p>;
  return (
    <form className="max-w-lg space-y-5" onSubmit={async (e) => {
      e.preventDefault();
      const v = formValues(e.currentTarget);
      if (await run(() => send("POST", "/auth/forgot-password", v))) setSent(true);
    }}>
      <Field label="Email" name="email" type="email" autoComplete="email" required />
      <Problem text={error} />
      <button className="btn" disabled={busy}>Send reset link</button>
    </form>
  );
}

export function ResetForm() {
  const router = useRouter();
  const { busy, error, run } = useAction();
  return (
    <form className="max-w-lg space-y-5" onSubmit={async (e) => {
      e.preventDefault();
      const v = formValues(e.currentTarget);
      if (await run(() => send("POST", "/auth/reset-password", { token: window.location.hash.slice(1), password: v.password }))) router.replace("/sign-in");
    }}>
      <NewPassword />
      <Problem text={error} />
      <button className="btn" disabled={busy}>Save password</button>
      <p><Link href="/forgot-password" className={link}>Get a new link</Link></p>
    </form>
  );
}

/** Needs a click, because mail scanners open links and would use the token up. */
export function VerifyForm() {
  const router = useRouter();
  const [done, setDone] = useState(false);
  const { busy, error, run } = useAction();
  if (done) return <p role="status" className="text-xl">Your email is confirmed. <Link href="/dashboard" className={link}>Go to your account</Link></p>;
  return (
    <div className="space-y-5">
      <button type="button" className="btn" disabled={busy} onClick={async () => {
        if (await run(() => send("POST", "/auth/verify-email", { token: window.location.hash.slice(1) }))) { setDone(true); router.refresh(); }
      }}>Confirm my email</button>
      <Problem text={error} />
    </div>
  );
}
