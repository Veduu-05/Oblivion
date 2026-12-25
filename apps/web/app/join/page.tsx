import type { Metadata } from "next";
import { Suspense } from "react";
import { JoinForm } from "@/components/AccountForms";

export const metadata: Metadata = { title: "Join" };

export default function Page() {
  return (
    <div className="shell pt-14 md:pt-20">
      <h1 className="mb-10 text-[clamp(2.8rem,7vw,6rem)]">Choose your side</h1>
      <Suspense><JoinForm /></Suspense>
    </div>
  );
}
