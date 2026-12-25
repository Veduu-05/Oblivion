import type { Challenge } from "./challenges.ts";

export type Organization = { id: string; name: string; industry: string; website: string; verification_status: "pending" | "verified" | "rejected" };
export type User = { id: string; email: string; full_name: string; skills: string[]; role: "contributor" | "admin"; email_verified: boolean; organization: Organization | null; unread: number };
export type Page = { items: Challenge[]; total: number };
export type Proposal = {
  id: string; challenge: { slug: string; title: string }; contributor: { full_name: string };
  title: string; approach: string; skills: string[]; estimated_timeline: string; assumptions: string;
  status: "submitted" | "under_review" | "needs_changes" | "accepted" | "rejected" | "withdrawn"; organization_feedback: string;
};

export type Workspace = {
  id: string; status: "active" | "completed"; challenge: { slug: string; title: string }; organization: { name: string };
  contributors: { full_name: string }[]; milestones: Milestone[]; is_company: boolean;
};
export type WorkspaceSummary = Pick<Workspace, "id" | "status" | "challenge" | "organization"> & { last_message_at: string | null };
export type Milestone = { id: string; title: string; due_date: string | null; status: "planned" | "in_progress" | "done" };
export type Message = { id: string; sender: string; mine: boolean; body: string; created_at: string };

export type SharedFile = { id: string; name: string; size_bytes: number; sender: string; mine: boolean; can_delete: boolean; created_at: string };

export const REASONS = { spam: "Spam or advertising", abusive: "Abusive or hateful", misleading: "Fraud or misleading", confidential: "Shares confidential information", other: "Something else" };
export type Account = { id: string; full_name: string; email: string; status: "active" | "suspended"; suspension_reason: string | null };
export type Report = {
  id: string; target_type: "challenge" | "proposal" | "message" | "file"; challenge: { slug: string; title: string };
  content: string; reason: keyof typeof REASONS; details: string; reporter: { full_name: string }; author: Account; created_at: string;
};

export type Alert = {
  id: string; target_id: string; payload: { title?: string; name?: string; count?: number }; read_at: string | null; created_at: string;
  type: "message" | "file" | "proposal_received" | "proposal_needs_changes" | "proposal_resubmitted" | "proposal_accepted" | "proposal_rejected" | "proposal_under_review" | "company_verified" | "company_rejected" | "challenge_taken_down" | "report_received" | "report_reviewed";
};

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

/** Call the API from the browser. The session cookie travels on its own. A File is sent as it is, with its name in a header. */
export async function send<T = void>(method: string, path: string, body?: unknown): Promise<T> {
  const request: RequestInit = body instanceof File
    ? { headers: { "Content-Type": "application/octet-stream", "X-File-Name": encodeURIComponent(body.name) }, body }
    : body === undefined ? {} : { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const response = await fetch(`/api/v1${path}`, { method, ...request })
    .catch(() => { throw new ApiError(0, "Can’t reach the server. Check your connection and try again."); });
  const text = await response.text();
  if (response.ok) return (text ? JSON.parse(text) : undefined) as T;
  let message = "Something went wrong. Try again in a moment.";
  try { message = JSON.parse(text).error.message; } catch { /* not from our API, keep the general message */ }
  throw new ApiError(response.status, message);
}

/** Same-site pages only, so a crafted link cannot send people elsewhere after signing in. */
export const safeNext = (next: string | null) => (next && /^\/(post|dashboard|challenges(\/[a-z0-9-]+)?)$/.test(next) ? next : "/dashboard");
