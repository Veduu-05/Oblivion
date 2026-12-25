"use client";
import { useRouter } from "next/navigation";
import { send } from "@/lib/api";
import { useAction } from "@/lib/useAction";

type Props = { method?: string; path: string; body?: unknown; children: React.ReactNode; className?: string; disabled?: boolean; goTo?: string };

/** A button that makes one API call, then refreshes the page's data. */
export function ActionButton({ method = "POST", path, body, children, className = "btn", disabled, goTo }: Props) {
  const router = useRouter();
  const { busy, error, run } = useAction();
  return (
    <span className="inline-flex flex-col gap-1">
      <button type="button" className={className} disabled={disabled || busy} onClick={async () => {
        if (!(await run(() => send(method, path, body)))) return;
        if (goTo) router.push(goTo);
        router.refresh();
      }}>{children}</button>
      {error && <span role="alert" className="max-w-60 text-ember">{error}</span>}
    </span>
  );
}
