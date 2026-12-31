"use client";

import {
  Box, Clapperboard, Download, FileText, FolderOpen, LayoutGrid, ListChecks,
  Maximize2, Minimize2, Music, Settings2, Users, type LucideIcon,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";

import { loadStudio, mediaUrl, request, type Studio } from "@/lib/api";
import { Audio } from "./audio";
import { Brand, Engine } from "./chrome";
import { buildCut, clipAt, timecode } from "./cut";
import { Inspector } from "./inspector";
import { Library } from "./library";
import { Assets, Characters, Jobs, Overview, Scenes, Screenplay, Storyboard } from "./panels";
import { Player } from "./player";
import { GenerateButton, StudioContext } from "./shared";
import { Timeline } from "./timeline";

const TABS = [
  ["Media", FolderOpen], ["Script", FileText], ["Scenes", Clapperboard], ["Cast", Users], ["Assets", Box],
  ["Board", LayoutGrid], ["Audio", Music], ["Jobs", ListChecks], ["Project", Settings2],
] as const satisfies readonly (readonly [string, LucideIcon])[];
type Tab = (typeof TABS)[number][0];

export default function Workspace({ projectId }: { projectId: string }) {
  const [data, setData] = useState<Omit<Studio, "voices" | "voicesLoading"> | null>(null);
  // Remounts the editor when the story writer delivers a new screenplay.
  const [scriptVersion, setScriptVersion] = useState(0);
  const [voices, setVoices] = useState<string[] | null>(null);
  const [screenplay, setScreenplay] = useState("");
  const [tab, setTab] = useState<Tab>("Media");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [wide, setWide] = useState(false);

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

  const studio = useMemo(
    () => data && { ...data, voices: voices ?? [], voicesLoading: voices === null },
    [data, voices],
  );
  const cut = useMemo(() => studio && buildCut(studio), [studio]);
  const total = cut?.total ?? 0;
  const position = Math.min(time, total);

  // The playhead advances with the clock while playing.
  useEffect(() => {
    if (!playing) return;
    let last = performance.now();
    const timer = setInterval(() => {
      const now = performance.now();
      const passed = (now - last) / 1000;
      last = now;
      setTime((value) => {
        if (value + passed < total) return value + passed;
        setPlaying(false);
        return total;
      });
    }, 100);
    return () => clearInterval(timer);
  }, [playing, total]);

  const seek = (value: number) => setTime(Math.max(0, Math.min(value, total)));
  const active = data?.jobs.filter((j) => j.status === "queued" || j.status === "running").length ?? 0;
  const story = data?.jobs.find((j) => j.type === "story");
  const film = data?.media.filter((m) => m.owner_type === "project" && m.kind === "video").at(-1);
  // The script and project forms need room, so they can take the preview's space.
  const expanded = wide || tab === "Script";

  if (!studio || !cut) {
    return (
      <main className="editor loading">
        <header className="appbar"><Brand /><Engine /></header>
        {error ? <div className="message error-message">{error}</div> : <p className="hint">Loading production…</p>}
      </main>
    );
  }

  return (
    <StudioContext value={{ data: studio, act }}>
      <main className={`editor ${expanded ? "expanded" : ""}`}>
        <header className="appbar">
          <Brand />
          <h1>{studio.project.title}</h1>
          <span className="timecode" title="Planned runtime">{timecode(total)}</span>
          <Engine />
          {film && (
            <a className="refresh-button" href={mediaUrl(projectId, film.id)} target="_blank" rel="noreferrer">
              <Download size={15} /> Latest film
            </a>
          )}
          <GenerateButton type="assemble_film" targetId={projectId} label="Export film" params={{ allow_missing: true, width: 1920, height: 1080 }} />
        </header>

        <div className="toast" aria-live="polite">
          {error && <div className="message error-message">{error}</div>}
          {notice && <div className="message success-message">{notice}</div>}
          {story && story.status !== "succeeded" && story.status !== "cancelled" && (
            <div className={`message ${story.status === "failed" ? "error-message" : ""}`} role="status">
              {story.status === "failed"
                ? `The story could not be written: ${story.error} (retry it from Jobs)`
                : `Writing your production: ${story.status} ${Math.round(story.progress * 100)}%`}
            </div>
          )}
        </div>

        <section className="browser">
          <nav className="tooltabs" aria-label="Tools">
            {TABS.map(([name, Icon]) => (
              <button key={name} className={name === tab ? "active" : ""} aria-current={name === tab} onClick={() => {
                setTab(name);
                setError("");
                setNotice("");
              }}>
                <Icon size={19} />
                {name}
                {name === "Jobs" && active > 0 && <span className="badge">{active}</span>}
              </button>
            ))}
            <button className="widen" aria-pressed={expanded} disabled={tab === "Script"} onClick={() => setWide(!wide)}>
              {expanded ? <Minimize2 size={19} /> : <Maximize2 size={19} />}
              {expanded ? "Narrow" : "Widen"}
            </button>
          </nav>
          <div className="panel">
            {tab === "Media" && <Library />}
            {/* Kept mounted so unsaved screenplay text survives switching tabs. */}
            <div hidden={tab !== "Script"}><Screenplay key={scriptVersion} initial={screenplay} /></div>
            {tab === "Scenes" && <Scenes />}
            {tab === "Cast" && <Characters />}
            {tab === "Assets" && <Assets />}
            {tab === "Board" && <Storyboard />}
            {tab === "Audio" && <Audio />}
            {tab === "Jobs" && <Jobs />}
            {tab === "Project" && <Overview />}
          </div>
        </section>

        <Player cut={cut} time={position} playing={playing} seek={seek} setPlaying={setPlaying} />
        <Inspector clip={clipAt(cut, position)} />
        <Timeline cut={cut} time={position} seek={seek} />
      </main>
    </StudioContext>
  );
}
