"use client";

import { Pause, Play, SkipBack, SkipForward, Square } from "lucide-react";
import { useEffect, useRef } from "react";

import { clipAt, fileUrl, framecode, type Cut } from "./cut";
import { useStudio } from "./shared";
import { audible, type Mix } from "./timeline";

/** Keep a media element at the timeline position and in the same play state. */
function useFollow(position: number, playing: boolean) {
  const ref = useRef<HTMLVideoElement & HTMLAudioElement>(null);
  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    if (Math.abs(element.currentTime - position) > 0.4) element.currentTime = position;
    if (playing && element.paused && !element.ended) void element.play().catch(() => {});
    if (!playing && !element.paused) element.pause();
  });
  return ref;
}

function Video({ src, position, playing, muted }: { src: string; position: number; playing: boolean; muted: boolean }) {
  const ref = useFollow(position, playing);
  return <video ref={ref} src={src} muted={muted} playsInline preload="auto" />;
}

function Sound({ src, position, playing, volume }: { src: string; position: number; playing: boolean; volume: number }) {
  const ref = useFollow(position, playing);
  useEffect(() => {
    if (ref.current) ref.current.volume = Math.min(1, volume);
  }, [ref, volume]);
  return <audio ref={ref} src={src} preload="auto" />;
}

export function Player({ cut, time, playing, seek, setPlaying, mix }: {
  mix: Mix; cut: Cut; time: number; playing: boolean; seek: (time: number) => void; setPlaying: (playing: boolean) => void;
}) {
  const { data } = useStudio();
  const clip = clipAt(cut, time);
  const index = clip ? cut.clips.indexOf(clip) : -1;
  // A clip that speaks its own line replaces the separate voice track.
  const talks = clip?.video?.name.includes("ltxtalk");
  const sounding = cut.sounds.filter((s) =>
    s.media && audible(mix, s.track) && time >= s.start && time < s.start + s.seconds &&
    !(talks && s.track === "dialogue" && s.start >= clip!.start && s.start < clip!.start + clip!.seconds));

  return (
    <section className="monitor player" aria-label="Record monitor">
      <header className="window-title">Record {clip && <span>{clip.scene.scene_number}.{clip.shot.shot_number} {clip.shot.title}</span>}</header>
      <div className="screen">
        {clip?.video ? (
          <Video key={clip.video.id} src={fileUrl(data, clip.video)} position={time - clip.start} playing={playing} muted={!audible(mix, "video")} />
        ) : clip?.image ? (
          // Files come from the local API, so next/image optimisation does not apply.
          // eslint-disable-next-line @next/next/no-img-element
          <img src={fileUrl(data, clip.image)} alt={clip.shot.title} />
        ) : (
          <p>{clip ? clip.shot.title : "Add scenes and shots, or describe your film on the home page."}</p>
        )}
        {sounding.map((s) => (
          <Sound key={s.media!.id} src={fileUrl(data, s.media!)} position={time - s.start} playing={playing} volume={s.volume} />
        ))}
      </div>
      <input
        className="scrub" type="range" aria-label="Seek" min={0} max={cut.total || 1} step={0.1} value={time}
        onChange={(event) => seek(Number(event.target.value))}
      />
      <div className="transport">
        <button aria-label="Previous shot" disabled={index <= 0} onClick={() => seek(cut.clips[index - 1].start)}><SkipBack size={17} /></button>
        <button
          className="play" aria-label={playing ? "Pause" : "Play"} disabled={!cut.total}
          onClick={() => {
            if (!playing && time >= cut.total) seek(0);
            setPlaying(!playing);
          }}
        >{playing ? <Pause size={18} /> : <Play size={18} />}</button>
        <button aria-label="Stop" onClick={() => { setPlaying(false); seek(0); }}><Square size={15} /></button>
        <button
          aria-label="Next shot" disabled={index < 0 || index >= cut.clips.length - 1}
          onClick={() => seek(cut.clips[index + 1].start)}
        ><SkipForward size={17} /></button>
        <span className="clock"><b>{framecode(time)}</b> / {framecode(cut.total)}</span>
      </div>
    </section>
  );
}
