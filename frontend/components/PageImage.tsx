"use client";

import { useEffect, useRef, useState } from "react";
import { apiBlob, type Box } from "@/lib/api";

export interface Highlight {
  box: Box;
  tone: "value" | "deduction";
}

// One page of a document with evidence boxes drawn over it. The boxes are in the pixel
// space of the image the backend rendered, so they are placed as a share of its size.
export function PageImage({ documentId, page, highlights }: { documentId: string; page: number; highlights: Highlight[] }) {
  const [image, setImage] = useState<{ key: string; url: string; width: number; height: number } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const key = `${documentId}/${page}`;
  const first = useRef<HTMLDivElement | null>(null);
  const ready = image?.key === key;
  const target = highlights[0]?.box.join(",");

  // Bring the evidence into view when it changes.
  useEffect(() => {
    if (ready && target) first.current?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [ready, target]);

  useEffect(() => {
    let url: string | null = null;
    let cancelled = false;
    apiBlob(`/documents/${documentId}/pages/${page}`)
      .then(async (blob) => {
        const bitmap = await createImageBitmap(blob);
        if (cancelled) return;
        url = URL.createObjectURL(blob);
        setImage({ key: `${documentId}/${page}`, url, width: bitmap.width, height: bitmap.height });
        setError(null);
      })
      .catch((e) => !cancelled && setError(e instanceof Error ? e.message : String(e)));
    return () => {
      cancelled = true;
      if (url) URL.revokeObjectURL(url);
    };
  }, [documentId, page]);

  if (error) return <div className="p-6 text-rose-700">This page cannot be shown: {error}</div>;
  if (!image || image.key !== key) return <div className="p-6 text-slate-400">Loading page…</div>;
  return (
    <div className="relative">
      {/* eslint-disable-next-line @next/next/no-img-element -- a private blob, not an optimisable asset */}
      <img src={image.url} alt={`Page ${page}`} className="block w-full" />
      {highlights.map((h, index) => {
        const [x1, y1, x2, y2] = h.box;
        const pad = 6;
        return (
          <div
            key={index}
            ref={index === 0 ? first : undefined}
            className={`pointer-events-none absolute rounded-sm border-2 ${
              h.tone === "deduction" ? "border-rose-500 bg-rose-400/20" : "border-sky-500 bg-sky-400/20"
            }`}
            style={{
              left: `${((x1 - pad) / image.width) * 100}%`,
              top: `${((y1 - pad) / image.height) * 100}%`,
              width: `${((x2 - x1 + 2 * pad) / image.width) * 100}%`,
              height: `${((y2 - y1 + 2 * pad) / image.height) * 100}%`,
            }}
          />
        );
      })}
    </div>
  );
}
