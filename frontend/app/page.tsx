import { EnterButton } from "@/components/HomeActions";
import { ThemeToggle } from "@/components/Theme";
import { CasePreview } from "@/components/home/CasePreview";
import { MotionRoot, Reveal, ScrollProgress, Stagger, StaggerItem } from "@/components/home/Motion";
import { PaperField } from "@/components/home/PaperField";
import { SectionNav } from "@/components/home/SectionNav";

// The public homepage: what the app is for and how it works. Nothing here is live data.

const SECTIONS: [id: string, label: string][] = [
  ["problem", "The problem"],
  ["how", "How it works"],
  ["lanes", "Three lanes"],
  ["trust", "Who decides"],
];

function Eyebrow({ children }: { children: React.ReactNode }) {
  return <div className="text-xs font-semibold uppercase tracking-widest text-emerald-700">{children}</div>;
}

function Heading({ children }: { children: React.ReactNode }) {
  return <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">{children}</h2>;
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
    <MotionRoot>
    <div className="bg-white text-base text-slate-700 dark:bg-(--page)">
      <header className="sticky top-0 z-20 border-b border-slate-200/70 bg-white/60 backdrop-blur-lg dark:bg-(--page)/60 backdrop-saturate-150">
        <div className="mx-auto flex max-w-6xl items-center gap-8 px-5 py-3">
          <a href="#top" className="text-lg font-semibold text-slate-900 hover:text-emerald-700">
            PreAuth Copilot
          </a>
          <SectionNav sections={SECTIONS} />
          <div className="ml-auto flex items-center gap-3">
            <span className="hidden rounded bg-amber-100 px-2 py-0.5 text-xs text-amber-900 sm:inline">Synthetic data</span>
            <ThemeToggle />
            <EnterButton />
          </div>
        </div>
        <ScrollProgress />
      </header>

      <main id="top">
        {/* Hero */}
        <section className="overflow-hidden border-b border-slate-200 bg-gradient-to-b from-slate-50 to-white dark:to-(--page)">
          <div className="mx-auto grid max-w-6xl items-center gap-12 px-5 py-16 lg:grid-cols-[6fr_7fr] lg:py-24">
            <Stagger className="relative z-10">
              <StaggerItem>
                <Eyebrow>For medical officers at health insurers and TPAs</Eyebrow>
              </StaggerItem>
              <StaggerItem>
              <h1 className="mt-3 text-4xl font-semibold leading-tight tracking-tight text-slate-900 sm:text-5xl">
                One hour to answer a cashless request.{" "}
                <span className="text-emerald-700">Spend it deciding, not reading.</span>
              </h1>
              </StaggerItem>
              <StaggerItem>
              <p className="mt-5 max-w-xl text-lg text-slate-600">
                PreAuth Copilot reads the hospital&apos;s documents, checks them against the policy and proposes an
                amount, with the evidence for every number. A person makes every decision.
              </p>
              </StaggerItem>
              <StaggerItem className="mt-8 flex flex-wrap items-center gap-4">
                <EnterButton large />
                <a href="#how" className="group rounded-md px-3 py-3 font-medium text-slate-700 hover:bg-slate-100 hover:text-slate-900">
                  See how it works{" "}
                  <span aria-hidden className="inline-block transition-transform duration-200 group-hover:translate-y-1">
                    ↓
                  </span>
                </a>
              </StaggerItem>
            </Stagger>
            <div className="relative">
              <PaperField />
              <div className="relative z-10">
                <CasePreview />
              </div>
            </div>
          </div>
        </section>

        {/* Problem */}
        <section id="problem" className="scroll-mt-16">
          <div className="mx-auto max-w-6xl px-5 py-20">
            <Reveal>
            <Eyebrow>The problem</Eyebrow>
            <Heading>A patient is waiting, and the answer is buried in paper.</Heading>
            <p className="mt-4 max-w-3xl text-lg text-slate-600">
              When an insured patient is admitted, the hospital asks the insurer to approve the cost so the patient
              does not pay up front. A medical officer has to read everything, check the policy and reply.
            </p>
            </Reveal>
            <Stagger className="mt-10 grid gap-5 md:grid-cols-3">
              {PAINS.map((pain) => (
                <StaggerItem key={pain.title} lift className="rounded-xl border border-slate-200 bg-slate-50 p-6 transition-shadow hover:shadow-lg">
                  <div className="text-3xl font-semibold tracking-tight text-slate-900">{pain.big}</div>
                  <div className="mt-3 font-semibold text-slate-900">{pain.title}</div>
                  <p className="mt-1 text-sm leading-relaxed text-slate-600">{pain.text}</p>
                </StaggerItem>
              ))}
            </Stagger>
            <p className="mt-4 text-xs text-slate-500">
              Deadlines from IRDAI&apos;s Master Circular on Health Insurance Business, 29 May 2024.
            </p>
          </div>
        </section>

        {/* How it works */}
        <section id="how" className="scroll-mt-16 border-y border-slate-200 bg-slate-50">
          <div className="mx-auto max-w-6xl px-5 py-20">
            <Reveal>
            <Eyebrow>How it works</Eyebrow>
            <Heading>The reading and the sums are done first.</Heading>
            <p className="mt-4 max-w-3xl text-lg text-slate-600">
              By the time the reviewer opens a case, the facts are laid out next to the document they came from.
            </p>
            </Reveal>
            <Stagger className="mt-10 grid gap-5 md:grid-cols-2 lg:grid-cols-4">
              {STEPS.map((step, index) => (
                <StaggerItem key={step.title} lift className="rounded-xl border border-slate-200 bg-white p-6 transition-shadow hover:shadow-lg">
                  <div className="flex h-8 w-8 items-center justify-center rounded-full bg-slate-900 font-mono text-sm font-semibold text-white">
                    {index + 1}
                  </div>
                  <div className="mt-4 font-semibold text-slate-900">{step.title}</div>
                  <p className="mt-1 text-sm leading-relaxed text-slate-600">{step.text}</p>
                </StaggerItem>
              ))}
            </Stagger>
            <Reveal className="mt-5 flex flex-wrap items-center gap-x-6 gap-y-3 rounded-xl border border-emerald-300 bg-emerald-50 p-6">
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
            </Reveal>
          </div>
        </section>

        {/* Lanes */}
        <section id="lanes" className="scroll-mt-16">
          <div className="mx-auto max-w-6xl px-5 py-20">
            <Reveal>
            <Eyebrow>Three lanes</Eyebrow>
            <Heading>Easy cases go fast. Hard cases get the time.</Heading>
            <p className="mt-4 max-w-3xl text-lg text-slate-600">
              Each request is sorted by how much attention it needs, and the inbox shows the most urgent deadline
              first. A lane is advice on where to look. It is never a decision.
            </p>
            </Reveal>
            <Stagger className="mt-10 grid gap-5 md:grid-cols-3">
              {LANES.map((lane) => (
                <StaggerItem key={lane.name} lift className="overflow-hidden rounded-xl border border-slate-200 bg-white transition-shadow hover:shadow-lg">
                  <div className={`h-1.5 ${lane.bar}`} />
                  <div className="p-6">
                    <span className={`inline-block rounded border px-2 py-0.5 text-xs font-semibold ${lane.chip}`}>
                      {lane.name}
                    </span>
                    <div className="mt-3 font-semibold text-slate-900">{lane.title}</div>
                    <p className="mt-1 text-sm leading-relaxed text-slate-600">{lane.text}</p>
                  </div>
                </StaggerItem>
              ))}
            </Stagger>
          </div>
        </section>

        {/* Trust */}
        <section id="trust" className="scroll-mt-16 bg-slate-900 text-slate-300 dark:bg-slate-100 dark:text-slate-700">
          <div className="mx-auto grid max-w-6xl gap-12 px-5 py-20 lg:grid-cols-[5fr_7fr]">
            <Reveal>
              <div className="text-xs font-semibold uppercase tracking-widest text-emerald-400 dark:text-emerald-600">Who decides</div>
              <h2 className="mt-2 text-3xl font-semibold tracking-tight text-white dark:text-slate-900 sm:text-4xl">
                The AI reads.
                <br />
                Plain code does the maths.
                <br />
                <span className="text-emerald-400 dark:text-emerald-600">A person decides.</span>
              </h2>
              <p className="mt-5 text-lg text-slate-400 dark:text-slate-600">
                The software never approves, refuses or sends anything. Its job is to make the reviewer&apos;s
                decision quicker and easier to check.
              </p>
            </Reveal>
            <Stagger className="divide-y divide-slate-700/70 dark:divide-slate-300">
              {PROMISES.map(([title, text]) => (
                <StaggerItem key={title} className="flex gap-4 py-4 first:pt-0 last:pb-0">
                  <span className="mt-0.5 text-emerald-400 dark:text-emerald-600">✓</span>
                  <div>
                    <div className="font-semibold text-white dark:text-slate-900">{title}</div>
                    <p className="mt-0.5 text-sm leading-relaxed text-slate-400 dark:text-slate-600">{text}</p>
                  </div>
                </StaggerItem>
              ))}
            </Stagger>
          </div>
        </section>

        {/* Closing */}
        <section>
          <Reveal className="mx-auto max-w-6xl px-5 py-20 text-center">
            <Heading>See it on sample cases.</Heading>
            <p className="mx-auto mt-4 max-w-2xl text-lg text-slate-600">
              Sign in as a medical officer, open a case from the inbox and click a deduction to see where it came
              from. Every patient, hospital and policy in the demo is made up.
            </p>
            <div className="mt-8">
              <EnterButton large />
            </div>
          </Reveal>
        </section>
      </main>

      <footer className="border-t border-slate-200 bg-slate-50">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-5 py-6 text-sm text-slate-500">
          <span className="font-semibold text-slate-700">PreAuth Copilot</span>
          <span>A demonstration project. All data is synthetic: no real patients, hospitals or insurers.</span>
        </div>
      </footer>
    </div>
    </MotionRoot>
  );
}
