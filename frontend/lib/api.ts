// Talks to the backend through this app's /api proxy.
//
// Sign-in here is the development stand-in: the chosen seeded user is kept in the
// browser and sent as a header. It is replaced by real sign-in before deployment.

export type Role = "HOSPITAL_DESK" | "MEDICAL_OFFICER" | "SUPERVISOR" | "ADMIN";
export type Lane = "GREEN" | "AMBER" | "RED";
export type Stage = "PRE_AUTH" | "DISCHARGE";
export type SubmissionStatus =
  | "RECEIVED"
  | "PROCESSING"
  | "READY_FOR_REVIEW"
  | "QUERY_RAISED"
  | "APPROVED"
  | "REFERRED"
  | "FAILED";
export type Box = [number, number, number, number];

export interface User {
  id: string;
  email: string;
  name: string;
  role: Role;
}

export interface DemoSession {
  token: string;
  expires_at: string;
  user: User;
}

export interface Field {
  id: string;
  name: string;
  value: string | null;
  page: number | null;
  bbox: Box | null;
  confidence: number | null;
  status: "AUTO" | "NEEDS_REVIEW" | "UNREADABLE";
  corrected_value: string | null;
}

export interface Doc {
  id: string;
  filename: string;
  content_type: string;
  doc_type: string | null;
  page_count: number | null;
  fields: Field[];
}

export interface BillLine {
  id: string;
  document_id: string;
  page: number | null;
  line_ref: string;
  service_date: string | null;
  category: string | null;
  particulars: string;
  quantity: number | null;
  rate_inr: string | null;
  amount_inr: string;
  bbox: Box | null;
}

export interface EvidenceLine {
  ref: string;
  document_id: string;
  page: number | null;
  bbox: Box | null;
  particulars: string;
  amount_inr?: string;
}

export interface Check {
  id: string;
  gate: number;
  code: string;
  status: "PASS" | "FLAG";
  detail: string | null;
  policy_clause: string | null;
  evidence: { lines?: EvidenceLine[] } | null;
}

export interface Deduction {
  id: string;
  code: string;
  amount_inr: string;
  bill_line_refs: string[] | null;
  policy_clause: string | null;
  calculation: string | null;
  evidence: { lines?: EvidenceLine[] } | null;
}

export interface Decision {
  id: string;
  action: "APPROVE" | "QUERY" | "REFER_TO_CLAIMS_REVIEW";
  approved_amount_inr: string | null;
  note: string | null;
  decided_by: string;
  created_at: string;
}

export interface ChecksSummary {
  pricing_status: string;
  lane: Lane;
  routing_reasons: string[];
  unconfirmed_facts: string[];
  payable_amount_inr: string | null;
  eligibility?: string;
}

export interface PageProgress {
  document_id: string;
  filename: string;
  page: number;
  doc_type: string | null;
  issues: string[];
  fields: number;
  confirmed_fields: number;
  grounded_bill_rows: number;
  proposed_bill_rows: number;
  model: string | null; // "ok", "saved_answer", or why the model could not answer
  seconds: number;
}

export interface Progress {
  pages_total: number;
  pages: PageProgress[];
  reading: { filename: string; page: number } | null;
}

export interface Submission {
  id: string;
  case_id: string;
  stage: Stage;
  status: SubmissionStatus;
  received_at: string;
  deadline_at: string;
  lane: Lane | null;
  recommended_amount_inr: string | null;
  processed_at: string | null;
  summary: {
    pages?: number;
    checks?: ChecksSummary;
    draft_reply?: string;
    reading?: { page_results: { document_id: string; page: number; issues: string[] }[] };
    progress?: Progress;
  } | null;
  documents: Doc[];
  bill_lines: BillLine[];
  checks: Check[];
  deductions: Deduction[];
  decisions: Decision[];
}

export interface CaseDetail {
  id: string;
  ref: string;
  policy_id: string | null;
  policy_number: string | null;
  member_id: string | null;
  patient_name: string | null;
  hospital_id: string | null;
  closed_at: string | null;
  submissions: Submission[];
}

export interface InboxItem {
  id: string;
  case_id: string;
  case_ref: string;
  case_closed_at: string | null;
  stage: Stage;
  status: SubmissionStatus;
  received_at: string;
  deadline_at: string;
  lane: Lane | null;
  recommended_amount_inr: string | null;
  patient_name: string | null;
  hospital_id: string | null;
  policy_id: string | null;
  document_count: number;
  reasons: string[];
  unconfirmed_facts: string[];
}

export interface AuditEvent {
  id: number;
  at: string;
  actor_id: string | null;
  action: string;
}

export interface Policy {
  id: string;
  insurer: string;
  product: string;
  rules_verified_at: string | null;
  // The structured terms; shown as read from the rules file.
  rules?: Record<string, unknown>;
}

export interface Metrics {
  open: number;
  open_by_lane: Record<string, number>;
  open_past_deadline: number;
  decided: number;
  decided_within_deadline: number;
  approvals: number;
  approvals_at_recommended_amount: number;
  median_minutes_to_recommendation: number | null;
  median_minutes_to_decision: number | null;
  values_read: number;
  values_confirmed_by_both_readers: number;
  values_corrected_by_reviewer: number;
}

const USER_KEY = "preauth.devUser";

// Who is signed in, kept in the browser. On a deployment it carries a signed token that
// expires; in local development it is just the chosen seeded user.
interface Session extends User {
  token?: string;
  expires_at?: string;
}

function savedSession(): Session | null {
  if (typeof window === "undefined") return null;
  try {
    const session: Session | null = JSON.parse(window.localStorage.getItem(USER_KEY) ?? "null");
    if (session?.expires_at && new Date(session.expires_at).getTime() <= Date.now()) {
      window.localStorage.removeItem(USER_KEY); // the sign-in has run out
      return null;
    }
    return session;
  } catch {
    return null;
  }
}

export function savedUser(): User | null {
  return savedSession();
}

export function saveUser(user: User | null, token?: string, expiresAt?: string) {
  if (user) {
    const session: Session = { ...user, token, expires_at: expiresAt };
    window.localStorage.setItem(USER_KEY, JSON.stringify(session));
  } else window.localStorage.removeItem(USER_KEY);
  window.dispatchEvent(new Event("storage")); // same-tab listeners
}

function headers(): Record<string, string> {
  const session = savedSession();
  if (!session) return {};
  return session.token ? { Authorization: `Bearer ${session.token}` } : { "X-Dev-User": session.email };
}

async function fail(response: Response): Promise<never> {
  let message = `${response.status} ${response.statusText}`;
  try {
    const body = await response.json();
    if (typeof body.detail === "string") message = body.detail;
    else if (Array.isArray(body.detail)) {
      message = body.detail.map((d: { msg: string }) => d.msg).join("; ");
    }
  } catch {
    // keep the status text
  }
  // The server no longer accepts this sign-in (expired, or the app was redeployed).
  // Signing out here makes the app shell send the person back to the sign-in page.
  if (response.status === 401 && savedSession()) saveUser(null);
  throw new Error(message);
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const json = init.body && !(init.body instanceof FormData);
  const response = await fetch(`/api${path}`, {
    ...init,
    headers: {
      ...headers(),
      ...(json ? { "Content-Type": "application/json" } : {}),
      ...init.headers,
    },
    cache: "no-store",
  });
  if (!response.ok) await fail(response);
  if (response.status === 204) return undefined as T;
  return response.json();
}

export async function apiBlob(path: string): Promise<Blob> {
  const response = await fetch(`/api${path}`, { headers: headers() });
  if (!response.ok) await fail(response);
  return response.blob();
}

export const REVIEWERS: Role[] = ["MEDICAL_OFFICER", "SUPERVISOR"];
export const STAFF: Role[] = ["MEDICAL_OFFICER", "SUPERVISOR", "ADMIN"];
export const FINAL: SubmissionStatus[] = ["APPROVED", "REFERRED"];
