"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

interface Loaded<T> {
  path: string;
  data: T | null;
  error: string | null;
}

// Load a resource, and optionally keep it fresh while the tab is open.
export function useApi<T>(path: string | null, refreshMs?: number) {
  const [loaded, setLoaded] = useState<Loaded<T> | null>(null);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    if (!path) return;
    let active = true;
    const fetchNow = () =>
      api<T>(path).then(
        (data) => active && setLoaded({ path, data, error: null }),
        (e) =>
          active &&
          setLoaded((old) => ({
            path,
            data: old?.path === path ? old.data : null, // keep showing what we had
            error: e instanceof Error ? e.message : String(e),
          })),
      );
    void fetchNow();
    const timer = refreshMs ? window.setInterval(fetchNow, refreshMs) : undefined;
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [path, refreshMs, tick]);

  const reload = useCallback(() => setTick((n) => n + 1), []);
  const current = loaded?.path === path ? loaded : null;
  return { data: current?.data ?? null, error: current?.error ?? null, reload };
}

// The current time, ticking once a second, for countdowns.
export function useNow(): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  return now;
}
