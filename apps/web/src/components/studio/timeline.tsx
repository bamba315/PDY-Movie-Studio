"use client";

import { Clapperboard, Image as ImageIcon, Mic, Music, Volume2, ZoomIn, ZoomOut } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { clipAt, fileUrl, timecode, type Cut } from "./cut";
import { BatchButton, useStudio } from "./shared";

const AUDIO_TRACKS = [
  ["dialogue", "Dialogue", Mic],
  ["sfx", "Effects", Volume2],
  ["music", "Music", Music],
] as const;
const STEPS = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900];

export function Timeline({ cut, time, seek }: { cut: Cut; time: number; seek: (time: number) => void }) {
  const { data } = useStudio();
  const [zoom, setZoom] = useState(24); // pixels per second
  const scroller = useRef<HTMLDivElement>(null);
  const current = clipAt(cut, time);
  const width = Math.max(cut.total * zoom, 600);
  const step = STEPS.find((s) => s * zoom >= 90) ?? 900;

  // Keep the playhead in view.
  useEffect(() => {
    const box = scroller.current;
    if (!box) return;
    const x = time * zoom;
    if (x < box.scrollLeft || x > box.scrollLeft + box.clientWidth - 40) box.scrollLeft = Math.max(0, x - 80);
  }, [time, zoom]);

  return (
    <section className="timeline" aria-label="Timeline">
      <div className="toolbar">
        <BatchButton type="storyboard_image" label="All images" />
        <BatchButton type="shot_video" label="All videos" />
        <BatchButton type="cue_audio" label="All audio" />
        <BatchButton type="video_upscale" label="Sharpen all" />
        <span className="zoom">
          <ZoomOut size={15} />
          <input type="range" aria-label="Timeline zoom" min={1} max={60} value={zoom} onChange={(e) => setZoom(Number(e.target.value))} />
          <ZoomIn size={15} />
        </span>
      </div>
      <div className="tracks">
        <div className="heads">
          <div className="ruler" />
          <div className="head video"><Clapperboard size={15} /> Video</div>
          {AUDIO_TRACKS.map(([kind, label, Icon]) => <div className="head" key={kind}><Icon size={15} /> {label}</div>)}
        </div>
        <div className="scroller" ref={scroller}>
          <div className="lanes" style={{ width }}>
            <div
              className="ruler"
              onClick={(event) => seek((event.clientX - event.currentTarget.getBoundingClientRect().left) / zoom)}
            >
              {Array.from({ length: Math.ceil(width / zoom / step) }, (_, i) => (
                <span key={i} style={{ left: i * step * zoom }}>{timecode(i * step)}</span>
              ))}
            </div>
            <div className="lane video">
              {cut.clips.map((clip) => (
                <button
                  key={clip.shot.id}
                  className={`clip ${clip.video ? "filmed" : clip.image ? "boarded" : ""} ${clip === current ? "selected" : ""}`}
                  style={{ left: clip.start * zoom, width: clip.seconds * zoom - 2 }}
                  title={`Scene ${clip.scene.scene_number}, shot ${clip.shot.shot_number}: ${clip.shot.title}`}
                  onClick={() => seek(clip.start)}
                >
                  <span>
                    {clip.video ? <Clapperboard size={11} /> : <ImageIcon size={11} />}
                    {clip.scene.scene_number}.{clip.shot.shot_number} {clip.shot.title}
                  </span>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  {clip.image && <img src={fileUrl(data, clip.image)} alt="" loading="lazy" />}
                </button>
              ))}
            </div>
            {AUDIO_TRACKS.map(([kind]) => (
              <div className="lane" key={kind}>
                {cut.sounds.filter((s) => s.track === kind).map((s) => (
                  <button
                    key={s.id}
                    className={`sound ${kind} ${s.media ? "" : "pending"}`}
                    style={{ left: s.start * zoom, width: Math.max(s.seconds * zoom - 2, 8) }}
                    title={s.media ? s.label : `${s.label} (not generated yet)`}
                    onClick={() => seek(s.start)}
                  >{s.label}</button>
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
