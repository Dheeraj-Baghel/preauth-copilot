"use client";

import { useState } from "react";
import { api, type Policy } from "@/lib/api";
import { dateTime, rupees } from "@/lib/format";
import { useApi } from "@/lib/useApi";
import { ErrorNote } from "@/components/bits";
import { Shell, useUser } from "@/components/Shell";

/* eslint-disable @typescript-eslint/no-explicit-any -- rules are free-form JSON from the policy file */
type Rules = any;

function cap(rule: Rules): string {
  if (rule.type === "none") return "No limit";
  if (rule.type === "percent_of_sum_insured") return `${rule.value}% of sum insured per day`;
  if (rule.type === "fixed_inr") return `${rupees(rule.value)} per day`;
  if (rule.type === "max_category") return `Up to a ${rule.value} room`;
  return JSON.stringify(rule);
}

function days(n: number): string {
  return n === 0 ? "None" : n % 365 === 0 ? `${n / 365} year${n === 365 ? "" : "s"}` : `${n} days`;
}

function terms(r: Rules): [string, string, string][] {
  const specific = Object.entries(r.waiting_periods.specific.days_by_icd10 as Record<string, number>);
  const sub = Object.entries(r.sub_limits.procedures as Record<string, Rules>);
  const pro = r.proportionate_deduction;
  return [
    ["Sum insured", rupees(r.coverage.sum_insured_inr), r.coverage.clause],
    ["Initial waiting period", `${days(r.waiting_periods.initial.days)}; accidents exempt`, r.waiting_periods.initial.clause],
    [
      "Specific-condition waiting period",
      specific.length ? `${days(Math.max(...specific.map(([, d]) => d)))} for ${specific.map(([c]) => c).join(", ")}` : "None",
      r.waiting_periods.specific.clause,
    ],
    ["Pre-existing disease waiting period", `${days(r.waiting_periods.ped.days)}; look-back ${r.waiting_periods.ped.lookback_months} months`, r.waiting_periods.ped.clause],
    ["Moratorium", `${r.moratorium.months} months`, r.moratorium.clause],
    ["Room rent limit", cap(r.room_rent_cap), r.room_rent_cap.clause],
    ["ICU limit", cap(r.icu_cap), r.icu_cap.clause],
    [
      "Proportionate deduction",
      pro.enabled
        ? `Applies to ${pro.associated_categories.join(", ")}${pro.requires_differential_billing ? " where priced by room" : ""}; never to ${pro.excluded_categories.join(", ")}`
        : "Not applied",
      pro.clause,
    ],
    ["Non-payable item lists", r.non_payables.lists.length ? `Lists ${r.non_payables.lists.join(", ")}` : "None adopted", r.non_payables.clause],
    ["Consumables rider", r.non_payables.consumables_rider.included ? "Included" : "Not included", r.non_payables.consumables_rider.clause],
    ["Co-payment", `${r.co_pay.percent}%`, r.co_pay.clause],
    [
      "Procedure sub-limits",
      sub.length ? sub.map(([code, s]) => `${code}: ${rupees(s.amount_inr)} ${String(s.basis).replace("_", " ")}`).join("; ") : "None",
      r.sub_limits.clause,
    ],
    ["Package tariff tolerance", `${r.tariff.tolerance_percent}% above the agreed package`, r.tariff.clause],
    ["Exclusions", r.exclusions.codes.join(", ").replace(/_/g, " ").toLowerCase(), r.exclusions.clause],
    ["Network hospitals", r.network.hospital_ids.join(", "), r.network.clause],
    [
      "Required documents",
      `Pre-authorisation: ${r.required_documents.PRE_AUTH.join(", ")}. Discharge: ${r.required_documents.DISCHARGE.join(", ")}`.replace(/_/g, " "),
      r.required_documents.clause,
    ],
  ];
}

function PolicyCard({ policy, canConfirm, onChanged }: { policy: Policy; canConfirm: boolean; onChanged: () => void }) {
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { data: detail } = useApi<Policy>(open ? `/policies/${policy.id}` : null);

  async function confirm() {
    try {
      await api(`/policies/${policy.id}/verify`, { method: "POST" });
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  return (
    <div className="rounded-lg border border-slate-200 bg-white">
      <div className="flex items-center gap-4 px-4 py-3">
        <div>
          <div className="font-medium text-slate-900">{policy.product}</div>
          <div className="text-xs text-slate-500">
            <span className="font-mono">{policy.id}</span> · {policy.insurer}
          </div>
        </div>
        <div className="ml-auto text-right">
          {policy.rules_verified_at ? (
            <span className="rounded bg-emerald-100 px-2 py-0.5 text-xs text-emerald-900">
              Rules confirmed {dateTime(policy.rules_verified_at)}
            </span>
          ) : (
            <span className="rounded bg-amber-200 px-2 py-0.5 text-xs text-amber-950">Rules not confirmed: not used for checks</span>
          )}
        </div>
        <button onClick={() => setOpen(!open)} className="rounded border border-slate-300 px-3 py-1.5 hover:bg-slate-50">
          {open ? "Hide terms" : "Show terms"}
        </button>
      </div>
      {open && (
        <div className="border-t border-slate-100 px-4 py-3">
          {!detail?.rules ? (
            <div className="text-slate-400">Loading…</div>
          ) : (
            <table className="w-full">
              <thead className="text-left text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="py-1 pr-4">Term</th>
                  <th className="py-1 pr-4">As structured for the checks</th>
                  <th className="py-1">Clause</th>
                </tr>
              </thead>
              <tbody>
                {terms(detail.rules).map(([name, value, clause]) => (
                  <tr key={name} className="border-t border-slate-100 align-top">
                    <td className="py-1.5 pr-4 text-slate-600">{name}</td>
                    <td className="py-1.5 pr-4 text-slate-900">{value}</td>
                    <td className="py-1.5 font-mono text-slate-500">{clause}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <div className="mt-3 flex items-center gap-3">
            {canConfirm ? (
              <button onClick={() => void confirm()} className="rounded bg-slate-900 px-3 py-1.5 text-white">
                {policy.rules_verified_at ? "Confirm again" : "I have checked these against the policy wording"}
              </button>
            ) : (
              <span className="text-xs text-slate-500">A supervisor or admin confirms policy rules.</span>
            )}
            <ErrorNote message={error} />
          </div>
        </div>
      )}
    </div>
  );
}

function Policies() {
  const user = useUser();
  const { data, error, reload } = useApi<Policy[]>("/policies");
  const canConfirm = user?.role === "ADMIN" || user?.role === "SUPERVISOR";
  return (
    <div className="mx-auto max-w-5xl p-5">
      <h1 className="text-xl font-semibold text-slate-900">Policies</h1>
      <p className="mb-3 text-slate-500">
        Each policy wording is held as structured terms with clause numbers. The checks use a policy only after a
        person has confirmed its terms against the wording.
      </p>
      <ErrorNote message={error} />
      <div className="flex flex-col gap-3">
        {data?.map((p) => <PolicyCard key={p.id} policy={p} canConfirm={canConfirm} onChanged={reload} />)}
      </div>
    </div>
  );
}

export default function PoliciesPage() {
  return (
    <Shell>
      <Policies />
    </Shell>
  );
}
