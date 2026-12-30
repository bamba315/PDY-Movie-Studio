"use client";

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

import Workspace from "@/components/studio/Workspace";

function Production() {
  const id = useSearchParams().get("id");
  if (!id) return <p className="hint">No production selected.</p>;
  return <Workspace key={id} projectId={id} />;
}

export default function StudioPage() {
  return (
    <Suspense fallback={<p className="hint">Loading production…</p>}>
      <Production />
    </Suspense>
  );
}
