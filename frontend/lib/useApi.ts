"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";

interface Loaded<T> {
  path: string;
  data: T | null;
  error: string | null;
}

type Refresh<T> = number | ((data: T | null) => number);

// Load a resource, and optionally keep it fresh while the tab is open. The wait between
// refreshes can depend on what came back, e.g. faster while something is in progress.
export function useApi<T>(path: string | null, refreshMs?: Refresh<T>) {
  const [loaded, setLoaded] = useState<Loaded<T> | null>(null);
  const [tick, setTick] = useState(0);
  const refresh = useRef(refreshMs);
  useEffect(() => {
    refresh.current = refreshMs;
  });

  useEffect(() => {
    if (!path) return;
    let active = true;
    let timer: number | undefined;
    const again = (data: T | null) => {
      const wait = typeof refresh.current === "function" ? refresh.current(data) : refresh.current;
      if (active && wait) timer = window.setTimeout(fetchNow, wait);
    };
    const fetchNow = () =>
      api<T>(path).then(
        (data) => {
          if (!active) return;
          setLoaded({ path, data, error: null });
          again(data);
        },
        (e) => {
          if (!active) return;
          setLoaded((old) => ({
            path,
            data: old?.path === path ? old.data : null, // keep showing what we had
            error: e instanceof Error ? e.message : String(e),
          }));
          again(null);
        },
      );
    void fetchNow();
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [path, tick]);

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
