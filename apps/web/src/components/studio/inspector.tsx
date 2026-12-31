"use client";

import { useState } from "react";

import { send } from "@/lib/api";
import type { Clip } from "./cut";
import { SHOT } from "./panels";
import { GenerateButton, MediaList, RecordForm, useStudio } from "./shared";

const TABS = ["Shot", "Image", "Sound"] as const;
const AUDIO = ".wav,.mp3,.flac,.ogg,.m4a";

/** Properties of the shot under the playhead. */
export function Inspector({ clip }: { clip?: Clip }) {
  const { data, act } = useStudio();
  const [tab, setTab] = useState<(typeof TABS)[number]>("Shot");
  if (!clip) return <aside className="inspector"><p className="hint">Select a shot on the timeline to edit it.</p></aside>;

  const { shot, scene } = clip;
  const base = `/projects/${data.project.id}`;
  const panels = data.panels.filter((p) => p.shot_id === shot.id);
  const cues = data.cues.filter((c) => c.shot_id === shot.id);

  return (
    <aside className="inspector" aria-label="Shot properties">
      <div className="segmented">
        {TABS.map((name) => (
          <button key={name} className={name === tab ? "active" : ""} aria-pressed={name === tab} onClick={() => setTab(name)}>{name}</button>
        ))}
      </div>
      <h2>{scene.scene_number}.{shot.shot_number} {shot.title}</h2>

      {tab === "Shot" && (
        <>
          <GenerateButton type="shot_video" targetId={shot.id} label={clip.video ? "Regenerate video" : "Generate video"} />
          {clip.video && <GenerateButton type="video_upscale" targetId={shot.id} label="Sharpen to 1080p" />}
          <RecordForm
            key={shot.id}
            fields={SHOT}
            initial={shot}
            submitLabel="Save shot"
            onSubmit={async (values) => {
              await act(() => send(`${base}/scenes/${scene.id}/shots/${shot.id}`, "PATCH", values), "Saved.");
              return false; // keep the saved values in the form
            }}
          />
          <MediaList ownerType="shot" ownerId={shot.id} accept={`.mp4,.webm,.mov,.mkv,.blend,${AUDIO}`} uploadLabel="Add video, audio or .blend" />
          {data.media.filter((m) => m.owner_id === shot.id && m.kind === "model").map((m) => (
            <GenerateButton key={m.id} type="blender_render" targetId={shot.id} label={`Render ${m.name}`} params={{ source_media_id: m.id }} />
          ))}
        </>
      )}

      {tab === "Image" && (panels.length ? panels.map((panel) => (
        <div className="property" key={panel.id}>
          <h3>{panel.title}</h3>
          <GenerateButton type="storyboard_image" targetId={panel.id} label="Generate image" />
          <MediaList ownerType="panel" ownerId={panel.id} accept=".png,.jpg,.jpeg,.webp" />
        </div>
      )) : <p className="hint">No storyboard panel yet. Add one in the Board tab.</p>)}

      {tab === "Sound" && (cues.length ? cues.map((cue) => (
        <div className="property" key={cue.id}>
          <h3>{cue.kind === "sfx" ? "Sound effect" : cue.kind === "music" ? "Music" : "Dialogue"}</h3>
          <p className="hint">{cue.text}</p>
          <GenerateButton type="cue_audio" targetId={cue.id} label="Generate audio" />
          <MediaList ownerType="cue" ownerId={cue.id} accept={AUDIO} />
        </div>
      )) : <p className="hint">No sound on this shot. Add some in the Audio tab.</p>)}
    </aside>
  );
}
