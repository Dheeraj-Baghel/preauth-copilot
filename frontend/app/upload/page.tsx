"use client";

import Link from "next/link";
import { useState } from "react";
import { api, STAFF, type CaseDetail } from "@/lib/api";
import { dateTime } from "@/lib/format";
import { ErrorNote } from "@/components/bits";
import { Shell, useUser } from "@/components/Shell";
import { UploadChecklist } from "@/components/UploadChecklist";

function Upload() {
  const user = useUser();
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<CaseDetail | null>(null);

  async function send(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const body = new FormData();
      body.append("stage", "PRE_AUTH");
      files.forEach((file) => body.append("files", file));
      setCreated(await api<CaseDetail>("/cases", { method: "POST", body }));
      setFiles([]);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl p-5">
      <h1 className="text-xl font-semibold text-slate-900">New pre-authorisation request</h1>
      <p className="mt-1 text-slate-500">
        Step 1 of 2 · The one-hour clock starts when this request is received.
      </p>
      <form onSubmit={send} className="mt-4 rounded-lg border border-slate-200 bg-white p-4">
        <UploadChecklist stage="PRE_AUTH" />
        <label className="block font-medium text-slate-800">
          Documents (PDF, JPEG or PNG, up to 15 MB each)
          <input
            type="file"
            disabled={busy}
            multiple
            accept="application/pdf,image/jpeg,image/png"
            onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
            className="mt-2 block w-full rounded border border-slate-300 p-2 font-normal"
          />
        </label>
        {files.length > 0 && (
          <ul className="mt-2 list-inside list-disc text-slate-600">
            {files.map((f) => (
              <li key={f.name}>{f.name}</li>
            ))}
          </ul>
        )}
        <p className="mt-3 rounded bg-amber-50 px-3 py-2 text-xs text-amber-900">
          Synthetic documents only. When reading is switched on, page images are sent to a hosted
          model. Do not upload real patient records.
        </p>
        <div className="mt-3 flex items-center gap-3">
          <button
            disabled={busy || files.length === 0}
            className="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-40"
          >
            {busy ? "Sending…" : "Send pre-authorisation"}
          </button>
          <ErrorNote message={error} />
        </div>
      </form>
      {created && (
        <div className="mt-4 rounded-lg border border-emerald-300 bg-emerald-50 p-4 text-emerald-950">
          <div className="font-medium">
            Received as <span className="font-mono">{created.ref}</span>
          </div>
          <div>
            {created.submissions[0].documents.length} documents. Decision due by{" "}
            {dateTime(created.submissions[0].deadline_at)}.
          </div>
          {user && STAFF.includes(user.role) && (
            <Link href={`/cases/${created.id}`} className="mt-1 inline-block text-sky-700 underline">
              Open the case
            </Link>
          )}
        </div>
      )}
    </div>
  );
}

export default function UploadPage() {
  return (
    <Shell>
      <Upload />
    </Shell>
  );
}
