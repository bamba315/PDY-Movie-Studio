"use client";

import { useCallback, useEffect, useState } from "react";

import { loadStudio, request, type Studio } from "@/lib/api";
import { Audio } from "./audio";
import { Brand, Engine } from "./chrome";
import { Assets, Characters, Jobs, Overview, Scenes, Screenplay, Storyboard } from "./panels";
import { StudioContext } from "./shared";
import { Timeline } from "./timeline";

const TABS = ["Overview", "Screenplay", "Scenes and shots", "Characters", "Assets", "Storyboard", "Audio", "Jobs"] as const;
type Tab = (typeof TABS)[number];

export default function Workspace({ projectId }: { projectId: string }) {
  const [data, setData] = useState<Omit<Studio, "voices" | "voicesLoading"> | null>(null);
  // Remounts the editor when the story writer delivers a new screenplay.
  const [scriptVersion, setScriptVersion] = useState(0);
  const [voices, setVoices] = useState<string[] | null>(null);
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

  const written = data?.jobs.some((j) => j.type === "story" && j.status === "succeeded");
  useEffect(() => {
    if (!written) return;
    request<{ content: string }>(`/projects/${projectId}/screenplay`)
      .then((script) => {
        setScreenplay(script.content);
        setScriptVersion((version) => version + 1);
      })
      .catch(report);
  }, [written, projectId]);

  useEffect(() => {
    request<string[]>("/voices").then(setVoices).catch(() => setVoices([]));
  }, []);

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

  const counts: Partial<Record<Tab, number>> = data ? {
    "Scenes and shots": data.shots.length,
    Characters: data.characters.length,
    Assets: data.assets.length,
    Storyboard: data.panels.length,
    Audio: data.cues.length,
    Jobs: data.jobs.filter((j) => j.status === "queued" || j.status === "running").length,
  } : {};
  const seconds = data?.progress.planned_seconds ?? 0;
  const runtime = [seconds / 3600, (seconds / 60) % 60, seconds % 60]
    .map((part) => String(Math.floor(part)).padStart(2, "0"))
    .join(":");

  return (
    <main className="studio">
      <header className="appbar">
        <Brand />
        <h1>{data?.project.title ?? "Production"}</h1>
        <span className="timecode" title="Planned runtime">{runtime}</span>
        <Engine />
      </header>

      <nav className="rail" aria-label="Production stages">
        {TABS.map((name) => (
          <button key={name} className={name === tab ? "active" : ""} aria-current={name === tab} onClick={() => {
            setTab(name);
            setError("");
            setNotice("");
          }}>
            {name}
            {counts[name] ? <span>{counts[name]}</span> : null}
          </button>
        ))}
      </nav>

      <div className="stage">
        <div className="toast" aria-live="polite">
          {error && <div className="message error-message">{error}</div>}
          {notice && <div className="message success-message">{notice}</div>}
        </div>

        {data ? (
          <StudioContext value={{ data: { ...data, voices: voices ?? [], voicesLoading: voices === null }, act }}>
            <h2 className="stage-title">{tab}</h2>
            {tab === "Overview" && (
              <>
                <Timeline onOpen={() => setTab("Scenes and shots")} />
                <Overview />
              </>
            )}
            {/* Kept mounted so unsaved screenplay text survives switching tabs. */}
            <div hidden={tab !== "Screenplay"}><Screenplay key={scriptVersion} initial={screenplay} /></div>
            {tab === "Scenes and shots" && <Scenes />}
            {tab === "Characters" && <Characters />}
            {tab === "Assets" && <Assets />}
            {tab === "Storyboard" && <Storyboard />}
            {tab === "Audio" && <Audio />}
            {tab === "Jobs" && <Jobs />}
          </StudioContext>
        ) : (
          !error && <p className="hint">Loading production…</p>
        )}
      </div>
    </main>
  );
}
