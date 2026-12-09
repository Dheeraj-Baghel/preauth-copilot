"use client";

import { useState } from "react";
import { api, FINAL, type Submission } from "@/lib/api";
import { dateTime, rupees, words } from "@/lib/format";
import { Card, ErrorNote } from "@/components/bits";

const ACTIONS = [
  ["APPROVE", "Approve an amount"],
  ["QUERY", "Ask the hospital"],
  ["REFER_TO_CLAIMS_REVIEW", "Refer to claims review"],
] as const;

export function DecisionPanel({ submission, canReview, onDone }: { submission: Submission; canReview: boolean; onDone: () => void }) {
  const proposed = submission.recommended_amount_inr;
  const [action, setAction] = useState<(typeof ACTIONS)[number][0]>("APPROVE");
  // Follows the proposed amount (which can change when the checks re-run) until edited.
  const [typed, setAmount] = useState<string | null>(null);
  const amount = typed ?? proposed ?? "";
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const final = FINAL.includes(submission.status);

  async function decide() {
    setBusy(true);
    setError(null);
    try {
      await api(`/submissions/${submission.id}/decision`, {
        method: "POST",
        body: JSON.stringify(
          action === "APPROVE"
            ? { action, approved_amount_inr: amount, note: note || null }
            : { action, note },
        ),
      });
      setNote("");
      setAmount(null);
      onDone();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  const changed = action === "APPROVE" && proposed !== null && amount !== "" && Number(amount) !== Number(proposed);
  const ready = action === "APPROVE" ? amount !== "" && Number(amount) >= 0 : note.trim().length > 0;

  return (
    <Card title="Your decision">
      {submission.decisions.map((d) => (
        <div key={d.id} className="mb-2 rounded bg-slate-50 px-3 py-2">
          <div className="font-medium text-slate-900">
            {d.action === "APPROVE" ? `Approved ${rupees(d.approved_amount_inr)}` : words(d.action === "QUERY" ? "QUERY_RAISED" : "REFERRED")}
          </div>
          {d.note && <div className="text-slate-600">{d.note}</div>}
          <div className="text-xs text-slate-400">{dateTime(d.created_at)}</div>
        </div>
      ))}
      {final ? (
        <div className="text-slate-500">This request is decided.</div>
      ) : !canReview ? (
        <div className="text-slate-500">Only a medical officer or supervisor can decide.</div>
      ) : (
        <>
          <div className="flex rounded border border-slate-300">
            {ACTIONS.map(([value, text]) => (
              <button
                key={value}
                onClick={() => setAction(value)}
                className={`flex-1 px-2 py-1.5 ${action === value ? "bg-slate-900 text-white" : "hover:bg-slate-100"}`}
              >
                {text}
              </button>
            ))}
          </div>
          {action === "APPROVE" && (
            <label className="mt-3 block text-xs text-slate-600">
              Amount to authorise (₹)
              <input
                inputMode="decimal"
                value={amount}
                onChange={(e) => setAmount(e.target.value.replace(/[^0-9.]/g, ""))}
                placeholder={proposed === null ? "No amount was proposed" : undefined}
                className="mt-1 block w-full rounded border border-slate-400 px-2 py-1.5 font-mono text-base text-slate-900"
              />
              {changed && <span className="mt-1 block text-amber-700">Differs from the proposed {rupees(proposed)}. Say why in the note.</span>}
              {submission.lane === "RED" && (
                <span className="mt-1 block text-rose-700">This request is in the red lane. Check the flagged items before approving.</span>
              )}
            </label>
          )}
          <label className="mt-3 block text-xs text-slate-600">
            {action === "APPROVE" ? "Note (optional)" : action === "QUERY" ? "What do you need from the hospital?" : "Why is this referred?"}
            <textarea
              value={note}
              onChange={(e) => setNote(e.target.value)}
              rows={2}
              className="mt-1 block w-full rounded border border-slate-400 px-2 py-1.5 text-sm text-slate-900"
            />
          </label>
          {action === "REFER_TO_CLAIMS_REVIEW" && (
            <p className="mt-1 text-xs text-slate-500">A refusal is never made here. It goes to the Claims Review Committee.</p>
          )}
          {action === "QUERY" && <p className="mt-1 text-xs text-slate-500">A query does not pause the deadline.</p>}
          <div className="mt-3 flex items-center gap-3">
            <button onClick={() => void decide()} disabled={busy || !ready} className="rounded bg-emerald-700 px-4 py-2 font-medium text-white disabled:opacity-40">
              {action === "APPROVE" ? `Approve ${amount ? rupees(amount) : ""}` : action === "QUERY" ? "Record query" : "Refer"}
            </button>
            <ErrorNote message={error} />
          </div>
        </>
      )}
    </Card>
  );
}
