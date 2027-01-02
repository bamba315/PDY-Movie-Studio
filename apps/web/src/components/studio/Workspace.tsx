"use client";

import {
  Box, Clapperboard, Download, FileText, FolderOpen, LayoutGrid, ListChecks,
  Maximize2, Minimize2, Music, Settings2, Undo2, Users, type LucideIcon,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { loadStudio, mediaUrl, request, send, type Media, type Studio } from "@/lib/api";
import { Audio } from "./audio";
import { Brand, Engine } from "./chrome";
import { buildCut, clipAt, FPS, framecode, type Clip } from "./cut";
import { Guide } from "./guide";
import { Inspector } from "./inspector";
import { Library } from "./library";
import { Source } from "./monitor";
import { Assets, Characters, Jobs, Overview, Scenes, Screenplay, Storyboard } from "./panels";
import { Player } from "./player";
import { GenerateButton, StudioContext } from "./shared";
import { Timeline, type Mix } from "./timeline";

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
  const [source, setSource] = useState<Media>();
  const [mix, setMix] = useState<Mix>({ muted: [], solo: [] });
  const [guide, setGuide] = useState(false);
  // Height of the timeline window; drag the bar above it to resize.
  const [height, setHeight] = useState(330);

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

  // Timeline edits, newest last, each with the request that reverses it.
  const history = useRef<{ label: string; undo: () => Promise<unknown> }[]>([]);
  const [undoable, setUndoable] = useState(0);
  const editing = useRef(false);

  // One edit at a time, so a second one never starts from a stale timeline.
  async function edit(work: () => Promise<boolean>) {
    if (editing.current) return;
    editing.current = true;
    await work();
    setUndoable(history.current.length);
    editing.current = false;
  }

  const change = (label: string, apply: () => Promise<unknown>, undo: () => Promise<unknown>, done = label) =>
    edit(async () => {
      const ok = await act(apply, done);
      if (ok) history.current.push({ label, undo });
      return ok;
    });

  const undo = () =>
    edit(async () => {
      const last = history.current.pop();
      return last ? act(last.undo, `Undone: ${last.label}`) : false;
    });

  const shotsPath = (clip: Clip) => `/projects/${projectId}/scenes/${clip.scene.id}/shots`;

  function trim(clip: Clip, seconds: number) {
    if (seconds === clip.seconds) return;
    const path = `${shotsPath(clip)}/${clip.shot.id}`;
    const label = `Shot ${clip.scene.scene_number}.${clip.shot.shot_number} set to ${seconds}s`;
    // A generated take is at most 5 seconds; longer shots hold their last frame.
    const note = seconds > 5 ? `${label}. It holds its last frame; a new take needs 5s or less.` : label;
    void change(
      label,
      () => send(path, "PATCH", { duration_seconds: seconds }),
      () => send(path, "PATCH", { duration_seconds: clip.shot.duration_seconds }),
      note,
    );
  }

  function reorder(clip: Clip, place: number) {
    const before = cut?.clips.filter((c) => c.scene.id === clip.scene.id).map((c) => c.shot.id) ?? [];
    const after = before.filter((id) => id !== clip.shot.id);
    after.splice(Math.max(0, Math.min(place, after.length)), 0, clip.shot.id);
    if (after.join() === before.join()) return;
    const path = `${shotsPath(clip)}/reorder`;
    void change(
      `Moved ${clip.shot.title}`,
      () => send(path, "POST", { shot_ids: after }),
      () => send(path, "POST", { shot_ids: before }),
    );
  }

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
  const keys = useRef({ undo, trim, reorder });
  useEffect(() => {
    keys.current = { undo, trim, reorder };
  });
  useEffect(() => {
    function key(event: KeyboardEvent) {
      const target = event.target as HTMLElement;
      // Leave typing and the focused control's own keys alone.
      if (event.altKey || target.closest("input, textarea, select, dialog, video, audio")) return;
      if (event.ctrlKey || event.metaKey) {
        if (event.key.toLowerCase() === "z" && !event.shiftKey) {
          event.preventDefault();
          void keys.current.undo();
        }
        return;
      }
      if (event.key === " " && target.closest("button, a, summary")) return;
      const clips = cut?.clips ?? [];
      const now = Math.min(time, total);
      const index = clips.findLastIndex((c) => c.start <= now + 0.001);
      const go = (value: number) => setTime(Math.max(0, Math.min(value, total)));
      const play = () => {
        if (now >= total) go(0);
        setPlaying(true);
      };
      const actions: Record<string, () => void> = {
        " ": () => (playing ? setPlaying(false) : play()),
        k: () => (playing ? setPlaying(false) : play()),
        l: play,
        j: () => go(now - 5),
        ArrowLeft: () => { setPlaying(false); go(now - 1 / FPS); },
        ArrowRight: () => { setPlaying(false); go(now + 1 / FPS); },
        ArrowUp: () => go(clips[Math.max(0, index - 1)]?.start ?? 0),
        ArrowDown: () => go(clips[index + 1]?.start ?? total),
        Home: () => go(0),
        End: () => go(total),
        "?": () => setGuide(true),
      };
      const selected = cut && clipAt(cut, now);
      if (selected) {
        const at = clips.filter((c) => c.scene.id === selected.scene.id).indexOf(selected);
        actions["["] = () => keys.current.trim(selected, Math.max(1, selected.seconds - 1));
        actions["]"] = () => keys.current.trim(selected, selected.seconds + 1);
        actions[","] = () => keys.current.reorder(selected, at - 1);
        actions["."] = () => keys.current.reorder(selected, at + 1);
      }
      const action = actions[event.key];
      if (action) {
        event.preventDefault();
        action();
      }
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [cut, total, time, playing]);

  function resize(event: React.PointerEvent<HTMLDivElement>) {
    if (event.type === "pointerdown") event.currentTarget.setPointerCapture(event.pointerId);
    else if (!event.currentTarget.hasPointerCapture(event.pointerId)) return;
    setHeight(Math.max(180, Math.min(window.innerHeight - 320, window.innerHeight - event.clientY)));
  }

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
      <main className={`editor ${expanded ? "expanded" : ""}`} style={{ "--timeline": `${height}px` } as React.CSSProperties}>
        <header className="appbar">
          <Brand />
          <h1>{studio.project.title}</h1>
          <span className="timecode" title="Planned runtime">{framecode(total)}</span>
          <button className="refresh-button" disabled={!undoable} title="Undo the last timeline edit (Ctrl+Z)" onClick={() => void undo()}>
            <Undo2 size={15} /> Undo
          </button>
          <button className="refresh-button" onClick={() => setGuide(true)}>Guide</button>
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
          <header className="window-title">Bin <span>{studio.project.title}</span></header>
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
            {tab === "Media" && <Library selected={source?.id} onSelect={setSource} />}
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

        <Source media={source} />
        <Player cut={cut} time={position} playing={playing} seek={seek} setPlaying={setPlaying} mix={mix} />
        <Inspector clip={clipAt(cut, position)} />
        <div className="splitter" role="separator" aria-label="Resize timeline" aria-orientation="horizontal" onPointerDown={resize} onPointerMove={resize} />
        <Timeline cut={cut} time={position} seek={seek} mix={mix} setMix={setMix} onTrim={trim} onMove={reorder} />
        {guide && <Guide onClose={() => setGuide(false)} />}
      </main>
    </StudioContext>
  );
}
