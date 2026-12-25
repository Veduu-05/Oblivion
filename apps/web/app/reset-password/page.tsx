import type { Metadata } from "next";
import { Suspense } from "react";
import { ResetForm } from "@/components/AccountForms";

export const metadata: Metadata = { title: "New password" };

export default function Page() {
  return (
    <div className="shell pt-14 md:pt-20">
      <h1 className="mb-10 text-[clamp(2.8rem,7vw,6rem)]">Choose a new password</h1>
      <Suspense><ResetForm /></Suspense>
    </div>
  );
}
