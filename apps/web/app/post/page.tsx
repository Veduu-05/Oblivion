import type { Metadata } from "next";
import Link from "next/link";
import { CompanyForm } from "@/components/AccountForms";
import { ActionButton } from "@/components/ActionButton";
import type { Challenge } from "@/lib/challenges";
import { getUser, load } from "@/lib/server";
import { PostForm } from "./PostForm";

export const metadata: Metadata = { title: "Post a challenge" };

export default async function Page({ searchParams }: { searchParams: Promise<{ edit?: string }> }) {
  const [user, { edit }] = [await getUser(), await searchParams];
  const org = user?.organization;
  const existing = org && edit ? await load<Challenge>(`/challenges/${encodeURIComponent(edit)}`) : undefined;
  return (
    <div className="shell pt-14 md:pt-20">
      <h1 className="mb-10 max-w-[12ch] text-[clamp(2.8rem,7vw,6rem)]">{existing ? "Edit the challenge" : "Tell us what’s broken"}</h1>
      {!user ? (
        <div className="max-w-xl">
          <p className="mb-6 text-xl">Challenges come from registered companies, so contributors know who they’re working for.</p>
          <div className="flex flex-wrap gap-3"><Link href="/join?next=/post" className="btn">Register a company</Link><Link href="/sign-in?next=/post" className="btn btn-line">Sign in</Link></div>
        </div>
      ) : !user.email_verified ? (
        <div className="max-w-xl"><p className="mb-6 text-xl">Confirm your email first. We sent a link to {user.email}.</p><ActionButton path="/auth/resend-verification">Send it again</ActionButton></div>
      ) : !org ? (
        <><p className="mb-6 max-w-xl text-xl">Register your company to post. An administrator checks it before anything goes public.</p><CompanyForm /></>
      ) : <PostForm key={existing?.id} organization={org} challenge={existing} />}
    </div>
  );
}
