// Rupees in Indian digit grouping: 1,15,000.00
export function rupees(amount: string | number | null | undefined): string {
  if (amount === null || amount === undefined || amount === "") return "—";
  const value = Number(amount);
  if (!Number.isFinite(value)) return "—";
  return (
    "₹" +
    value.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  );
}

export function timeLeft(deadline: string, now: number): { text: string; overdue: boolean; urgent: boolean } {
  const seconds = Math.round((new Date(deadline).getTime() - now) / 1000);
  const overdue = seconds < 0;
  const total = Math.abs(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  const clock =
    hours > 0
      ? `${hours}h ${String(minutes).padStart(2, "0")}m`
      : `${minutes}m ${String(secs).padStart(2, "0")}s`;
  return { text: overdue ? `${clock} over` : clock, overdue, urgent: !overdue && seconds < 15 * 60 };
}

export function dateTime(value: string): string {
  return new Date(value).toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

const WORDS: Record<string, string> = {
  PRE_AUTH: "Pre-authorisation",
  DISCHARGE: "Discharge",
  RECEIVED: "Received",
  PROCESSING: "Being read",
  READY_FOR_REVIEW: "Ready for review",
  QUERY_RAISED: "Query sent",
  APPROVED: "Approved",
  REFERRED: "Referred to claims review",
  FAILED: "Could not be read",
  // Why a case is in its lane
  CHECKS_CLEAR: "All checks clear",
  FACTS_NOT_CONFIRMED: "A value needs confirming",
  CLINICAL_NOTE_UNVERIFIED: "Admission note could not be read reliably",
  TOTALS_MISMATCH: "Bill lines do not add up to the stated total",
  MISSING_MANDATORY_DOCUMENT: "A required document is missing",
  NON_NETWORK: "Hospital is outside the policy network",
  IDENTITY_MISMATCH: "Patient or policy details differ from our record",
  INITIAL_WAIT: "Inside the initial waiting period",
  SPECIFIC_WAIT: "Inside the waiting period for this condition",
  PED_WAIT: "Inside the pre-existing disease waiting period",
  POLICY_NOT_ACTIVE: "Admission is outside the active policy term",
  INVESTIGATION_ONLY: "Admission for investigation only (excluded)",
  UNDECLARED_PED_CLUE: "Possible undeclared long-standing condition",
  DIAGNOSIS_PROCEDURE_MISMATCH: "Procedure does not fit the diagnosis",
  DUPLICATE_LINE: "Possible duplicate bill line",
  TARIFF_ABOVE_TOLERANCE: "Charges above the agreed package tariff",
  SUM_INSURED_EXHAUSTED: "Sum insured is used up",
  // Deductions
  NON_PAYABLE_LIST_I: "Optional item not covered",
  NON_PAYABLE_LIST_II: "Already included in room charges",
  NON_PAYABLE_LIST_III: "Already included in procedure charges",
  NON_PAYABLE_LIST_IV: "Already included in treatment cost",
  ROOM_RENT_EXCESS: "Room rent above the policy limit",
  ROOM_RENT_PROPORTIONATE: "Proportionate deduction for a higher room",
  ICU_CAP_EXCESS: "ICU charge above the policy limit",
  SUB_LIMIT_EXCESS: "Above the limit for this procedure",
  TARIFF_VARIANCE: "Above the agreed package tariff",
  CO_PAY: "Co-payment",
  // Checks
  REQUIRED_DOCUMENTS: "Required documents",
  TOTALS: "Totals add up",
  COVER_TESTS_PASSED: "Cover tests",
  NETWORK: "Hospital network",
  NO_WARNINGS: "No warnings",
  FACT_NOT_CONFIRMED: "Value not confirmed",
  PRICING_PROVISIONAL: "Amount worked out",
  PRICING_HELD: "Amount held",
  PRICING_EXCLUDED: "Not payable on these facts",
  // Pricing
  PROVISIONAL: "Amount proposed",
  HELD: "Held: cannot be priced as submitted",
  EXCLUDED: "Not payable on these facts; refer, do not refuse",
  NOT_RUN: "Not checked: a value needs confirming first",
};

export function words(code: string | null | undefined): string {
  if (!code) return "—";
  if (WORDS[code]) return WORDS[code];
  const text = code.replace(/_/g, " ").toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
}
