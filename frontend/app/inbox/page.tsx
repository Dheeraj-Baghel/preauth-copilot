"use client";

import Link from "next/link";
import { useState } from "react";
import { FINAL, type InboxItem } from "@/lib/api";
import { rupees, words } from "@/lib/format";
import { useApi, useNow } from "@/lib/useApi";
import { Countdown, ErrorNote, LaneChip, StatusText } from "@/components/bits";
import { Shell } from "@/components/Shell";

const VIEWS = ["Open", "Decided", "Closed", "All"] as const;

function why(item: InboxItem): string {
  if (item.unconfirmed_facts.includes("wrong_stage_documents")) {
    return "Documents uploaded to the wrong stage";
  }
  if (item.unconfirmed_facts.length) {
    return "Confirm: " + item.unconfirmed_facts.map((f) => f.replace(/_/g, " ")).join(", ");
  }
  const reasons = item.reasons.map(words);
  return reasons.length > 2 ? `${reasons.slice(0, 2).join("; ")} +${reasons.length - 2} more` : reasons.join("; ");
}

function Inbox() {
  const [view, setView] = useState<(typeof VIEWS)[number]>("Open");
  const { data, error } = useApi<{ total: number; items: InboxItem[] }>("/submissions?limit=200", 5000);
  const now = useNow();
  const all = data?.items ?? [];
  const open = all.filter((i) => !i.case_closed_at && !FINAL.includes(i.status));
  const items = view === "Open" ? open
    : view === "Decided" ? all.filter((i) => !i.case_closed_at && FINAL.includes(i.status))
    : view === "Closed" ? all.filter((i) => i.case_closed_at) : all;
  const late = open.filter((i) => new Date(i.deadline_at).getTime() < now).length;

  return (
    <div className="mx-auto max-w-7xl p-5">
      <div className="mb-3 flex items-end gap-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Inbox</h1>
          <p className="text-slate-500">
            {open.length} open{late ? `, ${late} past the deadline` : ""}. Most urgent first.
          </p>
        </div>
        <div className="ml-auto flex rounded border border-slate-300 bg-white">
          {VIEWS.map((v) => (
            <button
              key={v}
              onClick={() => setView(v)}
              className={`px-3 py-1.5 ${view === v ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`}
            >
              {v}
            </button>
          ))}
        </div>
      </div>
      <ErrorNote message={error} />
      <div className="overflow-hidden rounded-lg border border-slate-200 bg-white">
        <table className="w-full text-left">
          <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-3 py-2">Time left</th>
              <th className="px-3 py-2">Lane</th>
              <th className="px-3 py-2">Case</th>
              <th className="px-3 py-2">Patient</th>
              <th className="px-3 py-2">Stage</th>
              <th className="px-3 py-2 text-right">Proposed</th>
              <th className="px-3 py-2">Why</th>
              <th className="px-3 py-2">Status</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.id} className="border-b border-slate-100 last:border-0 hover:bg-slate-50">
                <td className="px-3 py-2">
                  <Countdown deadline={item.deadline_at} now={now} stopped={!!item.case_closed_at || FINAL.includes(item.status)} />
                </td>
                <td className="px-3 py-2">
                  <LaneChip lane={item.lane} />
                </td>
                <td className="px-3 py-2">
                  <Link
                    href={`/cases/${item.case_id}?submission=${item.id}`}
                    className="font-mono font-medium text-sky-700 hover:underline"
                  >
                    {item.case_ref}
                  </Link>
                </td>
                <td className="px-3 py-2">
                  <div className="text-slate-900">{item.patient_name ?? "Not identified"}</div>
                  <div className="text-xs text-slate-500">
                    {[item.hospital_id, item.policy_id].filter(Boolean).join(" · ")}
                  </div>
                </td>
                <td className="px-3 py-2">{words(item.stage)}</td>
                <td className="px-3 py-2 text-right font-mono tabular-nums">{rupees(item.recommended_amount_inr)}</td>
                <td className="max-w-xs px-3 py-2 text-slate-600">{why(item)}</td>
                <td className="px-3 py-2">
                  {item.case_closed_at ? "Case closed" : <StatusText status={item.status} />}
                </td>
              </tr>
            ))}
            {data && items.length === 0 && (
              <tr>
                <td colSpan={8} className="px-3 py-10 text-center text-slate-400">
                  Nothing here.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function InboxPage() {
  return (
    <Shell>
      <Inbox />
    </Shell>
  );
}
