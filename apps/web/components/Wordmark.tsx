import { WORDMARK } from "@/lib/wordmark";

export function Wordmark({ className, label = "OBLIVION" }: { className?: string; label?: string }) {
  return (
    <svg viewBox={`-2 -2 ${WORDMARK.width + 4} ${WORDMARK.height + 4}`} className={className} role="img" aria-label={label} fill="currentColor">
      <path d={WORDMARK.path} />
    </svg>
  );
}
