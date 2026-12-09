"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useSyncExternalStore } from "react";
import { STAFF, saveUser, savedUser, type User } from "@/lib/api";
import { ThemeToggle } from "./Theme";

const ROLE: Record<string, string> = {
  HOSPITAL_DESK: "Hospital desk",
  MEDICAL_OFFICER: "Medical officer",
  SUPERVISOR: "Supervisor",
  ADMIN: "Admin",
};

function subscribe(onChange: () => void) {
  window.addEventListener("storage", onChange);
  return () => window.removeEventListener("storage", onChange);
}

// The signed-in user, read from the browser. Null on the server and before sign-in.
export function useUser(): User | null {
  const raw = useSyncExternalStore(
    subscribe,
    () => window.localStorage.getItem("preauth.devUser"),
    () => null,
  );
  return raw ? (JSON.parse(raw) as User) : null;
}

export function Shell({ children }: { children: React.ReactNode }) {
  const user = useUser();
  const router = useRouter();
  const path = usePathname();

  // Also runs when the sign-in ends while the app is open (expired, or signed out).
  useEffect(() => {
    if (!savedUser()) router.replace("/login");
  }, [router, user]);

  if (!user) return null;
  const staff = STAFF.includes(user.role);
  const links = staff
    ? [
        ["/inbox", "Inbox"],
        ["/upload", "New request"],
        ["/policies", "Policies"],
        ["/dashboard", "Dashboard"],
      ]
    : [["/upload", "New request"]];

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-20 flex items-center gap-6 border-b border-slate-200/70 bg-white/60 px-5 py-2.5 backdrop-blur-lg backdrop-saturate-150">
        <Link href={staff ? "/inbox" : "/upload"} className="text-base font-semibold text-slate-900">
          PreAuth Copilot
        </Link>
        <nav className="flex gap-1">
          {links.map(([href, label]) => {
            const active = path.startsWith(href) || (href === "/inbox" && path.startsWith("/cases"));
            return (
              <Link
                key={href}
                href={href}
                className={`rounded px-3 py-1.5 ${active ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`}
              >
                {label}
              </Link>
            );
          })}
        </nav>
        <div className="ml-auto flex items-center gap-3 text-slate-600">
          <span className="rounded bg-amber-100 px-2 py-0.5 text-xs text-amber-900">Synthetic data</span>
          <span>
            <span className="text-slate-400">Signed in as</span> {ROLE[user.role]}
          </span>
          <ThemeToggle />
          <button
            className="rounded border border-slate-300 px-2 py-1 hover:bg-slate-100"
            onClick={() => {
              saveUser(null);
              router.replace("/login");
            }}
          >
            Switch user
          </button>
        </div>
      </header>
      <main className="flex-1">{children}</main>
    </div>
  );
}
