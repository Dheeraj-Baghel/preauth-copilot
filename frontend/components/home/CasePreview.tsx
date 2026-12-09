"use client";

import { animate, motion, useMotionValue, useReducedMotion, useTransform } from "motion/react";
import { useEffect } from "react";
import { rupees } from "@/lib/format";

const BILLED = 115000;
const PROPOSED = 108450;

function appear(delay: number) {
  return {
    initial: { opacity: 0, y: 6 },
    animate: { opacity: 1, y: 0 },
    transition: { delay, duration: 0.4 },
  };
}

// A small picture of the case screen with made-up numbers. It plays the story once: the
// page is read, a bill line is marked, the deductions appear and the amount comes down.
export function CasePreview() {
  const still = useReducedMotion();
  const amount = useMotionValue(PROPOSED);
  const shown = useTransform(amount, (value) => rupees(Math.round(value)));

  useEffect(() => {
    if (still) return;
    amount.set(BILLED);
    const run = animate(amount, PROPOSED, { delay: 2.3, duration: 1.1, ease: "easeOut" });
    return () => run.stop();
  }, [amount, still]);

  return (
    <div aria-hidden className="relative">
      <motion.div
        initial={{ opacity: 0, y: 30, scale: 0.97 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ delay: 0.2, duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
        className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl shadow-slate-300/50"
      >
        <div className="flex items-center gap-3 border-b border-slate-200 px-4 py-3">
          <div>
            <div className="font-mono text-xs text-slate-500">CASE-0142 · Discharge</div>
            <div className="text-base font-semibold text-slate-900">Sample patient</div>
          </div>
          <motion.span
            {...appear(2.2)}
            className="ml-auto rounded border border-amber-300 bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-900"
          >
            AMBER
          </motion.span>
          <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs tabular-nums text-slate-800">2h 41m</span>
        </div>

        <div className="grid grid-cols-[5fr_6fr]">
          {/* The page, with the evidence marked */}
          <div className="border-r border-slate-200 bg-slate-200 p-3 dark:bg-slate-50">
            <div className="relative overflow-hidden rounded-sm bg-white p-3 shadow">
              <div className="h-2 w-2/3 rounded bg-slate-300" />
              <div className="mt-1.5 h-1.5 w-1/3 rounded bg-slate-200" />
              <div className="mt-4 space-y-2">
                {[0, 1, 2, 3, 4, 5].map((row) => (
                  <div key={row} className="relative flex items-center gap-2 px-1.5 py-1.5">
                    <div className="h-1.5 flex-1 rounded bg-slate-200" />
                    <div className="h-1.5 w-8 rounded bg-slate-300" />
                    {row === 3 && (
                      <motion.div
                        initial={{ opacity: 0, scale: 1.15 }}
                        animate={{ opacity: 1, scale: 1 }}
                        transition={{ delay: 1.7, duration: 0.35 }}
                        className="absolute inset-0 rounded-sm border-2 border-rose-500 bg-rose-400/20"
                      />
                    )}
                  </div>
                ))}
              </div>
              <div className="mt-3 flex justify-end">
                <div className="h-2 w-14 rounded bg-slate-400" />
              </div>
              {!still && (
                <motion.div
                  initial={{ top: "-15%", opacity: 0 }}
                  animate={{ top: ["-15%", "100%"], opacity: [0, 1, 1, 0] }}
                  transition={{ delay: 0.8, duration: 1.3, ease: "easeInOut" }}
                  className="absolute inset-x-0 h-8 border-b-2 border-emerald-500 bg-gradient-to-b from-transparent to-emerald-400/30"
                />
              )}
            </div>
            <div className="mt-2 text-center text-xs text-slate-500">Final bill, page 2</div>
          </div>

          {/* The recommendation */}
          <div className="p-4">
            <div className="text-xs text-slate-500">Proposed amount</div>
            <motion.div className="font-mono text-2xl font-semibold tabular-nums text-slate-900">{shown}</motion.div>
            <div className="mt-3 space-y-1.5 text-xs">
              <div className="flex gap-2 text-slate-600">
                <span>Billed</span>
                <span className="ml-auto font-mono tabular-nums">{rupees(BILLED)}</span>
              </div>
              <motion.div {...appear(1.9)} className="flex gap-2 rounded bg-rose-50 px-1.5 py-1 ring-1 ring-rose-200">
                <span className="text-slate-900">
                  Room rent above the policy limit <span className="text-slate-500">· clause 4.1</span>
                </span>
                <span className="ml-auto font-mono tabular-nums text-rose-700">₹5,300.00</span>
              </motion.div>
              <motion.div {...appear(2.1)} className="flex gap-2 px-1.5">
                <span className="text-slate-900">
                  Optional item not covered <span className="text-slate-500">· clause 7.2</span>
                </span>
                <span className="ml-auto font-mono tabular-nums text-rose-700">₹1,250.00</span>
              </motion.div>
            </div>
            <div className="mt-3 space-y-1 border-t border-slate-100 pt-3 text-xs text-slate-700">
              {["Required documents", "Totals add up", "Cover tests", "No warnings"].map((check, index) => (
                <motion.div key={check} {...appear(2.5 + index * 0.15)} className="flex gap-2">
                  <span className="text-emerald-600">✓</span>
                  {check}
                </motion.div>
              ))}
            </div>
            <motion.div {...appear(3.3)} className="mt-4 flex overflow-hidden rounded border border-slate-300 text-center text-xs">
              <span className="flex-1 bg-slate-900 px-2 py-1.5 text-white">Approve an amount</span>
              <span className="flex-1 px-2 py-1.5 text-slate-700">Ask the hospital</span>
              <span className="flex-1 px-2 py-1.5 text-slate-700">Refer</span>
            </motion.div>
          </div>
        </div>
      </motion.div>
      <div className="mt-3 text-center text-xs text-slate-500">
        A picture of the case screen with made-up numbers. Click a deduction and the bill line lights up.
      </div>
    </div>
  );
}
