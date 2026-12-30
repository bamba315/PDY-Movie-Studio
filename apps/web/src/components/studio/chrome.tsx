"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { request } from "@/lib/api";

export function Brand() {
  return (
    <Link href="/" className="brand">
      <span className="brand-mark" aria-hidden="true" />
      PDY <em>Movie Studio</em>
    </Link>
  );
}

/** Live state of the generation engine, checked every ten seconds. */
export function Engine() {
  const [online, setOnline] = useState<boolean | null>(null);

  useEffect(() => {
    const check = () =>
      request<{ connected?: boolean }>("/engines/comfyui/status")
        .then((status) => setOnline(Boolean(status.connected)))
        .catch(() => setOnline(false));
    void check();
    const timer = setInterval(check, 10000);
    return () => clearInterval(timer);
  }, []);

  const state = online === null ? "checking" : online ? "online" : "offline";
  return (
    <span className={`engine ${state}`}>
      {online === null ? "Checking engine" : online ? "ComfyUI ready" : "ComfyUI offline"}
    </span>
  );
}
