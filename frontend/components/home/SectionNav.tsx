"use client";

import { motion } from "motion/react";
import { useEffect, useState } from "react";

// The homepage's section links. The link for the section being read is underlined, and
// the underline slides along as the page scrolls.
export function SectionNav({ sections }: { sections: [id: string, label: string][] }) {
  const [current, setCurrent] = useState<string | null>(null);

  useEffect(() => {
    // A section counts as "being read" while it crosses a line just above mid-screen.
    const watcher = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) setCurrent(entry.target.id);
          else setCurrent((id) => (id === entry.target.id ? null : id));
        }
      },
      { rootMargin: "-40% 0px -59% 0px" },
    );
    for (const [id] of sections) {
      const el = document.getElementById(id);
      if (el) watcher.observe(el);
    }
    return () => watcher.disconnect();
  }, [sections]);

  return (
    <nav className="hidden gap-1 text-sm md:flex">
      {sections.map(([id, label]) => (
        <a
          key={id}
          href={`#${id}`}
          aria-current={current === id ? "true" : undefined}
          className={`relative rounded-md px-3 py-1.5 hover:bg-slate-100 hover:text-slate-900 ${
            current === id ? "text-slate-900" : "text-slate-600"
          }`}
        >
          {label}
          {current === id && (
            <motion.span
              layoutId="section-underline"
              className="absolute inset-x-3 -bottom-0.5 h-0.5 rounded bg-emerald-600"
              transition={{ type: "spring", stiffness: 380, damping: 32 }}
            />
          )}
        </a>
      ))}
    </nav>
  );
}
