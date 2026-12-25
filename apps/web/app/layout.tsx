import "@fontsource/carlito/latin-700.css";
import "./globals.css";
import type { Metadata, Viewport } from "next";
import { getUser } from "@/lib/server";
import { SiteFooter, SiteHeader } from "@/components/Site";

export const metadata: Metadata = {
  title: { default: "OBLIVION: industrial challenges, open to anyone who can solve them", template: "%s | OBLIVION" },
  description: "Verified companies post real industrial problems. Students, developers and engineers send back solutions.",
};
export const viewport: Viewport = { themeColor: "#0c0a0a" };

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a href="#main" className="btn fixed left-2 top-2 z-50 -translate-y-20 focus:translate-y-0">Skip to content</a>
        <SiteHeader unread={(await getUser())?.unread ?? null} />
        <main id="main" className="min-h-[70svh]">{children}</main>
        <SiteFooter />
      </body>
    </html>
  );
}
