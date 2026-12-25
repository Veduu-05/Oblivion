import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ActionButton } from "@/components/ActionButton";
import type { Message, SharedFile, Workspace } from "@/lib/api";
import { load } from "@/lib/server";
import { Files } from "./Files";
import { Messages } from "./Messages";
import { Milestones } from "./Milestones";

export const metadata: Metadata = { title: "Workspace" };

export default async function WorkspacePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[0-9a-f-]{36}$/.test(id)) notFound();
  const path = `/projects/${id}`;
  const [workspace, messages, files] = await Promise.all([
    load<Workspace>(path), load<Message[]>(`${path}/messages`), load<SharedFile[]>(`${path}/files`),
  ]);
  const open = workspace.status === "active";
  const people = [workspace.organization.name, ...workspace.contributors.map((c) => c.full_name)];
  return (
    <div className="shell pt-8 md:pt-12">
      <Link href="/dashboard" className="inline-flex min-h-11 items-center text-ash hover:text-bone">Back to your account</Link>
      <h1 className="mb-4 mt-2 max-w-[22ch] break-words text-[clamp(2.2rem,5vw,4rem)]">{workspace.challenge.title}</h1>
      <p className="max-w-[62ch] break-words text-xl text-ash">Shared by {new Intl.ListFormat("en-GB").format(people)}. Only they can open this page.</p>
      <div className="mt-6 flex flex-wrap items-start gap-3">
        <Link href={`/challenges/${workspace.challenge.slug}`} className="btn btn-line">Read the brief</Link>
        {workspace.is_company && <ActionButton method="PATCH" path={`${path}/status`} body={{ status: open ? "completed" : "active" }} className="btn btn-line">{open ? "Finish the project" : "Reopen the project"}</ActionButton>}
      </div>
      {!open && <p className="mt-8 bg-red p-5 text-xl leading-tight">This project is finished. You can still read everything here.{!workspace.is_company && ` Only ${workspace.organization.name} can reopen it.`}</p>}
      <div className="mt-10 grid gap-14 lg:grid-cols-[1fr_24rem]">
        <Messages id={id} path={path} first={messages} open={open} />
        <div className="min-w-0 space-y-14">
          <Files id={id} path={path} first={files} open={open} />
          <Milestones path={path} list={workspace.milestones} open={open} />
        </div>
      </div>
    </div>
  );
}
