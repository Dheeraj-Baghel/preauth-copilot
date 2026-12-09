"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { MotionConfig, motion, type Variants } from "motion/react";
import { api, STAFF, saveUser, type DemoSession, type Role, type User } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { ErrorNote } from "@/components/bits";
import { ThemeToggle } from "@/components/Theme";

// The people who use the app, in the words they would use for themselves.
const ROLES: {
  role: Role;
  title: string;
  line: string;
  can: string[];
  tile: string;
  icon: React.ReactNode;
}[] = [
  {
    role: "MEDICAL_OFFICER",
    title: "Medical officer",
    line: "I review cashless requests",
    can: ["See the inbox and every case", "Correct values, then approve, query or refer"],
    tile: "bg-emerald-100 text-emerald-800",
    icon: (
      <>
        <path d="M9 4h6a1 1 0 0 1 1 1v1H8V5a1 1 0 0 1 1-1Z" />
        <path d="M8 6H6.5A1.5 1.5 0 0 0 5 7.5v11A1.5 1.5 0 0 0 6.5 20h11a1.5 1.5 0 0 0 1.5-1.5v-11A1.5 1.5 0 0 0 17.5 6H16" />
        <path d="m9 13 2 2 4-4" />
      </>
    ),
  },
  {
    role: "SUPERVISOR",
    title: "Supervisor",
    line: "I lead the review team",
    can: ["Everything a medical officer can do", "Confirm that policy rules match the wording"],
    tile: "bg-sky-100 text-sky-800",
    icon: (
      <>
        <circle cx="9" cy="8" r="3" />
        <path d="M3.5 19a5.5 5.5 0 0 1 11 0" />
        <circle cx="17" cy="9" r="2.3" />
        <path d="M16 14.200a4.5 4.5 0 0 1 4.5 4.5" />
      </>
    ),
  },
  {
    role: "ADMIN",
    title: "Admin",
    line: "I look after policies and rules",
    can: ["Confirm policy rules", "Read cases, but never decide a claim"],
    tile: "bg-amber-100 text-amber-800",
    icon: (
      <>
        <path d="M12 3.5 5 6.300v5.200c0 4.2 2.8 7.4 7 9 4.2-1.6 7-4.8 7-9V6.300L12 3.500Z" />
        <path d="m9.3 12 2 2 3.5-3.7" />
      </>
    ),
  },
  {
    role: "HOSPITAL_DESK",
    title: "Hospital desk",
    line: "I send requests for a hospital",
    can: ["Upload a patient's documents", "Cannot open the inbox or any case"],
    tile: "bg-rose-100 text-rose-800",
    icon: (
      <>
        <path d="M5 20V6.500A1.5 1.5 0 0 1 6.5 5h7A1.5 1.5 0 0 1 15 6.500V20" />
        <path d="M15 10h2.500A1.5 1.5 0 0 1 19 11.500V20M3.5 20h17" />
        <path d="M10 8.500v4M8 10.500h4" />
      </>
    ),
  },
];

const GROUP: Variants = { hidden: {}, show: { transition: { staggerChildren: 0.07, delayChildren: 0.15 } } };
const ITEM: Variants = {
  hidden: { opacity: 0, y: 18 },
  show: { opacity: 1, y: 0, transition: { duration: 0.5, ease: [0.22, 1, 0.36, 1] } },
};

function home(user: User): string {
  return STAFF.includes(user.role) ? "/inbox" : "/upload";
}

export function SignIn() {
  const router = useRouter();
  const as = useSearchParams().get("as");
  // How this installation signs people in: "dev" on a developer's machine, "demo" on the
  // public demo (a signed, expiring token per role), "token" where a provider handles it.
  const { data: options, error: optionsError } = useApi<{ mode: string }>("/auth/options");
  const mode = options?.mode;
  const { data: users, error: usersError } = useApi<User[]>(mode === "dev" ? "/dev/users" : null);
  const [entering, setEntering] = useState<Role | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const error = optionsError ?? usersError;

  async function enter(role: Role) {
    setEntering(role);
    setFailed(null);
    try {
      if (mode === "demo") {
        const session = await api<DemoSession>("/auth/demo", { method: "POST", body: JSON.stringify({ role }) });
        saveUser(session.user, session.token, session.expires_at);
        router.replace(home(session.user));
      } else {
        const user = users?.find((u) => u.role === role);
        if (!user) throw new Error("No account for this role");
        saveUser(user);
        router.replace(home(user));
      }
    } catch (e) {
      setFailed(e instanceof Error ? e.message : String(e));
      setEntering(null);
    }
  }

  // A link can name the account to use, which the automated checks rely on.
  useEffect(() => {
    const match = users?.find((u) => u.email === as);
    if (match) {
      saveUser(match);
      router.replace(home(match));
    }
  }, [users, as, router]);

  return (
    <MotionConfig reducedMotion="user">
      <div className="relative min-h-screen overflow-hidden bg-slate-50">
        {/* Background: soft colour that drifts slowly, under a fine dot grid. */}
        <div aria-hidden className="pointer-events-none absolute inset-0">
          <motion.div
            className="absolute -left-40 -top-40 h-[34rem] w-[34rem] rounded-full bg-emerald-300/40 blur-3xl"
            animate={{ x: [0, 60, 0], y: [0, 40, 0] }}
            transition={{ duration: 22, repeat: Infinity, ease: "easeInOut" }}
          />
          <motion.div
            className="absolute -bottom-48 -right-32 h-[38rem] w-[38rem] rounded-full bg-sky-300/40 blur-3xl"
            animate={{ x: [0, -50, 0], y: [0, -30, 0] }}
            transition={{ duration: 26, repeat: Infinity, ease: "easeInOut" }}
          />
          <motion.div
            className="absolute left-1/2 top-1/3 h-72 w-72 rounded-full bg-amber-200/40 blur-3xl"
            animate={{ x: [0, 30, -20, 0], y: [0, -40, 10, 0] }}
            transition={{ duration: 30, repeat: Infinity, ease: "easeInOut" }}
          />
          <div className="absolute inset-0 bg-[radial-gradient(circle,var(--color-slate-300)_1px,transparent_1px)] opacity-50 [background-size:22px_22px] [mask-image:radial-gradient(ellipse_at_center,black_30%,transparent_75%)]" />
        </div>

        <div className="relative mx-auto flex min-h-screen max-w-4xl flex-col px-5 py-6">
          <div className="flex items-center">
            <Link href="/" className="group flex items-center gap-2 font-semibold text-slate-900">
              <span aria-hidden className="inline-block transition-transform duration-200 group-hover:-translate-x-1">
                ←
              </span>
              PreAuth Copilot
            </Link>
            <div className="ml-auto flex items-center gap-3">
              <span className="rounded bg-amber-100 px-2 py-0.5 text-xs text-amber-900">Synthetic data</span>
              <ThemeToggle />
            </div>
          </div>

          <motion.div className="my-auto py-10" variants={GROUP} initial="hidden" animate="show">
            <motion.p variants={ITEM} className="text-sm font-medium uppercase tracking-widest text-emerald-700">
              Sign in
            </motion.p>
            <motion.h1 variants={ITEM} className="mt-2 text-4xl font-semibold tracking-tight text-slate-900 sm:text-5xl">
              Are you a…
            </motion.h1>
            <motion.p variants={ITEM} className="mt-3 max-w-xl text-base text-slate-600">
              Choose how you work with cashless requests. What you can see and do depends on your role.
            </motion.p>

            <div className="mt-8 grid gap-4 sm:grid-cols-2">
              {ROLES.map((r) => {
                const user = mode === "demo" || users?.some((u) => u.role === r.role);
                const busy = entering === r.role;
                return (
                  <motion.button
                    key={r.role}
                    variants={ITEM}
                    whileHover={user ? { y: -4 } : undefined}
                    whileTap={user ? { scale: 0.98 } : undefined}
                    disabled={!user || entering !== null}
                    onClick={() => void enter(r.role)}
                    className="group relative flex gap-4 rounded-2xl border border-slate-200/80 bg-white/70 p-5 text-left shadow-sm backdrop-blur-md hover:border-emerald-500 hover:bg-white hover:shadow-xl hover:shadow-emerald-900/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-600 disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    <span className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-xl ${r.tile}`}>
                      <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
                        {r.icon}
                      </svg>
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-lg font-semibold text-slate-900">{r.title}</span>
                      <span className="block text-slate-600">{r.line}</span>
                      <span className="mt-3 block space-y-1 text-sm text-slate-500">
                        {r.can.map((line) => (
                          <span key={line} className="flex gap-2">
                            <span aria-hidden className={line.startsWith("Cannot") ? "text-slate-400" : "text-emerald-600"}>
                              {line.startsWith("Cannot") ? "–" : "✓"}
                            </span>
                            {line}
                          </span>
                        ))}
                      </span>
                      <span className="mt-4 flex items-center gap-1 text-sm font-medium text-emerald-700">
                        {busy ? "Signing in…" : `Continue as ${r.title.toLowerCase()}`}
                        <span aria-hidden className="inline-block transition-transform duration-200 group-hover:translate-x-1.5">
                          →
                        </span>
                      </span>
                    </span>
                  </motion.button>
                );
              })}
            </div>

            <motion.div variants={ITEM} className="mt-6 space-y-2">
              <ErrorNote
                message={
                  error
                    ? `The sign-in service cannot be reached (${error}). It may be waking up; try again in a minute.`
                    : failed
                      ? `Sign-in did not work: ${failed}`
                      : mode === "token"
                        ? "Sign-in for this installation is handled by your organisation and is not set up here."
                        : null
                }
              />
              <p className="max-w-2xl text-sm text-slate-500">
                This is demo access: there is no password, and every case is made up. An insurer running this
                for real would sign its own staff in with their work accounts.
              </p>
            </motion.div>
          </motion.div>
        </div>
      </div>
    </MotionConfig>
  );
}
