"use client";

import Link from "next/link";
import { STAFF } from "@/lib/api";
import { useUser } from "./Shell";

// The homepage button: sign in, or go straight to work when already signed in.
export function EnterButton({ large, dark }: { large?: boolean; dark?: boolean }) {
  const user = useUser();
  const [href, text] = !user
    ? ["/login", "Sign in to the demo"]
    : STAFF.includes(user.role)
      ? ["/inbox", "Open the inbox"]
      : ["/upload", "New request"];
  const size = large ? "px-5 py-3 text-base" : "px-3.5 py-2 text-sm";
  const colour = dark ? "bg-white text-slate-900 hover:bg-slate-100" : "bg-slate-900 text-white hover:bg-slate-700";
  return (
    <Link
      href={href}
      className={`group inline-block rounded-md font-medium shadow-sm hover:-translate-y-0.5 hover:shadow-lg hover:shadow-slate-400/40 active:translate-y-0 active:shadow-sm ${size} ${colour}`}
    >
      {text}{" "}
      <span aria-hidden className="inline-block transition-transform duration-200 group-hover:translate-x-1">
        →
      </span>
    </Link>
  );
}
