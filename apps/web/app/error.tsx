"use client";
import { useRouter } from "next/navigation";
import { startTransition } from "react";

export default function ErrorPage({ reset }: { reset: () => void }) {
  const router = useRouter();
  return (
    <div className="shell py-24">
      <h1 className="mb-4 max-w-[14ch] text-5xl">We can’t load this right now</h1>
      <p className="mb-6 text-xl text-ash">The server didn’t answer. Try again in a moment.</p>
      <button type="button" className="btn" onClick={() => startTransition(() => { router.refresh(); reset(); })}>Try again</button>
    </div>
  );
}
