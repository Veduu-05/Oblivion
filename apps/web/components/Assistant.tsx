"use client";
import Link from "next/link";
import { useState } from "react";
import { ApiError, send } from "@/lib/api";
import { askBrief, type Answer, type Challenge } from "@/lib/challenges";

const STARTERS = ["What are the constraints?", "What context should I know?", "What outcome do you expect?"];
type Entry = { question: string; reply?: Answer; byKeyword?: boolean };

/** `written` is false for visitors and drafts: they get matching sentences, and nothing is sent to Google. */
export function Assistant({ challenge, written = false }: { challenge: Challenge; written?: boolean }) {
  const [question, setQuestion] = useState("");
  const [log, setLog] = useState<Entry[]>([]);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  const ask = async (text: string) => {
    const q = text.trim();
    if (q.length < 2 || busy) return;
    setNotice("");
    setQuestion("");
    if (!written) return setLog((l) => [...l, { question: q, reply: { answer: null, citations: askBrief(challenge, q) }, byKeyword: true }]);
    setBusy(true);
    setLog((l) => [...l, { question: q }]);
    let reply: Answer;
    let byKeyword = false;
    try {
      reply = await send<Answer>("POST", `/challenges/${challenge.id}/assistant/query`, { question: q });
    } catch (e) {
      reply = { answer: null, citations: askBrief(challenge, q) };
      byKeyword = true;
      setNotice(`${e instanceof ApiError ? e.message : "The assistant can’t answer right now."} You’re seeing a keyword search of the brief instead.`);
    }
    setLog((l) => [...l.slice(0, -1), { question: q, reply, byKeyword }]);
    setBusy(false);
  };

  return (
    <div className="bg-coal p-5 md:p-8">
      <div aria-live="polite" className="space-y-7">
        {log.map(({ question: q, reply, byKeyword }, i) => (
          <div key={i}>
            <p className="break-words text-ash">{q}</p>
            {!reply && <p className="mt-2 text-lg">Reading the brief</p>}
            {reply?.answer && <p className="mt-2 whitespace-pre-line text-xl leading-snug">{reply.answer}</p>}
            {reply && !reply.answer && reply.citations.length === 0 && <p className="mt-2 text-lg">{byKeyword ? "No sentence uses those words. Try others, or read the full brief." : `The brief doesn’t say. Ask ${challenge.organization.name} in your proposal.`}</p>}
            {reply?.citations.map((c, n) => (
              <blockquote key={n} className={`mt-3 leading-snug ${reply.answer ? "border-l-4 border-red pl-4 text-ash" : "text-lg"}`}>
                {reply.answer && `[${n + 1}] `}“{c.quote}” <cite className="whitespace-nowrap not-italic text-ember">{c.source}</cite>
              </blockquote>
            ))}
          </div>
        ))}
        {notice && <p className="text-ember">{notice}</p>}
        {log.length === 0 && (
          <div>
            <p className="mb-3 text-ash">
              {written ? "Google’s Gemini, an AI model, writes the answer from the brief and quotes its sources. It can be wrong, so check the quotes. Your question is sent to Google, so leave out anything personal or confidential."
                : <>You’ll see the matching sentences from the brief. <Link href="/sign-in" className="underline underline-offset-4">Sign in</Link> to get written answers.</>}
            </p>
            <div className="flex flex-col items-start">
              {STARTERS.map((s) => <button key={s} type="button" onClick={() => ask(s)} className="min-h-11 text-left text-xl underline decoration-red decoration-2 underline-offset-4 hover:decoration-bone">{s}</button>)}
            </div>
          </div>
        )}
      </div>
      <form className="mt-7 flex flex-col gap-3 sm:flex-row sm:items-end" onSubmit={(e) => { e.preventDefault(); void ask(question); }}>
        <label className="flex-1">Your question
          <input className="field mt-1" value={question} onChange={(e) => setQuestion(e.target.value)} minLength={2} maxLength={300} required />
        </label>
        <button className="btn" disabled={busy}>Ask</button>
      </form>
    </div>
  );
}
