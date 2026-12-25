import type { Metadata } from "next";
import { Suspense } from "react";
import { VerifyForm } from "@/components/AccountForms";

export const metadata: Metadata = { title: "Confirm email" };

export default function Page() {
  return (
    <div className="shell pt-14 md:pt-20">
      <h1 className="mb-10 text-[clamp(2.8rem,7vw,6rem)]">One last check</h1>
      <Suspense><VerifyForm /></Suspense>
    </div>
  );
}
