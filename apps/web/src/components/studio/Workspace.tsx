"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { loadStudio, request, type Studio } from "@/lib/api";
import { Audio } from "./audio";
import { Assets, Characters, Jobs, Overview, Scenes, Screenplay, Storyboard } from "./panels";
import { StudioContext } from "./shared";

const TABS = ["Overview", "Screenplay", "Scenes and shots", "Characters", "Assets", "Storyboard", "Audio", "Jobs"] as const;
type Tab = (typeof TABS)[number];

export default function Workspace({ projectId }: { projectId: string }) {
  const [data, setData] = useState<Studio | null>(null);
  const [screenplay, setScreenplay] = useState("");
  const [tab, setTab] = useState<Tab>("Overview");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const reload = useCallback(async () => {
    setData(await loadStudio(projectId));
  }, [projectId]);

  const report = (reason: unknown) =>
    setError(reason instanceof Error ? reason.message : "Something went wrong.");

  useEffect(() => {
    Promise.all([loadStudio(projectId), request<{ content: string }>(`/projects/${projectId}/screenplay`)])
      .then(([studio, script]) => {
        setData(studio);
        setScreenplay(script.content);
      })
      .catch(report);
  }, [projectId]);

  const working = data?.jobs.some((j) => j.status === "queued" || j.status === "running");
  useEffect(() => {
    if (!working) return;
    const timer = setInterval(() => void reload().catch(report), 3000);
    return () => clearInterval(timer);
  }, [working, reload]);

  async function act(work: () => Promise<unknown>, done = "") {
    setError("");
    setNotice("");
    try {
      await work();
      await reload();
      setNotice(done);
      return true;
    } catch (reason) {
      report(reason);
      return false;
    }
  }

  return (
    <main className="studio">
      <Link href="/" className="text-button">← All productions</Link>
      <h1>{data?.project.title ?? "Production"}</h1>
      <nav className="tabs">
        {TABS.map((name) => (
          <button key={name} className={name === tab ? "active" : ""} aria-current={name === tab} onClick={() => {
            setTab(name);
            setError("");
            setNotice("");
          }}>{name}</button>
        ))}
      </nav>
      <div className="toast" aria-live="polite">
        {error && <div className="message error-message">{error}</div>}
        {notice && <div className="message success-message">{notice}</div>}
      </div>

      {data ? (
        <StudioContext value={{ data, act }}>
          {tab === "Overview" && <Overview />}
          {/* Kept mounted so unsaved screenplay text survives switching tabs. */}
          <div hidden={tab !== "Screenplay"}><Screenplay initial={screenplay} /></div>
          {tab === "Scenes and shots" && <Scenes />}
          {tab === "Characters" && <Characters />}
          {tab === "Assets" && <Assets />}
          {tab === "Storyboard" && <Storyboard />}
          {tab === "Audio" && <Audio />}
          {tab === "Jobs" && <Jobs />}
        </StudioContext>
      ) : (
        !error && <p>Loading production…</p>
      )}
    </main>
  );
}
