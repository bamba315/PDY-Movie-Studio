"use client";

import { Headphones, Volume2, VolumeX, ZoomIn, ZoomOut } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { clipAt, fileUrl, framecode, timecode, type Clip, type Cut } from "./cut";
import { BatchButton, useStudio } from "./shared";
import { Waveform } from "./waveform";

export const AUDIO_TRACKS = [
  ["dialogue", "A1", "Dialogue"],
  ["sfx", "A2", "Effects"],
  ["music", "A3", "Music"],
] as const;
export type Mix = { muted: string[]; solo: string[] };
export const audible = (mix: Mix, track: string) =>
  !mix.muted.includes(track) && (!mix.solo.length || mix.solo.includes(track));
const STEPS = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900];
const toggle = (list: string[], item: string) =>
  list.includes(item) ? list.filter((x) => x !== item) : [...list, item];

type Drag = { id: string; mode: "trim" | "move"; from: number; dx: number; moved: boolean };

/** Whole seconds a clip lasts after dragging its edge by dx pixels. */
const trimmed = (seconds: number, dx: number, zoom: number) => Math.max(1, Math.round(seconds + dx / zoom));

export function Timeline({ cut, time, seek, mix, setMix, onTrim, onMove }: {
  cut: Cut; time: number; seek: (time: number) => void; mix: Mix; setMix: (mix: Mix) => void;
  onTrim: (clip: Clip, seconds: number) => void; onMove: (clip: Clip, place: number) => void;
}) {
  const { data } = useStudio();
  const [zoom, setZoom] = useState(32); // pixels per second
  const scroller = useRef<HTMLDivElement>(null);
  const [drag, setDrag] = useState<Drag>();
  // The drag that just ended, so its click does not also move the playhead.
  const dragged = useRef(false);
  const current = clipAt(cut, time);
  const width = Math.max(cut.total * zoom, 900);
  const step = STEPS.find((s) => s * zoom >= 110) ?? 900;

  // Keep the playhead in view.
  useEffect(() => {
    const box = scroller.current;
    if (!box) return;
    const x = time * zoom;
    if (x < box.scrollLeft || x > box.scrollLeft + box.clientWidth - 40) box.scrollLeft = Math.max(0, x - 80);
  }, [time, zoom]);

  // Press and drag on the ruler to scrub.
  function scrub(event: React.PointerEvent<HTMLDivElement>) {
    if (event.type === "pointerdown") event.currentTarget.setPointerCapture(event.pointerId);
    else if (!event.currentTarget.hasPointerCapture(event.pointerId)) return;
    seek((event.clientX - event.currentTarget.getBoundingClientRect().left) / zoom);
  }

  // Where a clip dropped after moving dx pixels would sit within its scene.
  function place(clip: Clip, dx: number) {
    const centre = clip.start + clip.seconds / 2 + dx / zoom;
    return cut.clips.filter((c) => c.scene.id === clip.scene.id && c !== clip && c.start + c.seconds / 2 < centre).length;
  }

  function press(event: React.PointerEvent<HTMLButtonElement>, clip: Clip) {
    if (event.button !== 0) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    dragged.current = false;
    const mode = (event.target as HTMLElement).classList.contains("trim") ? "trim" : "move";
    setDrag({ id: clip.shot.id, mode, from: event.clientX, dx: 0, moved: false });
  }

  function move(event: React.PointerEvent<HTMLButtonElement>) {
    if (!drag || !event.currentTarget.hasPointerCapture(event.pointerId)) return;
    const dx = event.clientX - drag.from;
    const moved = drag.moved || Math.abs(dx) > 4;
    dragged.current = moved;
    setDrag({ ...drag, dx, moved });
  }

  function release(clip: Clip) {
    if (drag?.moved) {
      if (drag.mode === "trim") onTrim(clip, trimmed(clip.seconds, drag.dx, zoom));
      else onMove(clip, place(clip, drag.dx));
    }
    setDrag(undefined);
  }

  // While an edge is dragged, the clips after it ripple along.
  const trimming = drag?.mode === "trim" ? cut.clips.find((c) => c.shot.id === drag.id) : undefined;
  const ripple = trimming ? trimmed(trimming.seconds, drag!.dx, zoom) - trimming.seconds : 0;

  const scenes = [...new Map(cut.clips.map((c) => [c.scene.id, c.scene])).values()].map((scene) => {
    const clips = cut.clips.filter((c) => c.scene.id === scene.id);
    return { scene, start: clips[0].start, seconds: clips.reduce((sum, c) => sum + c.seconds, 0) };
  });
  const switches = (track: string, name: string) => (
    <>
      <button aria-label={`Mute ${name}`} title={`Mute ${name}`} aria-pressed={mix.muted.includes(track)}
        onClick={() => setMix({ ...mix, muted: toggle(mix.muted, track) })}>
        {mix.muted.includes(track) ? <VolumeX size={12} /> : <Volume2 size={12} />}
      </button>
      <button aria-label={`Solo ${name}`} title={`Solo ${name}`} aria-pressed={mix.solo.includes(track)}
        onClick={() => setMix({ ...mix, solo: toggle(mix.solo, track) })}><Headphones size={12} /></button>
    </>
  );

  return (
    <section className="timeline" aria-label="Timeline">
      <div className="toolbar">
        <span className="master">{framecode(time)}</span>
        <span className="group-label">Generate</span>
        <BatchButton type="storyboard_image" label="All images" />
        <BatchButton type="shot_video" label="All videos" />
        <BatchButton type="cue_audio" label="All audio" />
        <BatchButton type="video_upscale" label="Sharpen all" />
        <span className="zoom">
          <button className="fit" onClick={() => {
            const box = scroller.current;
            if (box && cut.total) setZoom(Math.max(1, Math.min(120, (box.clientWidth - 20) / cut.total)));
          }}>Fit</button>
          <ZoomOut size={14} />
          <input type="range" aria-label="Timeline zoom" min={1} max={120} value={zoom} onChange={(e) => setZoom(Number(e.target.value))} />
          <ZoomIn size={14} />
        </span>
      </div>
      <div className="tracks">
        <div className="heads">
          <div className="head ruler-head">Timecode</div>
          <div className="head scene-head">Scenes</div>
          <div className="head video"><b>V1</b><span>Picture</span>{switches("video", "picture sound")}</div>
          {AUDIO_TRACKS.map(([kind, code, label]) => (
            <div className="head audio" key={kind}><b>{code}</b><span>{label}</span>{switches(kind, label)}</div>
          ))}
        </div>
        <div className="scroller" ref={scroller}>
          <div className="lanes" style={{ width }}>
            <div className="ruler" onPointerDown={scrub} onPointerMove={scrub}>
              {Array.from({ length: Math.ceil(width / zoom / step) }, (_, i) => (
                <span key={i} style={{ left: i * step * zoom }}>{timecode(i * step)}</span>
              ))}
            </div>
            <div className="lane scene-lane">
              {scenes.map(({ scene, start, seconds }) => (
                <button key={scene.id} className="scene-block" style={{ left: start * zoom, width: seconds * zoom - 1 }}
                  title={scene.summary || scene.title} onClick={() => seek(start)}>
                  {scene.scene_number}. {scene.title}
                </button>
              ))}
            </div>
            <div className="lane video">
              {cut.clips.map((clip) => {
                const held = drag?.id === clip.shot.id ? drag : undefined;
                const seconds = clip === trimming ? clip.seconds + ripple : clip.seconds;
                const start = trimming && clip.start > trimming.start ? clip.start + ripple : clip.start;
                return (
                  <button
                    key={clip.shot.id}
                    className={`clip ${clip.video ? "filmed" : clip.image ? "boarded" : ""} ${clip === current ? "selected" : ""} ${held?.moved ? "held" : ""}`}
                    style={{
                      left: start * zoom, width: seconds * zoom - 1,
                      transform: held?.moved && held.mode === "move" ? `translateX(${held.dx}px)` : undefined,
                    }}
                    title={`Scene ${clip.scene.scene_number}, shot ${clip.shot.shot_number}: ${clip.shot.title} (${clip.seconds}s). Drag to reorder, drag the right edge to trim.`}
                    onPointerDown={(e) => press(e, clip)}
                    onPointerMove={move}
                    onPointerUp={() => release(clip)}
                    onPointerCancel={() => setDrag(undefined)}
                    onClick={() => {
                      if (!dragged.current) seek(clip.start);
                      dragged.current = false;
                    }}
                  >
                    <span>{held?.mode === "trim" ? `${seconds}s ` : ""}{clip.scene.scene_number}.{clip.shot.shot_number} {clip.shot.title}</span>
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    {clip.image && <img src={fileUrl(data, clip.image)} alt="" loading="lazy" draggable={false} />}
                    <i className="trim" aria-hidden />
                  </button>
                );
              })}
            </div>
            {AUDIO_TRACKS.map(([kind]) => (
              <div className={`lane audio ${audible(mix, kind) ? "" : "off"}`} key={kind}>
                {cut.sounds.filter((s) => s.track === kind).map((s) => (
                  <button
                    key={s.id}
                    className={`sound ${kind} ${s.media ? "" : "pending"}`}
                    style={{ left: s.start * zoom, width: Math.max(s.seconds * zoom - 1, 8) }}
                    title={s.media ? s.label : `${s.label} (not generated yet)`}
                    onClick={() => seek(s.start)}
                  >
                    {s.media && <Waveform url={fileUrl(data, s.media)} />}
                    <span>{s.label}</span>
                  </button>
                ))}
              </div>
            ))}
            <div className="playhead" style={{ left: time * zoom }} />
          </div>
        </div>
      </div>
    </section>
  );
}
