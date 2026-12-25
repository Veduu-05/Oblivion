"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { markRead } from "@/components/Bell";
import { ReportButton } from "@/components/ReportButton";
import { When } from "@/components/When";
import { send, type SharedFile } from "@/lib/api";
import { useAction } from "@/lib/useAction";

const MAX = 10 * 1024 * 1024; // the API's limit
const TYPES = ".pdf,.png,.jpg,.jpeg,.webp,.docx,.xlsx,.pptx,.csv,.txt";
const EVERY = 15_000;

const size = (bytes: number) => (bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`);

export function Files({ id, path, first, open }: { id: string; path: string; first: SharedFile[]; open: boolean }) {
  const { busy, error, run } = useAction();
  const [list, setList] = useState(first);
  const newest = useRef(first[0]?.id);

  const refresh = useCallback(async () => {
    // Messages on the same page already says when the connection or the access is gone.
    const files = await send<SharedFile[]>("GET", `${path}/files`).catch(() => null);
    if (!files) return;
    setList(files);
    if (files[0] && files[0].id !== newest.current && !files[0].mine) void markRead({ project_id: id });
    newest.current = files[0]?.id;
  }, [id, path]);

  useEffect(() => {
    const check = () => { if (!document.hidden) void refresh(); };
    const timer = setInterval(check, EVERY);
    document.addEventListener("visibilitychange", check);
    return () => { clearInterval(timer); document.removeEventListener("visibilitychange", check); };
  }, [refresh]);

  return (
    <section aria-labelledby="files" className="min-w-0">
      <h2 id="files" className="mb-6 text-3xl md:text-4xl">Files</h2>
      {list.length === 0 && <p className="border-t-2 border-seam py-4 text-ash">No files yet.</p>}
      <ul>{list.map((f) => <Row key={f.id} file={f} path={`${path}/files/${f.id}`} open={open} onDeleted={refresh} />)}</ul>
      {open && (
        <form className="space-y-4 border-t-2 border-seam pt-6" onSubmit={async (e) => {
          e.preventDefault();
          const form = e.currentTarget;
          const file = new FormData(form).get("file") as File;
          const sent = await run(async () => {
            if (file.size > MAX) throw new Error("This file is larger than 10 MB.");
            await send("POST", `${path}/files`, file);
          });
          if (sent) { form.reset(); await refresh(); }
        }}>
          <label className="block">Share a file
            <input type="file" name="file" required accept={TYPES} aria-describedby="file-hint"
              className="field mt-1 file:mr-3 file:border-0 file:bg-seam file:px-3 file:py-1 file:text-bone" />
          </label>
          <p id="file-hint" className="text-ash">Everyone in this workspace can download it. PDF, images, Word, Excel, PowerPoint, CSV or text, up to 10 MB.</p>
          {error && <p role="alert" className="text-ember">{error}</p>}
          <button className="btn btn-line" disabled={busy}>{busy ? "Sharing…" : "Share file"}</button>
        </form>
      )}
    </section>
  );
}

function Row({ file: f, path, open, onDeleted }: { file: SharedFile; path: string; open: boolean; onDeleted: () => Promise<void> }) {
  const { busy, error, run } = useAction();
  const [asking, setAsking] = useState(false);
  const quiet = "min-h-11 text-ash underline underline-offset-4 hover:text-bone";
  return (
    <li className="border-t-2 border-seam py-4">
      <a href={`/api/v1${path}`} download={f.name} className="break-words text-xl underline decoration-red decoration-2 underline-offset-4 hover:text-ember">{f.name}</a>
      <p className="mt-1 text-ash">{size(f.size_bytes)}, {f.mine ? "you" : f.sender}, <When at={f.created_at} /></p>
      {open && f.can_delete && (
        <div className="flex flex-wrap gap-x-5">
          {asking ? (
            <>
              <button type="button" className={quiet} disabled={busy} onClick={async () => { if (await run(() => send("DELETE", path))) await onDeleted(); }}>Delete for good</button>
              <button type="button" className={quiet} onClick={() => setAsking(false)}>Keep it</button>
            </>
          ) : <button type="button" className={quiet} aria-label={`Delete ${f.name}`} onClick={() => setAsking(true)}>Delete</button>}
        </div>
      )}
      {!f.mine && <ReportButton type="file" id={f.id} what={f.name} />}
      {error && <p role="alert" className="mt-2 text-ember">{error}</p>}
    </li>
  );
}
