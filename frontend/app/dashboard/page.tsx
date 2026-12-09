"use client";

import type { Metrics } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { ErrorNote } from "@/components/bits";
import { Shell } from "@/components/Shell";

function share(part: number, whole: number): string {
  return whole ? `${Math.round((part / whole) * 100)}%` : "—";
}

function minutes(value: number | null): string {
  if (value === null) return "—";
  return value < 1 ? `${Math.round(value * 60)} s` : `${value.toFixed(1)} min`;
}

function Stat({ title, value, note }: { title: string; value: string; note: string }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4">
      <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</div>
      <div className="mt-1 text-3xl font-semibold tabular-nums text-slate-900">{value}</div>
      <div className="mt-1 text-xs text-slate-500">{note}</div>
    </div>
  );
}

const LANES = [
  ["GREEN", "bg-emerald-500"],
  ["AMBER", "bg-amber-500"],
  ["RED", "bg-rose-500"],
  ["NOT_CHECKED", "bg-slate-400"],
] as const;

function Dashboard() {
  const { data: m, error } = useApi<Metrics>("/metrics", 10000);
  if (error) return <div className="p-5"><ErrorNote message={error} /></div>;
  if (!m) return <div className="p-5 text-slate-400">Loading…</div>;
  const open = Math.max(m.open, 1);
  return (
    <div className="mx-auto max-w-6xl p-5">
      <h1 className="text-xl font-semibold text-slate-900">Dashboard</h1>
      <p className="mb-4 text-slate-500">Counts from the requests in this system. All data is synthetic.</p>
      <div className="grid grid-cols-4 gap-3">
        <Stat title="Open requests" value={String(m.open)} note={`${m.open_past_deadline} past the deadline`} />
        <Stat
          title="Decided in time"
          value={share(m.decided_within_deadline, m.decided)}
          note={`${m.decided_within_deadline} of ${m.decided} decided requests`}
        />
        <Stat
          title="Time to recommendation"
          value={minutes(m.median_minutes_to_recommendation)}
          note="Median, from receipt to the checks finishing, including time in the queue"
        />
        <Stat title="Time to decision" value={minutes(m.median_minutes_to_decision)} note="Median, from receipt to a person deciding" />
        <Stat
          title="Approved as proposed"
          value={share(m.approvals_at_recommended_amount, m.approvals)}
          note={`${m.approvals_at_recommended_amount} of ${m.approvals} approvals used the proposed amount`}
        />
        <Stat
          title="Values confirmed"
          value={share(m.values_confirmed_by_both_readers, m.values_read)}
          note={`${m.values_confirmed_by_both_readers} of ${m.values_read} values agreed by both readers`}
        />
        <Stat title="Values corrected" value={String(m.values_corrected_by_reviewer)} note="Fixed or confirmed by a reviewer" />
        <Stat title="Decided" value={String(m.decided)} note="Approved or referred" />
      </div>
      <div className="mt-4 rounded-lg border border-slate-200 bg-white p-4">
        <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">Open requests by lane</div>
        <div className="mt-3 flex h-6 overflow-hidden rounded">
          {LANES.map(([lane, colour]) => {
            const count = m.open_by_lane[lane] ?? 0;
            return count ? <div key={lane} className={colour} style={{ width: `${(count / open) * 100}%` }} /> : null;
          })}
        </div>
        <div className="mt-2 flex gap-6 text-slate-700">
          {LANES.map(([lane, colour]) => (
            <span key={lane} className="flex items-center gap-2">
              <span className={`inline-block h-3 w-3 rounded-sm ${colour}`} />
              {lane === "NOT_CHECKED" ? "Not checked" : lane.charAt(0) + lane.slice(1).toLowerCase()}: {m.open_by_lane[lane] ?? 0}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  return (
    <Shell>
      <Dashboard />
    </Shell>
  );
}
