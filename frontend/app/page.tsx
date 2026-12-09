import { EnterButton } from "@/components/HomeActions";

// The public homepage: what the app is for and how it works. Nothing here is live data.

const SECTIONS = [
  ["#problem", "The problem"],
  ["#how", "How it works"],
  ["#lanes", "Three lanes"],
  ["#trust", "Who decides"],
];

function Eyebrow({ children }: { children: React.ReactNode }) {
  return <div className="text-xs font-semibold uppercase tracking-widest text-emerald-700">{children}</div>;
}

function Heading({ children }: { children: React.ReactNode }) {
  return <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">{children}</h2>;
}

// A small picture of the case screen, built from the same pieces the real screen uses.
function CasePreview() {
  return (
    <div aria-hidden className="relative">
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl shadow-slate-300/50">
        <div className="flex items-center gap-3 border-b border-slate-200 px-4 py-3">
          <div>
            <div className="font-mono text-xs text-slate-500">CASE-0142 · Discharge</div>
            <div className="text-base font-semibold text-slate-900">Sample patient</div>
          </div>
          <span className="ml-auto rounded border border-amber-300 bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-900">
            AMBER
          </span>
          <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs tabular-nums text-slate-800">2h 41m</span>
        </div>

        <div className="grid grid-cols-[5fr_6fr]">
          {/* The page, with the evidence marked */}
          <div className="border-r border-slate-200 bg-slate-200 p-3">
            <div className="rounded-sm bg-white p-3 shadow">
              <div className="h-2 w-2/3 rounded bg-slate-300" />
              <div className="mt-1.5 h-1.5 w-1/3 rounded bg-slate-200" />
              <div className="mt-4 space-y-2">
                {[0, 1, 2, 3, 4, 5].map((row) => (
                  <div
                    key={row}
                    className={`flex items-center gap-2 rounded-sm px-1 py-1 ${
                      row === 3 ? "border-2 border-rose-500 bg-rose-400/20" : "border-2 border-transparent"
                    }`}
                  >
                    <div className="h-1.5 flex-1 rounded bg-slate-200" />
                    <div className="h-1.5 w-8 rounded bg-slate-300" />
                  </div>
                ))}
              </div>
              <div className="mt-3 flex justify-end">
                <div className="h-2 w-14 rounded bg-slate-400" />
              </div>
            </div>
            <div className="mt-2 text-center text-xs text-slate-500">Final bill, page 2</div>
          </div>

          {/* The recommendation */}
          <div className="p-4">
            <div className="text-xs text-slate-500">Proposed amount</div>
            <div className="font-mono text-2xl font-semibold tabular-nums text-slate-900">₹1,08,450.00</div>
            <div className="mt-3 space-y-1.5 text-xs">
              <div className="flex gap-2 text-slate-600">
                <span>Billed</span>
                <span className="ml-auto font-mono tabular-nums">₹1,15,000.00</span>
              </div>
              <div className="flex gap-2 rounded bg-rose-50 px-1.5 py-1 ring-1 ring-rose-200">
                <span className="text-slate-900">
                  Room rent above the policy limit <span className="text-slate-500">· clause 4.1</span>
                </span>
                <span className="ml-auto font-mono tabular-nums text-rose-700">₹5,300.00</span>
              </div>
              <div className="flex gap-2 px-1.5">
                <span className="text-slate-900">
                  Optional item not covered <span className="text-slate-500">· clause 7.2</span>
                </span>
                <span className="ml-auto font-mono tabular-nums text-rose-700">₹1,250.00</span>
              </div>
            </div>
            <div className="mt-3 space-y-1 border-t border-slate-100 pt-3 text-xs text-slate-700">
              {["Required documents", "Totals add up", "Cover tests", "No warnings"].map((check) => (
                <div key={check} className="flex gap-2">
                  <span className="text-emerald-600">✓</span>
                  {check}
                </div>
              ))}
            </div>
            <div className="mt-4 flex overflow-hidden rounded border border-slate-300 text-center text-xs">
              <span className="flex-1 bg-slate-900 px-2 py-1.5 text-white">Approve an amount</span>
              <span className="flex-1 px-2 py-1.5 text-slate-700">Ask the hospital</span>
              <span className="flex-1 px-2 py-1.5 text-slate-700">Refer</span>
            </div>
          </div>
        </div>
      </div>
      <div className="mt-3 text-center text-xs text-slate-500">
        A picture of the case screen with made-up numbers. Click a deduction and the bill line lights up.
      </div>
    </div>
  );
}

const PAINS = [
  {
    big: "1 hour",
    title: "The clock is short",
    text: "The regulator asks for a decision on a cashless request within one hour, and the final go-ahead within three hours of the discharge request.",
  },
  {
    big: "Many pages",
    title: "The reading is heavy",
    text: "Each request is a bundle of forms, doctor's notes, test reports and bills. Many are scanned or photographed. All of it is checked against a long policy document.",
  },
  {
    big: "Both ways",
    title: "Mistakes cost money",
    text: "Paying for what the policy leaves out is money lost. Refusing what it covers hurts a patient. One misread digit changes the amount.",
  },
];

const STEPS = [
  {
    title: "Reads every page twice",
    text: "An AI model and a second, separate reader both read each page. A value is trusted only when both found the same text in the same place. Anything else is marked for a person to check.",
  },
  {
    title: "Looks up the member",
    text: "Cover dates, declared conditions and the amount already used come from the insurer's own records. They are never taken from the hospital's form.",
  },
  {
    title: "Runs four checks",
    text: "Documents and totals. Eligibility. Warnings. Deductions. These are ordinary rules written in code, so the same case always gets the same answer.",
  },
  {
    title: "Proposes, with proof",
    text: "The case goes into a green, amber or red lane with a proposed amount and a draft reply. Every deduction shows its policy clause and the bill line it came from.",
  },
];

const LANES = [
  {
    name: "GREEN",
    chip: "border-emerald-300 bg-emerald-100 text-emerald-900",
    bar: "bg-emerald-500",
    title: "All checks clear",
    text: "Nothing was flagged. The reviewer looks it over and approves the proposed amount.",
  },
  {
    name: "AMBER",
    chip: "border-amber-300 bg-amber-100 text-amber-900",
    bar: "bg-amber-500",
    title: "Standard deductions",
    text: "Covered, with the usual cuts such as room rent above the limit. Each cut is listed with its clause for a quick review.",
  },
  {
    name: "RED",
    chip: "border-rose-300 bg-rose-100 text-rose-900",
    bar: "bg-rose-500",
    title: "Needs a careful look",
    text: "A value could not be confirmed, a waiting period applies, or something does not fit. The screen says exactly what to check.",
  },
];

const PROMISES = [
  ["Every number points to the page", "Click a value, a bill line or a deduction and the place it was read from is boxed on the document."],
  ["No guessing when unsure", "If a needed value is not confirmed, no amount is proposed. The reviewer confirms or fixes it and the checks run again."],
  ["There is no refuse button", "A reviewer can approve an amount, ask the hospital, or refer the case to claims review. A refusal is never made here."],
  ["Policy terms are confirmed by a person", "A policy is used for checks only after a supervisor has compared its terms with the policy wording."],
  ["Everything is recorded", "Each upload, correction and decision goes into the case history, in order."],
];

export default function HomePage() {
  return (
    <div className="bg-white text-base text-slate-700">
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center gap-8 px-5 py-3">
          <a href="#top" className="text-lg font-semibold text-slate-900">
            PreAuth Copilot
          </a>
          <nav className="hidden gap-6 text-sm text-slate-600 md:flex">
            {SECTIONS.map(([href, label]) => (
              <a key={href} href={href} className="hover:text-slate-900">
                {label}
              </a>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-3">
            <span className="hidden rounded bg-amber-100 px-2 py-0.5 text-xs text-amber-900 sm:inline">Synthetic data</span>
            <EnterButton />
          </div>
        </div>
      </header>

      <main id="top">
        {/* Hero */}
        <section className="border-b border-slate-200 bg-gradient-to-b from-slate-50 to-white">
          <div className="mx-auto grid max-w-6xl items-center gap-12 px-5 py-16 lg:grid-cols-[6fr_7fr] lg:py-24">
            <div>
              <Eyebrow>For medical officers at health insurers and TPAs</Eyebrow>
              <h1 className="mt-3 text-4xl font-semibold leading-tight tracking-tight text-slate-900 sm:text-5xl">
                One hour to answer a cashless request.{" "}
                <span className="text-emerald-700">Spend it deciding, not reading.</span>
              </h1>
              <p className="mt-5 max-w-xl text-lg text-slate-600">
                PreAuth Copilot reads the hospital&apos;s documents, checks them against the policy and proposes an
                amount, with the evidence for every number. A person makes every decision.
              </p>
              <div className="mt-8 flex flex-wrap items-center gap-4">
                <EnterButton large />
                <a href="#how" className="font-medium text-slate-700 underline-offset-4 hover:underline">
                  See how it works
                </a>
              </div>
            </div>
            <CasePreview />
          </div>
        </section>

        {/* Problem */}
        <section id="problem" className="scroll-mt-16">
          <div className="mx-auto max-w-6xl px-5 py-20">
            <Eyebrow>The problem</Eyebrow>
            <Heading>A patient is waiting, and the answer is buried in paper.</Heading>
            <p className="mt-4 max-w-3xl text-lg text-slate-600">
              When an insured patient is admitted, the hospital asks the insurer to approve the cost so the patient
              does not pay up front. A medical officer has to read everything, check the policy and reply.
            </p>
            <div className="mt-10 grid gap-5 md:grid-cols-3">
              {PAINS.map((pain) => (
                <div key={pain.title} className="rounded-xl border border-slate-200 bg-slate-50 p-6">
                  <div className="text-3xl font-semibold tracking-tight text-slate-900">{pain.big}</div>
                  <div className="mt-3 font-semibold text-slate-900">{pain.title}</div>
                  <p className="mt-1 text-sm leading-relaxed text-slate-600">{pain.text}</p>
                </div>
              ))}
            </div>
            <p className="mt-4 text-xs text-slate-500">
              Deadlines from IRDAI&apos;s Master Circular on Health Insurance Business, 29 May 2024.
            </p>
          </div>
        </section>

        {/* How it works */}
        <section id="how" className="scroll-mt-16 border-y border-slate-200 bg-slate-50">
          <div className="mx-auto max-w-6xl px-5 py-20">
            <Eyebrow>How it works</Eyebrow>
            <Heading>The reading and the sums are done first.</Heading>
            <p className="mt-4 max-w-3xl text-lg text-slate-600">
              By the time the reviewer opens a case, the facts are laid out next to the document they came from.
            </p>
            <ol className="mt-10 grid gap-5 md:grid-cols-2 lg:grid-cols-4">
              {STEPS.map((step, index) => (
                <li key={step.title} className="rounded-xl border border-slate-200 bg-white p-6">
                  <div className="flex h-8 w-8 items-center justify-center rounded-full bg-slate-900 font-mono text-sm font-semibold text-white">
                    {index + 1}
                  </div>
                  <div className="mt-4 font-semibold text-slate-900">{step.title}</div>
                  <p className="mt-1 text-sm leading-relaxed text-slate-600">{step.text}</p>
                </li>
              ))}
            </ol>
            <div className="mt-5 flex flex-wrap items-center gap-x-6 gap-y-3 rounded-xl border border-emerald-300 bg-emerald-50 p-6">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-emerald-700 font-mono text-sm font-semibold text-white">
                5
              </div>
              <div className="min-w-0 flex-1 basis-80">
                <div className="font-semibold text-emerald-950">Then a person decides</div>
                <p className="mt-1 text-sm leading-relaxed text-emerald-900">
                  The medical officer checks the evidence, corrects anything that was misread, and then approves an
                  amount, asks the hospital a question, or refers the case to claims review.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* Lanes */}
        <section id="lanes" className="scroll-mt-16">
          <div className="mx-auto max-w-6xl px-5 py-20">
            <Eyebrow>Three lanes</Eyebrow>
            <Heading>Easy cases go fast. Hard cases get the time.</Heading>
            <p className="mt-4 max-w-3xl text-lg text-slate-600">
              Each request is sorted by how much attention it needs, and the inbox shows the most urgent deadline
              first. A lane is advice on where to look. It is never a decision.
            </p>
            <div className="mt-10 grid gap-5 md:grid-cols-3">
              {LANES.map((lane) => (
                <div key={lane.name} className="overflow-hidden rounded-xl border border-slate-200 bg-white">
                  <div className={`h-1.5 ${lane.bar}`} />
                  <div className="p-6">
                    <span className={`inline-block rounded border px-2 py-0.5 text-xs font-semibold ${lane.chip}`}>
                      {lane.name}
                    </span>
                    <div className="mt-3 font-semibold text-slate-900">{lane.title}</div>
                    <p className="mt-1 text-sm leading-relaxed text-slate-600">{lane.text}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Trust */}
        <section id="trust" className="scroll-mt-16 bg-slate-900 text-slate-300">
          <div className="mx-auto grid max-w-6xl gap-12 px-5 py-20 lg:grid-cols-[5fr_7fr]">
            <div>
              <div className="text-xs font-semibold uppercase tracking-widest text-emerald-400">Who decides</div>
              <h2 className="mt-2 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                The AI reads.
                <br />
                Plain code does the maths.
                <br />
                <span className="text-emerald-400">A person decides.</span>
              </h2>
              <p className="mt-5 text-lg text-slate-400">
                The software never approves, refuses or sends anything. Its job is to make the reviewer&apos;s
                decision quicker and easier to check.
              </p>
            </div>
            <ul className="divide-y divide-slate-700/70">
              {PROMISES.map(([title, text]) => (
                <li key={title} className="flex gap-4 py-4 first:pt-0 last:pb-0">
                  <span className="mt-0.5 text-emerald-400">✓</span>
                  <div>
                    <div className="font-semibold text-white">{title}</div>
                    <p className="mt-0.5 text-sm leading-relaxed text-slate-400">{text}</p>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        </section>

        {/* Closing */}
        <section>
          <div className="mx-auto max-w-6xl px-5 py-20 text-center">
            <Heading>See it on sample cases.</Heading>
            <p className="mx-auto mt-4 max-w-2xl text-lg text-slate-600">
              Sign in as a medical officer, open a case from the inbox and click a deduction to see where it came
              from. Every patient, hospital and policy in the demo is made up.
            </p>
            <div className="mt-8">
              <EnterButton large />
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-slate-200 bg-slate-50">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-5 py-6 text-sm text-slate-500">
          <span className="font-semibold text-slate-700">PreAuth Copilot</span>
          <span>A demonstration project. All data is synthetic: no real patients, hospitals or insurers.</span>
        </div>
      </footer>
    </div>
  );
}
