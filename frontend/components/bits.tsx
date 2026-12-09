"use client";

import type { Lane, SubmissionStatus } from "@/lib/api";
import { timeLeft, words } from "@/lib/format";

const LANE: Record<string, string> = {
  GREEN: "bg-emerald-100 text-emerald-900 border-emerald-300",
  AMBER: "bg-amber-100 text-amber-900 border-amber-300",
  RED: "bg-rose-100 text-rose-900 border-rose-300",
};

export function LaneChip({ lane }: { lane: Lane | null }) {
  if (!lane) return <span className="text-slate-400">Not checked</span>;
  return (
    <span className={`inline-block rounded border px-2 py-0.5 text-xs font-semibold ${LANE[lane]}`}>
      {lane}
    </span>
  );
}

export function StatusText({ status }: { status: SubmissionStatus }) {
  const done = status === "APPROVED" || status === "REFERRED";
  const waiting = status === "RECEIVED" || status === "PROCESSING";
  return (
    <span className={done ? "text-slate-500" : waiting ? "text-sky-700" : "text-slate-800"}>
      {words(status)}
    </span>
  );
}

export function Countdown({ deadline, now, stopped }: { deadline: string; now: number; stopped?: boolean }) {
  if (stopped) return <span className="text-slate-400">Decided</span>;
  const left = timeLeft(deadline, now);
  const colour = left.overdue
    ? "bg-rose-600 text-white"
    : left.urgent
      ? "bg-amber-500 text-white"
      : "bg-slate-100 text-slate-800";
  return (
    <span className={`inline-block rounded px-2 py-0.5 font-mono text-xs tabular-nums ${colour}`}>
      {left.text}
    </span>
  );
}

export function ErrorNote({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <div className="rounded border border-rose-300 bg-rose-50 px-3 py-2 text-rose-900">{message}</div>
  );
}

export function Card({ title, children, aside }: { title: string; children: React.ReactNode; aside?: React.ReactNode }) {
  return (
    <section className="rounded-lg border border-slate-200 bg-white">
      <div className="flex items-center border-b border-slate-100 px-3 py-2">
        <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</h2>
        <div className="ml-auto">{aside}</div>
      </div>
      <div className="p-3">{children}</div>
    </section>
  );
}
