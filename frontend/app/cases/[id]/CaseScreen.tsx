"use client";

import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import {
  api,
  FINAL,
  REVIEWERS,
  type AuditEvent,
  type CaseDetail,
  type EvidenceLine,
  type Field,
  type Submission,
} from "@/lib/api";
import { dateTime, rupees, words } from "@/lib/format";
import { useApi, useNow } from "@/lib/useApi";
import { Card, Countdown, ErrorNote, LaneChip, StatusText } from "@/components/bits";
import { PageImage, type Highlight } from "@/components/PageImage";
import { useUser } from "@/components/Shell";
import { UploadChecklist } from "@/components/UploadChecklist";
import { DecisionPanel } from "./DecisionPanel";
import { ProgressPanel } from "./ProgressPanel";

const DOC: Record<string, string> = {
  pre_auth_form: "Request form",
  admission_note: "Admission note",
  investigation: "Investigation report",
  id_card: "ID card",
  discharge_summary: "Discharge summary",
  final_bill: "Final bill",
};
const FIELD: Record<string, string> = {
  icd10: "ICD-10 code",
  estimated_total_inr: "Estimated total",
  stated_total_inr: "Bill total",
  admission_at: "Admitted",
  admission_date: "Admitted",
  home_medications: "Medicines on arrival",
};
const GATE = ["", "Documents and totals", "Eligibility", "Warnings", "Amount"];
const DISCHARGE_DOCS = new Set(["discharge_summary", "final_bill"]);

function label(name: string): string {
  const text = FIELD[name] ?? name.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

interface Focus {
  documentId: string;
  page: number;
  highlights: Highlight[];
}

export function CaseScreen() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const wanted = useSearchParams().get("submission");
  const user = useUser();
  const now = useNow();
  // Refresh quickly while a request is being read, so its progress can be followed.
  const { data: found, error, reload } = useApi<CaseDetail>(`/cases/${id}`, (data) =>
    !data?.closed_at && data?.submissions.some((s) => s.status === "RECEIVED" || s.status === "PROCESSING") ? 700 : 4000,
  );
  const { data: audit, reload: reloadAudit } = useApi<AuditEvent[]>(`/cases/${id}/audit`, 8000);
  const [chosen, setChosen] = useState<string | null>(null);
  const [focus, setFocus] = useState<Focus | null>(null);
  const [addDischarge, setAddDischarge] = useState(false);
  const [changingCase, setChangingCase] = useState(false);
  const [caseError, setCaseError] = useState<string | null>(null);

  if (error && !found) return <div className="p-5"><ErrorNote message={error} /></div>;
  if (!found) return <div className="p-5 text-slate-400">Loading…</div>;

  const submissions = found.submissions;
  const submission =
    submissions.find((s) => s.id === (chosen ?? wanted)) ??
    submissions.find((s) => !FINAL.includes(s.status)) ??
    submissions[submissions.length - 1];
  const documents = submission.documents;
  const shown =
    focus && documents.some((d) => d.id === focus.documentId)
      ? focus
      : { documentId: documents[0]?.id, page: 1, highlights: [] };
  const document = documents.find((d) => d.id === shown.documentId);
  const canManage = !!user && REVIEWERS.includes(user.role);
  const closed = !!found.closed_at;
  const canReview = canManage && !closed;
  const wrongDocs = documents.filter((d) => d.doc_type && DOC[d.doc_type] &&
    DISCHARGE_DOCS.has(d.doc_type) !== (submission.stage === "DISCHARGE"));
  const refresh = () => {
    reload();
    reloadAudit();
  };

  async function endCase(remove: boolean) {
    const question = remove
      ? "Remove this case from the app? Its records and audit history will be kept."
      : "Close this case? You can still view it in the Closed inbox tab, but cannot upload, edit or decide on it.";
    if (!window.confirm(question)) return;
    setChangingCase(true);
    setCaseError(null);
    try {
      await api(`/cases/${id}${remove ? "" : "/close"}`, { method: remove ? "DELETE" : "POST" });
      if (remove) router.replace("/inbox");
      else refresh();
    } catch (error) {
      setCaseError(error instanceof Error ? error.message : String(error));
    } finally {
      setChangingCase(false);
    }
  }

  function showLines(lines: EvidenceLine[] | undefined, tone: Highlight["tone"]) {
    const placed = (lines ?? []).filter((l) => l.bbox && l.page);
    if (!placed.length) return;
    const first = placed[0];
    setFocus({
      documentId: first.document_id,
      page: first.page!,
      highlights: placed
        .filter((l) => l.document_id === first.document_id && l.page === first.page)
        .map((l) => ({ box: l.bbox!, tone })),
    });
  }

  return (
    <div className="flex h-[calc(100vh-49px)] flex-col">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2 border-b border-slate-200 bg-white px-5 py-2.5">
        <div>
          <div className="font-mono text-xs text-slate-500">{found.ref}</div>
          <div className="text-base font-semibold text-slate-900">
            {found.patient_name ?? "Patient not identified yet"}
          </div>
        </div>
        <div className="text-slate-600">
          <div>Member {found.member_id ?? "—"}</div>
          <div className="text-xs text-slate-500">
            Policy {found.policy_number ?? "—"} ({found.policy_id ?? "—"}) · Hospital {found.hospital_id ?? "—"}
          </div>
        </div>
        <div className="ml-auto flex flex-wrap gap-2">
          {submissions.map((s) => (
            <button
              key={s.id}
              onClick={() => {
                setChosen(s.id);
                setFocus(null);
              }}
              className={`flex items-center gap-2 rounded border px-3 py-1.5 ${
                s.id === submission.id ? "border-slate-900 bg-slate-50" : "border-slate-200 hover:bg-slate-50"
              }`}
            >
              <span className="font-medium">{words(s.stage)}</span>
              <LaneChip lane={s.lane} />
              <Countdown deadline={s.deadline_at} now={now} stopped={closed || FINAL.includes(s.status)} />
            </button>
          ))}
          {!closed && !submissions.some((s) => s.stage === "DISCHARGE") && (
            <button type="button" aria-expanded={addDischarge} onClick={() => setAddDischarge(!addDischarge)} className="rounded border border-dashed border-slate-400 px-3 py-1.5 text-slate-700 hover:bg-slate-50">
              {addDischarge ? "Cancel discharge upload" : "+ Add discharge documents"}
            </button>
          )}
          {canReview && <button disabled={changingCase} onClick={() => void endCase(false)} className="rounded border border-slate-300 px-3 py-1.5 text-slate-700">Close case</button>}
          {canManage && <button disabled={changingCase} onClick={() => void endCase(true)} className="rounded border border-rose-300 px-3 py-1.5 text-rose-700">Remove case</button>}
        </div>
      </div>
      {caseError && <div className="px-5 py-2"><ErrorNote message={caseError} /></div>}
      {closed && <div className="border-b border-slate-200 bg-slate-50 px-5 py-2 text-slate-700">Case closed · Read-only</div>}
      {!closed && addDischarge && !submissions.some((s) => s.stage === "DISCHARGE") && (
        <AddDischarge caseId={found.id} onDone={(id) => { setAddDischarge(false); setChosen(id); refresh(); }} />
      )}

      <div className="grid min-h-0 flex-1 grid-cols-[minmax(0,5fr)_minmax(0,4fr)_minmax(0,4fr)]">
        {/* Documents */}
        <div className="flex min-h-0 flex-col border-r border-slate-200 bg-slate-200 dark:bg-slate-50">
          <div className="flex flex-wrap gap-1 border-b border-slate-300 bg-white p-2">
            {documents.map((d) => (
              <button
                key={d.id}
                onClick={() => setFocus({ documentId: d.id, page: 1, highlights: [] })}
                className={`rounded px-2 py-1 text-xs ${
                  d.id === shown.documentId ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                }`}
                title={d.filename}
              >
                {DOC[d.doc_type ?? ""] ?? d.filename}
              </button>
            ))}
            {document && (document.page_count ?? 1) > 1 && (
              <span className="ml-auto flex items-center gap-1 text-xs text-slate-600">
                Page
                {Array.from({ length: document.page_count ?? 1 }, (_, i) => i + 1).map((n) => (
                  <button
                    key={n}
                    onClick={() => setFocus({ documentId: document.id, page: n, highlights: [] })}
                    className={`rounded px-1.5 py-0.5 ${n === shown.page ? "bg-slate-900 text-white" : "bg-slate-100"}`}
                  >
                    {n}
                  </button>
                ))}
              </span>
            )}
          </div>
          <div className="min-h-0 flex-1 overflow-auto p-3">
            {document ? (
              <div className="bg-white shadow">
                <PageImage documentId={document.id} page={shown.page} highlights={shown.highlights} />
              </div>
            ) : (
              <div className="p-6 text-slate-500">No documents.</div>
            )}
          </div>
        </div>

        {/* What was read */}
        <div className="flex min-h-0 flex-col gap-3 overflow-auto border-r border-slate-200 p-3">
          <Card title="Values read from the documents">
            <p className="mb-2 text-xs text-slate-500">
              Confirmed means the model and a second, independent reader agreed on the same text in
              the same place. Click a value to see where it is on the page.
            </p>
            {documents
              .filter((d) => d.fields.length)
              .map((d) => (
                <div key={d.id} className="mb-3 last:mb-0">
                  <div className="mb-1 text-xs font-semibold text-slate-700">{DOC[d.doc_type ?? ""] ?? d.filename}</div>
                  {d.fields.map((f) => (
                    <FieldRow
                      key={f.id}
                      field={f}
                      pageNote={(d.page_count ?? 1) > 1 && f.page ? ` (page ${f.page})` : ""}
                      editable={canReview && !FINAL.includes(submission.status)}
                      onShow={() =>
                        f.page &&
                        setFocus({
                          documentId: d.id,
                          page: f.page,
                          highlights: f.bbox ? [{ box: f.bbox, tone: "value" }] : [],
                        })
                      }
                      onSaved={refresh}
                    />
                  ))}
                </div>
              ))}
            {!documents.some((d) => d.fields.length) && (
              <div className="text-slate-500">
                {submission.status === "RECEIVED" || submission.status === "PROCESSING"
                  ? "The documents are being read…"
                  : "Nothing was read from these documents. Review them by hand."}
              </div>
            )}
          </Card>
          <Charges submission={submission} onShow={showLines} />
        </div>

        {/* Recommendation and decision */}
        <div className="flex min-h-0 flex-col gap-3 overflow-auto p-3">
          <ProgressPanel key={`progress-${submission.id}`} submission={submission} />
          {wrongDocs.length > 0 && (
            <div role="alert" className="rounded border border-amber-300 bg-amber-50 p-3 text-amber-950">
              <p className="font-semibold">Documents in the wrong stage</p>
              <p>{wrongDocs.map((d) => DOC[d.doc_type!] ?? d.filename).join(", ")} belong in {submission.stage === "PRE_AUTH" ? "Discharge" : "Pre-authorisation"}. These files cannot be used to recommend an amount for this stage.</p>
              <p className="mt-1">If this is a test upload, remove the mixed-up case and start again with the correct packet.</p>
            </div>
          )}
          <Recommendation submission={submission} closed={closed} wrongStage={wrongDocs.length > 0} />
          <Card title="Checks">
            {submission.checks.length === 0 && <div className="text-slate-500">Not run yet.</div>}
            {[1, 2, 3, 4].map((gate) => {
              const checks = submission.checks.filter((c) => c.gate === gate);
              if (!checks.length) return null;
              return (
                <div key={gate} className="mb-2 last:mb-0">
                  <div className="text-xs font-semibold text-slate-700">
                    {gate}. {GATE[gate]}
                  </div>
                  {checks.map((c) => (
                    <button
                      key={c.id}
                      onClick={() => showLines(c.evidence?.lines, "deduction")}
                      className="flex w-full gap-2 rounded px-1 py-1 text-left hover:bg-slate-50"
                    >
                      <span className={c.status === "PASS" ? "text-emerald-600" : "font-bold text-rose-600"}>
                        {c.status === "PASS" ? "✓" : "!"}
                      </span>
                      <span>
                        <span className="text-slate-900">{words(c.code)}</span>
                        {c.policy_clause && <span className="text-xs text-slate-500"> · clause {c.policy_clause}</span>}
                        <span className="block text-xs text-slate-500">
                          {c.code === "FACT_NOT_CONFIRMED" ? label(c.detail ?? "") : c.detail}
                        </span>
                      </span>
                    </button>
                  ))}
                </div>
              );
            })}
          </Card>
          <DraftReply key={`draft-${submission.id}`} draft={submission.summary?.draft_reply ?? ""} />
          <DecisionPanel key={`decision-${submission.id}`} submission={submission} canReview={canReview} onDone={refresh} />
          <Card title="History">
            {(audit ?? []).map((e) => (
              <div key={e.id} className="flex gap-2 py-0.5 text-xs">
                <span className="w-28 shrink-0 text-slate-500">{dateTime(e.at)}</span>
                <span className="text-slate-800">{words(e.action.replace(".", " "))}</span>
                <span className="ml-auto text-slate-400">{e.actor_id ? "person" : "system"}</span>
              </div>
            ))}
          </Card>
        </div>
      </div>
    </div>
  );
}

function DraftReply({ draft }: { draft: string }) {
  // Follows the system's draft until the reviewer starts typing; then their text is kept.
  const [edited, setEdited] = useState<string | null>(null);
  return (
    <Card
      title="Draft reply to the hospital"
      aside={
        edited !== null && (
          <button onClick={() => setEdited(null)} className="text-xs text-sky-700 hover:underline">
            Reset to draft
          </button>
        )
      }
    >
      <textarea
        value={edited ?? draft}
        onChange={(e) => setEdited(e.target.value)}
        rows={7}
        className="w-full rounded border border-slate-300 p-2 font-mono text-xs"
      />
      <p className="mt-1 text-xs text-slate-500">
        A starting point for you to edit and send yourself. The system sends nothing.
      </p>
    </Card>
  );
}

function FieldRow({ field, pageNote, editable, onShow, onSaved }: { field: Field; pageNote: string; editable: boolean; onShow: () => void; onSaved: () => void }) {
  const [draft, setDraft] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const corrected = field.corrected_value !== null;
  const value = field.corrected_value ?? field.value ?? "";
  const chip = corrected
    ? ["Corrected", "bg-sky-100 text-sky-900"]
    : field.status === "AUTO"
      ? ["Confirmed", "bg-emerald-100 text-emerald-900"]
      : ["Check", "bg-amber-200 text-amber-950"];

  async function save() {
    try {
      await api(`/fields/${field.id}`, { method: "PATCH", body: JSON.stringify({ value: draft }) });
      setDraft(null);
      setError(null);
      onSaved();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  return (
    <div className={`rounded px-1 py-1 ${!corrected && field.status !== "AUTO" ? "bg-amber-50" : ""}`}>
      <div className="flex items-start gap-2">
        <button onClick={onShow} className="min-w-0 flex-1 text-left hover:underline">
          <span className="block text-xs text-slate-500">{label(field.name)}{pageNote}</span>
          <span className="block break-words text-slate-900">{value}</span>
          {corrected && field.value !== field.corrected_value && (
            <span className="block text-xs text-slate-400 line-through">{field.value}</span>
          )}
        </button>
        <span className={`mt-0.5 shrink-0 rounded px-1.5 py-0.5 text-xs ${chip[1]}`}>{chip[0]}</span>
        {editable && draft === null && (
          <button onClick={() => setDraft(value)} className="mt-0.5 shrink-0 text-xs text-sky-700 hover:underline">
            {field.status === "AUTO" || corrected ? "Edit" : "Confirm or fix"}
          </button>
        )}
      </div>
      {draft !== null && (
        <div className="mt-1 flex gap-2">
          <input
            autoFocus
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && void save()}
            className="min-w-0 flex-1 rounded border border-slate-400 px-2 py-1"
          />
          <button onClick={() => void save()} disabled={!draft.trim()} className="rounded bg-slate-900 px-2 py-1 text-white disabled:opacity-40">
            Save
          </button>
          <button onClick={() => setDraft(null)} className="rounded border border-slate-300 px-2 py-1">
            Cancel
          </button>
        </div>
      )}
      <ErrorNote message={error} />
    </div>
  );
}

function Charges({ submission, onShow }: { submission: Submission; onShow: (lines: EvidenceLine[], tone: Highlight["tone"]) => void }) {
  const lines = submission.bill_lines;
  const cut = new Map<string, number>();
  for (const d of submission.deductions) {
    for (const l of d.evidence?.lines ?? []) cut.set(l.ref, (cut.get(l.ref) ?? 0) + Number(l.amount_inr ?? 0));
  }
  const total = lines.reduce((sum, l) => sum + Number(l.amount_inr), 0);
  return (
    <Card title={submission.stage === "PRE_AUTH" ? "Estimate lines" : "Bill lines"} aside={<span className="text-xs text-slate-500">{lines.length} lines</span>}>
      {lines.length === 0 ? (
        <div className="text-slate-500">No lines were read.</div>
      ) : (
        <table className="w-full text-xs">
          <thead className="text-left text-slate-500">
            <tr>
              <th className="py-1 pr-2">Ref</th>
              <th className="py-1 pr-2">Particulars</th>
              <th className="py-1 pr-2 text-right">Billed</th>
              <th className="py-1 text-right">Not payable</th>
            </tr>
          </thead>
          <tbody>
            {lines.map((l) => (
              <tr
                key={l.id}
                onClick={() => onShow([{ ref: l.line_ref, document_id: l.document_id, page: l.page, bbox: l.bbox, particulars: l.particulars }], cut.has(l.line_ref) ? "deduction" : "value")}
                className="cursor-pointer border-t border-slate-100 hover:bg-slate-50"
              >
                <td className="py-1 pr-2 font-mono text-slate-500">{l.line_ref}</td>
                <td className="py-1 pr-2 text-slate-900">
                  {l.particulars}
                  {l.quantity !== null && l.quantity !== 1 && <span className="text-slate-400"> × {l.quantity}</span>}
                </td>
                <td className="py-1 pr-2 text-right font-mono tabular-nums">{rupees(l.amount_inr)}</td>
                <td className="py-1 text-right font-mono tabular-nums text-rose-700">{cut.has(l.line_ref) ? rupees(cut.get(l.line_ref)) : ""}</td>
              </tr>
            ))}
            <tr className="border-t-2 border-slate-300 font-semibold">
              <td />
              <td className="py-1">Lines add up to</td>
              <td className="py-1 pr-2 text-right font-mono tabular-nums">{rupees(total)}</td>
              <td />
            </tr>
          </tbody>
        </table>
      )}
      {submission.deductions.length > 0 && (
        <div className="mt-3 border-t border-slate-200 pt-2">
          <div className="mb-1 text-xs font-semibold text-slate-700">Deductions</div>
          {submission.deductions.map((d) => (
            <button key={d.id} onClick={() => onShow(d.evidence?.lines ?? [], "deduction")} className="block w-full rounded px-1 py-1 text-left hover:bg-slate-50">
              <span className="flex gap-2">
                <span className="text-slate-900">{words(d.code)}</span>
                <span className="text-xs text-slate-500">clause {d.policy_clause}</span>
                <span className="ml-auto font-mono tabular-nums text-rose-700">{rupees(d.amount_inr)}</span>
              </span>
              <span className="block text-xs text-slate-500">
                {(d.bill_line_refs ?? []).length <= 4 ? (d.bill_line_refs ?? []).join(", ") : `${d.bill_line_refs!.length} lines`} · {d.calculation}
              </span>
            </button>
          ))}
        </div>
      )}
    </Card>
  );
}

function Recommendation({ submission, closed, wrongStage }: { submission: Submission; closed: boolean; wrongStage: boolean }) {
  const checks = submission.summary?.checks;
  const waiting = submission.status === "RECEIVED" || submission.status === "PROCESSING";
  return (
    <Card title="Recommendation" aside={closed ? "Case closed" : <StatusText status={submission.status} />}>
      {waiting && !closed && <div className="text-sky-700">The documents are being read. You can still decide now.</div>}
      {wrongStage && <div className="text-amber-950">No amount proposed for these documents.</div>}
      {!waiting && !checks && <div className="text-slate-500">The checks have not run for this request. Review it by hand.</div>}
      {checks && !wrongStage && (
        <>
          <div className="flex items-center gap-3">
            <LaneChip lane={checks.lane} />
            <span className="text-slate-700">{words(checks.pricing_status)}</span>
          </div>
          <div className="mt-2 text-xs text-slate-500">Proposed amount</div>
          <div className="font-mono text-2xl font-semibold tabular-nums text-slate-900">
            {checks.payable_amount_inr === null ? "No amount proposed" : rupees(checks.payable_amount_inr)}
          </div>
          {checks.unconfirmed_facts.length > 0 && (
            <div className="mt-2 rounded border border-amber-300 bg-amber-50 px-3 py-2 text-amber-950">
              The checks did not run because these values are not confirmed:{" "}
              <strong>{checks.unconfirmed_facts.map(label).join(", ")}</strong>. Review any flagged fields in the middle column.
              {checks.unconfirmed_facts.includes("bill_lines") && " Bill lines cannot be edited here. Compare them with the uploaded bill before deciding."}
            </div>
          )}
          <ul className="mt-2 list-inside list-disc text-slate-700">
            {checks.routing_reasons.map((r) => (
              <li key={r}>{words(r)}</li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-slate-500">A recommendation for you to check. Nothing is approved or refused automatically.</p>
        </>
      )}
    </Card>
  );
}

function AddDischarge({ caseId, onDone }: { caseId: string; onDone: (id: string) => void }) {
  const [error, setError] = useState<string | null>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  async function send(event: React.FormEvent) {
    event.preventDefault();
    if (!files.length || busy) return;
    setBusy(true);
    setError(null);
    const body = new FormData();
    body.append("stage", "DISCHARGE");
    Array.from(files).forEach((f) => body.append("files", f));
    try {
      const uploaded = await api<{ id: string }>(`/cases/${caseId}/submissions`, { method: "POST", body });
      onDone(uploaded.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={send} className="border-b border-slate-200 bg-white px-5 py-3">
      <div className="max-w-2xl">
        <UploadChecklist stage="DISCHARGE" />
        <label className="block text-sm text-slate-700">
          Step 2 of 2 · Discharge documents (synthetic files only)
          <input type="file" multiple disabled={busy} accept="application/pdf,image/jpeg,image/png" className="mt-1 block w-full rounded border border-slate-300 p-2" onChange={(e) => setFiles(Array.from(e.target.files ?? []))} />
        </label>
        {files.length > 0 && <p className="mt-1 text-sm text-slate-600">Selected: {files.map((f) => f.name).join(", ")}</p>}
        <button disabled={busy || !files.length} className="mt-2 rounded bg-slate-900 px-4 py-1.5 text-white disabled:opacity-40">
          {busy ? "Sending…" : "Send discharge request"}
        </button>
        <ErrorNote message={error} />
      </div>
    </form>
  );
}
