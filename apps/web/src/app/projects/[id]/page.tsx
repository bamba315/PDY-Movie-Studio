import { Suspense } from "react";

import Workspace from "@/components/studio/Workspace";

async function Production({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <Workspace key={id} projectId={id} />;
}

export default function ProductionPage({ params }: { params: Promise<{ id: string }> }) {
  return (
    <Suspense fallback={<p className="studio">Loading production…</p>}>
      <Production params={params} />
    </Suspense>
  );
}
