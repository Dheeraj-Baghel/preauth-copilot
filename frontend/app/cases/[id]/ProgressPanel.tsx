"use client";

import { useState } from "react";
import type { PageProgress, Submission } from "@/lib/api";
import { rupees } from "@/lib/format";
import { Card } from "@/components/bits";

const DOC: Record<string, string> = {
  pre_auth_form: "Request form",
  admission_note: "Admission note",
  investigation: "Investigation report",
  id_card: "ID card",
  discharge_summary: "Discharge summary",
  final_bill: "Final bill",
};
const ISSUE: Record<string, string> = {
  bill_rows_need_review: "some bill rows could not be matched to a printed line",
  duplicate_proposed_field: "a value was proposed twice",
  unexpected_bill_rows: "bill rows on a page that is not a bill",
  no_saved_answer: "no saved answer for this page",
  daily_model_limit: "today's limit for live reading is used up, so this page was not sent to Gemini",
  missing_gemini_key: "no model key is set",
};

function model(outcome: string | null): string {
  if (outcome === "ok") return "read by Gemini";
  if (outcome === "saved_answer") return "Gemini's saved answer reused";
  if (outcome === null) return "not sent to Gemini";
  return "Gemini could not read it";
}

function Spinner() {
  return (
    <span className="inline-block h-3.5 w-3.5 animate-spin rounded-full border-2 border-sky-600 border-t-transparent align-[-2px]" />
  );
}

function PageRow({ page }: { page: PageProgress }) {
  const problems = page.issues.map((i) => ISSUE[i] ?? i.replace(/_/g, " "));
  const clean = problems.length === 0 && page.confirmed_fields === page.fields;
  return (
    <li className="flex gap-2 py-1">
      <span className={clean ? "text-emerald-600" : "font-bold text-amber-600"}>{clean ? "✓" : "!"}</span>
      <span className="min-w-0 flex-1">
        <span className="text-slate-900">
          {DOC[page.doc_type ?? ""] ?? page.filename}
          <span className="text-slate-400"> · page {page.page}</span>
        </span>
        <span className="block text-xs text-slate-500">
          Read by Tesseract; {model(page.model)}.{" "}
          {page.fields > 0 && `${page.confirmed_fields} of ${page.fields} values agreed. `}
          {page.proposed_bill_rows > 0 && `${page.grounded_bill_rows} of ${page.proposed_bill_rows} rows matched. `}
          {problems.length > 0 && <span className="text-amber-700">Note: {problems.join("; ")}.</span>}
        </span>
      </span>
      <span className="shrink-0 font-mono text-xs tabular-nums text-slate-400">{page.seconds.toFixed(1)} s</span>
    </li>
  );
}

// Follows a request while it is read and checked, then stays as a record of how.
export function ProgressPanel({ submission }: { submission: Submission }) {
  const [open, setOpen] = useState<boolean | null>(null);
  const progress = submission.summary?.progress;
  const checks = submission.summary?.checks;
  const queued = submission.status === "RECEIVED";
  const working = queued || submission.status === "PROCESSING";
  if (!working && !progress?.pages.length) return null;

  const pages = progress?.pages ?? [];
  const total = progress?.pages_total ?? 0;
  const seconds = pages.reduce((sum, p) => sum + p.seconds, 0);
  const expanded = open ?? working;
  const flagged = submission.checks.filter((c) => c.status === "FLAG").length;

  return (
    <Card
      title={working ? "Reading the documents" : "How this was read"}
      aside={
        !working && (
          <button onClick={() => setOpen(!expanded)} className="text-xs text-sky-700 hover:underline">
            {expanded ? "Hide steps" : "Show steps"}
          </button>
        )
      }
    >
      {working && (
        <>
          <div className="flex items-center gap-2 text-sky-800">
            <Spinner />
            {queued || !progress
              ? "Waiting for the reader to pick this up…"
              : progress.reading
                ? `Reading page ${pages.length + 1} of ${total}: ${progress.reading.filename}`
                : "Running the checks…"}
          </div>
          <div className="mt-2 h-1.5 overflow-hidden rounded bg-slate-200">
            <div
              className="h-full rounded bg-sky-600 transition-[width] duration-500"
              style={{ width: `${total ? (pages.length / total) * 100 : 0}%` }}
            />
          </div>
        </>
      )}
      {!working && (
        <div className="text-slate-700">
          {pages.length} page{pages.length === 1 ? "" : "s"} read in {seconds.toFixed(1)} s by two readers.
          {checks &&
            (checks.pricing_status === "NOT_RUN"
              ? " The checks are waiting for a value to be confirmed."
              : ` Four checks run: ${flagged === 0 ? "nothing flagged" : `${flagged} flagged`}${
                  checks.pricing_status === "PROVISIONAL" ? `, ${rupees(checks.payable_amount_inr)} proposed` : ""
                }.`)}
        </div>
      )}
      {expanded && pages.length > 0 && (
        <ul className="mt-2 divide-y divide-slate-100 border-t border-slate-100">
          {pages.map((p) => (
            <PageRow key={`${p.document_id}/${p.page}`} page={p} />
          ))}
        </ul>
      )}
    </Card>
  );
}
