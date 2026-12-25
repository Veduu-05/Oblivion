"use client";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { markRead } from "@/components/Bell";
import { ReportButton } from "@/components/ReportButton";
import { When } from "@/components/When";
import { ApiError, send, type Message } from "@/lib/api";
import { useAction } from "@/lib/useAction";

const PAGE = 50; // the API's default page size
const EVERY = 5000;

const merge = (a: Message[], b: Message[]) => {
  const known = new Set(a.map((m) => m.id));
  return [...a, ...b.filter((m) => !known.has(m.id))];
};

export function Messages({ id, path, first, open }: { id: string; path: string; first: Message[]; open: boolean }) {
  const router = useRouter();
  const { busy, error, run } = useAction();
  const [list, setList] = useState(first);
  const [more, setMore] = useState(first.length === PAGE);
  const [text, setText] = useState("");
  const [notice, setNotice] = useState("");
  const box = useRef<HTMLDivElement>(null);
  const last = useRef(first.at(-1)?.id);
  const gone = useRef(false);
  const keepPlace = useRef<number | null>(null);

  // shortcut: asks every 5 seconds, move to WebSockets when many people keep workspaces open.
  const fetchNew = useCallback(async () => {
    if (gone.current) return;
    try {
      const fresh = await send<Message[]>("GET", `${path}/messages${last.current ? `?after=${last.current}` : ""}`);
      setNotice("");
      if (!fresh.length) return;
      last.current = fresh.at(-1)!.id;
      setList((l) => merge(l, fresh));
      if (fresh.some((m) => !m.mine)) void markRead({ project_id: id });
    } catch (e) {
      gone.current = e instanceof ApiError && (e.status === 401 || e.status === 404);
      setNotice(gone.current ? "You no longer have access here. Sign in again, or ask the company." : "Can’t check for new messages. Trying again.");
    }
  }, [id, path]);

  useEffect(() => { void markRead({ project_id: id }); }, [id]);

  useEffect(() => {
    const timer = setInterval(() => { if (!document.hidden) void fetchNew(); }, EVERY);
    // Coming back to the tab also brings in milestones that others changed.
    const back = () => { if (!document.hidden) { void fetchNew(); router.refresh(); } };
    document.addEventListener("visibilitychange", back);
    return () => { clearInterval(timer); document.removeEventListener("visibilitychange", back); };
  }, [fetchNew, router]);

  // Stay at the newest message, unless earlier ones were just added above or the reader has scrolled up.
  const atEnd = useRef(true);
  useLayoutEffect(() => {
    const el = box.current!;
    if (keepPlace.current !== null) el.scrollTop = el.scrollHeight - keepPlace.current;
    else if (atEnd.current) el.scrollTop = el.scrollHeight;
    keepPlace.current = null;
  }, [list]);

  const earlier = () => run(async () => {
    const older = await send<Message[]>("GET", `${path}/messages?before=${list[0].id}`);
    keepPlace.current = box.current!.scrollHeight - box.current!.scrollTop;
    setMore(older.length === PAGE);
    setList((l) => merge(older, l));
  });

  const submit = async () => {
    const body = text.trim();
    if (!body || busy) return;
    if (!(await run(() => send("POST", `${path}/messages`, { body })))) return;
    setText("");
    atEnd.current = true;
    await fetchNew(); // brings back this message together with any that arrived before it
  };

  return (
    <section aria-labelledby="messages" className="min-w-0">
      <h2 id="messages" className="mb-6 text-3xl md:text-4xl">Messages</h2>
      <div ref={box} tabIndex={0} role="log" aria-labelledby="messages" onScroll={(e) => { const el = e.currentTarget; atEnd.current = el.scrollHeight - el.scrollTop - el.clientHeight < 60; }}
        className="max-h-[32rem] space-y-5 overflow-y-auto border-y-2 border-seam py-5 pr-2">
        {more && <button type="button" className="min-h-11 text-ash underline underline-offset-4 hover:text-bone" disabled={busy} onClick={earlier}>Show earlier messages</button>}
        {list.length === 0 && <p className="text-xl text-ash">No messages yet. {open && "Say hello and agree on the first step."}</p>}
        {list.map((m) => (
          <article key={m.id} className={`w-fit max-w-[min(38rem,90%)] px-4 py-3 ${m.mine ? "ml-auto bg-red" : "bg-coal"}`}>
            <p className={m.mine ? "text-bone" : "text-ash"}>{m.mine ? "You" : m.sender}, <When at={m.created_at} /></p>
            <p className="mt-1 whitespace-pre-line break-words text-lg leading-snug">{m.body}</p>
            {!m.mine && <ReportButton type="message" id={m.id} what={`this message from ${m.sender}`} />}
          </article>
        ))}
      </div>
      {notice && <p role="status" className="mt-4 text-ember">{notice}</p>}
      {open && (
        <form className="mt-5 space-y-3" onSubmit={(e) => { e.preventDefault(); void submit(); }}>
          <label className="block">Your message
            <textarea className="field mt-1" rows={3} required maxLength={4000} value={text} onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); void submit(); } }} />
          </label>
          <button className="btn" disabled={busy}>Send message</button>
        </form>
      )}
      {error && <p role="alert" className="mt-3 text-ember">{error}</p>}
    </section>
  );
}
