import type { Metadata } from "next";
import Link from "next/link";
import { When } from "@/components/When";
import type { Alert } from "@/lib/api";
import { load } from "@/lib/server";
import { Seen } from "./Seen";

export const metadata: Metadata = { title: "Alerts" };

function describe({ type, target_id, payload: { title, name, count = 1 } }: Alert): [text: string, href: string] {
  switch (type) {
    case "message": return [count > 1 ? `${count} new messages in “${title}”, the last from ${name}` : `${name} wrote in “${title}”`, `/workspaces/${target_id}`];
    case "file": return [count > 1 ? `${count} new files in “${title}”, the last from ${name}` : `${name} shared a file in “${title}”`, `/workspaces/${target_id}`];
    case "proposal_accepted": return [`${name} accepted your proposal for “${title}”. Your workspace is open`, `/workspaces/${target_id}`];
    case "proposal_rejected": return [`${name} declined your proposal for “${title}”`, "/dashboard"];
    case "proposal_under_review": return [`${name} is reviewing your proposal for “${title}” again`, "/dashboard"];
    case "proposal_needs_changes": return [`${name} asked for changes to your proposal for “${title}”`, "/dashboard"];
    case "proposal_resubmitted": return [`${name} sent a new version of their proposal for “${title}”`, "/dashboard"];
    case "proposal_received": return [`${name} sent a proposal for “${title}”`, "/dashboard"];
    case "company_verified": return [`${name} is verified. You can publish challenges now`, "/dashboard"];
    case "company_rejected": return [`${name} was not approved. Correct the details to ask again`, "/dashboard"];
    case "report_received": return [`${name} sent a report about “${title}”`, "/dashboard"];
    case "report_reviewed": return [`An administrator reviewed your report about “${title}”`, "/dashboard"];
    case "challenge_taken_down": return [`An administrator took down “${title}”`, "/dashboard"];
  }
}

export default async function Alerts() {
  const alerts = await load<Alert[]>("/notifications");
  return (
    <div className="shell pt-14 md:pt-20">
      {alerts.length > 0 && <Seen upTo={alerts[0].created_at} />}
      <h1 className="mb-10 text-[clamp(2.6rem,6vw,5rem)]">Alerts</h1>
      {alerts.length === 0 && <p className="border-t-2 border-seam py-6 text-xl text-ash">Nothing yet. Messages, new proposals and decisions show up here.</p>}
      <ul className="max-w-4xl">
        {alerts.map((a) => {
          const [text, href] = describe(a);
          return (
            <li key={a.id} className="border-t-2 border-seam">
              <Link href={href} className="group block py-5">
                <p className={`break-words text-xl leading-snug group-hover:text-ember ${a.read_at ? "text-ash" : ""}`}>{text}</p>
                <p className="mt-1 text-ash">{!a.read_at && <span className="mr-2 bg-red px-2 text-bone">New</span>}<When at={a.created_at} /></p>
              </Link>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
