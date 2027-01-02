"use client";

import { useState } from "react";

import { send } from "@/lib/api";
import { framecode, type Clip } from "./cut";
import { SHOT } from "./panels";
import { GenerateButton, MediaList, RecordForm, useStudio, type Field } from "./shared";

const TABS = ["Shot", "Image", "Sound"] as const;
const AUDIO = ".wav,.mp3,.flac,.ogg,.m4a";

const CUE_MIX: Field[] = [
  { name: "volume", label: "Volume (1 = full)", type: "number", min: 0, step: 0.05 },
  { name: "start_offset", label: "Starts after (seconds)", type: "number", min: 0, step: 0.1 },
];

const SETTINGS = [
  ["width", "Width", 256, 2048, 16], ["height", "Height", 256, 2048, 16],
  ["steps", "Sampling steps", 1, 150, 1], ["seed", "Seed (same seed, same result)", 0, Number.MAX_SAFE_INTEGER, 1],
] as const;

/** Per-take generation settings. Anything left empty uses the studio default. */
function VideoSettings({ shotId }: { shotId: string }) {
  const [values, setValues] = useState<Record<string, string>>({});
  const set = (name: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setValues((v) => ({ ...v, [name]: e.target.value }));
  const params = Object.fromEntries(
    Object.entries(values).filter(([, v]) => v !== "").map(([k, v]) => [k, k === "negative_prompt" ? v : Number(v)]),
  );
  return (
    <details className="advanced">
      <summary>Generation settings</summary>
      {SETTINGS.map(([name, label, min, max, step]) => (
        <label key={name}>{label}
          <input type="number" min={min} max={max} step={step} placeholder="Default" value={values[name] ?? ""} onChange={set(name)} />
        </label>
      ))}
      <label>Keep out of the picture
        <textarea rows={2} maxLength={5000} placeholder="Default" value={values.negative_prompt ?? ""} onChange={set("negative_prompt")} />
      </label>
      <GenerateButton type="shot_video" targetId={shotId} label="Generate with these settings" params={params} />
    </details>
  );
}

/** Properties of the shot under the playhead. */
type Report = { quality_score: number; status: string; black_frame_pct: number; flicker_pct: number; face_missing_pct: number | null };

/** Keyed by take, so a report never carries over to another clip. */
function Quality({ videoId }: { videoId: string }) {
  const { data, act } = useStudio();
  const [report, setReport] = useState<Report>();

  return (
    <>
      <button className="refresh-button" onClick={() => act(async () => {
        setReport(await send<Report>(`/projects/${data.project.id}/quality/analyze`, "POST", { media_id: videoId }));
      })}>Check quality</button>
      {report && (
        <dl className="clip-info">
          <dt>Result</dt><dd>{report.status === "pass" ? "Pass" : "Review"} ({report.quality_score}/100)</dd>
          <dt>Black frames</dt><dd>{report.black_frame_pct}%</dd>
          <dt>Flicker</dt><dd>{report.flicker_pct}%</dd>
          {report.face_missing_pct !== null && <><dt>No face seen</dt><dd>{report.face_missing_pct}% (not scored)</dd></>}
        </dl>
      )}
    </>
  );
}

export function Inspector({ clip }: { clip?: Clip }) {
  const { data, act } = useStudio();
  const [tab, setTab] = useState<(typeof TABS)[number]>("Shot");
  if (!clip) return <aside className="inspector"><p className="hint">Select a shot on the timeline to edit it.</p></aside>;

  const { shot, scene } = clip;
  const base = `/projects/${data.project.id}`;
  const panels = data.panels.filter((p) => p.shot_id === shot.id);
  const cues = data.cues.filter((c) => c.shot_id === shot.id);
  const videoId = clip.video?.id;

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
          <dl className="clip-info">
            <dt>Starts</dt><dd>{framecode(clip.start)}</dd>
            <dt>Length</dt><dd>{framecode(clip.seconds)}</dd>
            <dt>Frame rate</dt><dd>24 fps</dd>
            <dt>Picture</dt><dd>{clip.video ? clip.video.name : clip.image ? "Storyboard image" : "Not generated"}</dd>
          </dl>
          <VideoSettings key={`settings-${shot.id}`} shotId={shot.id} />
          <GenerateButton type="shot_video" targetId={shot.id} label={clip.video ? "Regenerate video" : "Generate video"} />
          {clip.video && <GenerateButton type="video_upscale" targetId={shot.id} label="Sharpen to 1080p" />}
          {videoId && <Quality key={videoId} videoId={videoId} />}
          {videoId && (
            <div className="row">
              <GenerateButton type="lip_sync" targetId={shot.id} label="Lip sync to dialogue" />
              <GenerateButton type="face_swap" targetId={shot.id} label="Use cast face" />
              <GenerateButton type="expression" targetId={shot.id} label="Copy performance" />
            </div>
          )}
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
          <RecordForm
            key={cue.id}
            fields={CUE_MIX}
            initial={cue}
            submitLabel="Save mix"
            onSubmit={async (values) => {
              await act(() => send(`${base}/cues/${cue.id}`, "PATCH", values), "Saved.");
              return false;
            }}
          />
          <GenerateButton type="cue_audio" targetId={cue.id} label="Generate audio" />
          {cue.character_id && <GenerateButton type="clone_voice" targetId={cue.id} label="Use character's own voice" />}
          <MediaList ownerType="cue" ownerId={cue.id} accept={AUDIO} />
        </div>
      )) : <p className="hint">No sound on this shot. Add some in the Audio tab.</p>)}
    </aside>
  );
}
