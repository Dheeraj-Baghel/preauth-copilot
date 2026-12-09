"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect } from "react";
import { STAFF, saveUser, type User } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { ErrorNote } from "@/components/bits";

const WHAT: Record<string, string> = {
  MEDICAL_OFFICER: "Reviews requests, corrects values, approves, queries or refers",
  SUPERVISOR: "Everything a medical officer does, and confirms policy rules",
  ADMIN: "Confirms policy rules; cannot decide requests",
  HOSPITAL_DESK: "Uploads requests; cannot read cases",
};

export function SignIn() {
  const router = useRouter();
  const as = useSearchParams().get("as");
  const { data: users, error } = useApi<User[]>("/dev/users");

  function choose(user: User) {
    saveUser(user);
    router.replace(STAFF.includes(user.role) ? "/inbox" : "/upload");
  }

  useEffect(() => {
    const match = users?.find((u) => u.email === as);
    if (match) {
      saveUser(match);
      router.replace(STAFF.includes(match.role) ? "/inbox" : "/upload");
    }
  }, [users, as, router]);

  return (
    <div className="mx-auto mt-24 max-w-md">
      <h1 className="text-2xl font-semibold text-slate-900">PreAuth Copilot</h1>
      <p className="mt-1 text-slate-600">Cashless pre-authorisation review. Synthetic data only.</p>
      <div className="mt-6 rounded-lg border border-slate-200 bg-white p-4">
        <h2 className="font-medium text-slate-900">Choose a development user</h2>
        <p className="mt-1 text-xs text-slate-500">
          This stands in for real sign-in while the app runs locally. It is refused outside
          local and test environments.
        </p>
        <div className="mt-3 flex flex-col gap-2">
          <ErrorNote message={error} />
          {users?.map((user) => (
            <button
              key={user.id}
              onClick={() => choose(user)}
              className="rounded border border-slate-200 px-3 py-2 text-left hover:border-slate-400 hover:bg-slate-50"
            >
              <div className="font-medium text-slate-900">{user.name}</div>
              <div className="text-xs text-slate-500">{WHAT[user.role]}</div>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
