import type { Stage } from "@/lib/api";

export function UploadChecklist({ stage }: { stage: Stage }) {
  const preAuth = stage === "PRE_AUTH";
  const files = preAuth
    ? [
        ["Cashless request form with the cost estimate", "cashless_request.pdf"],
        ["Admission note", "admission_note.pdf"],
        ["Investigation report(s)", "investigation_1.pdf"],
        ["Patient ID card", "kyc_card.pdf"],
      ]
    : [
        ["Discharge summary", "discharge_summary.pdf"],
        ["Final itemised bill (not the estimate)", "final_bill.pdf"],
      ];
  return (
    <div className="mb-3 rounded-md bg-slate-50 p-3 text-slate-800">
      <p className="font-semibold">Upload only {preAuth ? "pre-authorisation" : "discharge"} documents</p>
      <ul className="mt-1 list-inside list-disc text-sm">
        {files.map(([label, filename]) => (
          <li key={filename}>{label} <span className="text-slate-500">· {filename}</span></li>
        ))}
      </ul>
      <p className="mt-2 text-sm text-slate-600">
        {preAuth
          ? "Using the test bundle? Select files from the pre_auth folder only. Add the final bill and discharge summary later from the case."
          : "Using the test bundle? Select both files from the discharge folder only. Do not upload the original request form or cost estimate here."}
      </p>
    </div>
  );
}