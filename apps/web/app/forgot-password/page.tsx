import type { Metadata } from "next";
import { Suspense } from "react";
import { ForgotForm } from "@/components/AccountForms";

export const metadata: Metadata = { title: "Forgot password" };

export default function Page() {
  return (
    <div className="shell pt-14 md:pt-20">
      <h1 className="mb-10 text-[clamp(2.8rem,7vw,6rem)]">Locked out?</h1>
      <Suspense><ForgotForm /></Suspense>
    </div>
  );
}
