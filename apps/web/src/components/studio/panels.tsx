"use client";

import { useState } from "react";

import { send } from "@/lib/api";
import {
  BatchButton, GenerateButton, MediaList, RecordCard, RecordForm, useStudio, type Field,
} from "./shared";

const IMAGES = ".png,.jpg,.jpeg,.webp";
const AUDIO = ".wav,.mp3,.flac,.ogg,.m4a";

const SCENE: Field[] = [
  { name: "scene_number", label: "Scene number", type: "number", required: true },
  { name: "title", label: "Title", required: true, max: 200 },
  { name: "location", label: "Location", max: 200 },
  { name: "summary", label: "Summary", type: "textarea", max: 5000 },
  { name: "duration_seconds", label: "Planned seconds", type: "number" },
];
export const STYLES: [string, string][] = [
  ["3d", "3D animated film"], ["anime", "Anime"], ["painted", "Painted storybook"],
  ["realistic", "Cinematic realism"], ["", "No preset"],
];
export const ENGINES: [string, string][] = [
  ["wan", "Wan 2.2 (silent, 24 GB card)"], ["ltx", "LTX-2.5 (with sound, bigger card)"],
];

export const SHOT: Field[] = [
  { name: "shot_number", label: "Shot number", type: "number", required: true },
  { name: "title", label: "Title", required: true, max: 200 },
  { name: "description", label: "Action", type: "textarea", max: 5000 },
  { name: "camera_angle", label: "Camera", max: 300, suggestions: [
    "Wide establishing shot", "Close-up", "Extreme close-up", "Low angle", "Aerial view",
    "Slow push in", "Pull back to reveal", "Pan left to right", "Orbit around the subject", "Tracking shot",
  ] },
  { name: "visual_prompt", label: "Visual prompt", type: "textarea", max: 10000 },
  { name: "duration_seconds", label: "Seconds (generated clips: up to 5)", type: "number" },
];
const CHARACTER: Field[] = [
  { name: "name", label: "Name", required: true, max: 150 },
  { name: "role", label: "Role", type: "select", options: ["supporting", "protagonist", "antagonist", "background"] },
  { name: "description", label: "Description", type: "textarea", max: 5000 },
  { name: "visual_prompt", label: "Visual prompt", type: "textarea", max: 10000 },
  { name: "voice_description", label: "Voice notes", max: 2000 },
];
const ASSET: Field[] = [
  { name: "kind", label: "Kind", type: "select", options: ["location", "prop", "vehicle", "other"] },
  { name: "name", label: "Name", required: true, max: 150 },
  { name: "description", label: "Description", type: "textarea", max: 5000 },
  { name: "visual_prompt", label: "Visual prompt", type: "textarea", max: 10000 },
];
const ASSET_EDIT: Field[] = [
  ...ASSET,
  { name: "status", label: "Status", type: "select", options: ["planned", "in_progress", "ready", "approved"] },
];
const PANEL: Field[] = [
  { name: "panel_number", label: "Panel number", type: "number", required: true },
  { name: "title", label: "Title", required: true, max: 160 },
  { name: "description", label: "Description", type: "textarea", max: 5000 },
  { name: "visual_prompt", label: "Visual prompt", type: "textarea", max: 10000 },
  { name: "camera_framing", label: "Framing", max: 300 },
];

const next = (numbers: number[]) => Math.max(0, ...numbers) + 1;

export function Overview() {
  const { data, act } = useStudio();
  const { progress, project } = data;
  const base = `/projects/${project.id}`;
  const [allowMissing, setAllowMissing] = useState(false);
  const [fullHd, setFullHd] = useState(false);
  const metrics = [
    ["Scenes", `${progress.scenes}`],
    ["Shots with video", `${progress.shots.with_video} / ${progress.shots.total}`],
    ["Storyboard images", `${progress.panels.with_image} / ${progress.panels.total}`],
    ["Character references", `${progress.characters.with_image} / ${progress.characters.total}`],
    ["Asset references", `${progress.assets.with_image} / ${progress.assets.total}`],
    ["Audio cues with sound", `${progress.cues.with_audio} / ${progress.cues.total}`],
    ["Planned runtime", `${Math.floor(progress.planned_seconds / 60)}m ${progress.planned_seconds % 60}s`],
  ];
  return (
    <>
      <div className="metrics">
        {metrics.map(([label, value]) => (
          <article className="metric-card" key={label}>
            <div className="metric-heading">{label}</div>
            <div className="metric-value">{value}</div>
          </article>
        ))}
      </div>

      <h2>Production details</h2>
      <RecordForm
        key={project.updated_at}
        fields={[
          { name: "title", label: "Title", required: true, max: 150 },
          { name: "genre", label: "Genre", max: 80 },
          { name: "description", label: "Description", type: "textarea", max: 5000 },
          { name: "status", label: "Status", type: "select", options: ["draft", "in_production", "completed", "archived"] },
          { name: "visual_style", label: "Look", type: "select", options: STYLES },
          { name: "video_engine", label: "Video engine", type: "select", options: ENGINES },
        ]}
        initial={project}
        submitLabel="Save details"
        onSubmit={async (values) => {
          await act(() => send(base, "PATCH", values), "Saved.");
          return false; // keep the saved values in the form
        }}
      />

      <h2>Final film</h2>
      <p className="section-description">
        Shots are joined in scene order. Audio on a shot starts with it; audio added here plays under the whole film.
      </p>
      <label className="check">
        <input type="checkbox" checked={allowMissing} onChange={(e) => setAllowMissing(e.target.checked)} />
        Skip shots that have no video yet
      </label>
      <label className="check">
        <input type="checkbox" checked={fullHd} onChange={(e) => setFullHd(e.target.checked)} />
        Export in 1080p
      </label>
      <GenerateButton type="assemble_film" targetId={project.id} label="Assemble film"
        params={{ allow_missing: allowMissing, ...(fullHd && { width: 1920, height: 1080 }) }} />
      <MediaList ownerType="project" ownerId={project.id} accept={AUDIO} uploadLabel="Add music or ambience" />
    </>
  );
}

export function Screenplay({ initial }: { initial: string }) {
  const { data, act } = useStudio();
  const [content, setContent] = useState(initial);
  return (
    <form className="project-form" onSubmit={(event) => {
      event.preventDefault();
      void act(() => send(`/projects/${data.project.id}/screenplay`, "PUT", { content }), "Screenplay saved.");
    }}>
      <label>
        Screenplay
        <textarea rows={26} maxLength={1000000} value={content} onChange={(e) => setContent(e.target.value)} />
      </label>
      <div className="row"><button className="primary-button">Save screenplay</button></div>
    </form>
  );
}

export function Scenes() {
  const { data, act } = useStudio();
  const base = `/projects/${data.project.id}`;
  return (
    <>
      <BatchButton type="shot_video" label="Generate all missing shot videos" />{" "}
      <BatchButton type="video_upscale" label="Sharpen all videos to 1080p" />
      {data.scenes.map((scene) => {
        const shots = data.shots.filter((s) => s.scene_id === scene.id);
        const path = `${base}/scenes/${scene.id}`;
        return (
          <section className="scene" key={scene.id}>
            <RecordCard
              title={`Scene ${scene.scene_number}: ${scene.title}`}
              detail={[scene.location, scene.summary].filter(Boolean).join(" · ")}
              fields={SCENE} record={scene} path={path}
            />
            <div className="project-grid">
              {shots.map((shot) => (
                <RecordCard
                  key={shot.id}
                  title={`Shot ${shot.shot_number}: ${shot.title}`}
                  badge={shot.status}
                  detail={[shot.camera_angle, shot.description, shot.duration_seconds && `${shot.duration_seconds}s`].filter(Boolean).join(" · ")}
                  fields={SHOT} record={shot} path={`${path}/shots/${shot.id}`}
                >
                  <GenerateButton type="shot_video" targetId={shot.id} label="Generate video" />
                  {data.media.some((m) => m.owner_id === shot.id && m.kind === "video") && (
                    <GenerateButton type="video_upscale" targetId={shot.id} label="Sharpen to 1080p" />
                  )}
                  <MediaList ownerType="shot" ownerId={shot.id} accept={`.mp4,.webm,.mov,.mkv,.blend,${AUDIO}`} uploadLabel="Add video, audio or .blend" />
                  {data.media.filter((m) => m.owner_id === shot.id && m.kind === "model").map((m) => (
                    <GenerateButton key={m.id} type="blender_render" targetId={shot.id} label={`Render ${m.name}`} params={{ source_media_id: m.id }} />
                  ))}
                </RecordCard>
              ))}
            </div>
            <details>
              <summary>Add a shot to scene {scene.scene_number}</summary>
              <RecordForm
                key={shots.length}
                fields={SHOT}
                initial={{ shot_number: next(shots.map((s) => s.shot_number)), duration_seconds: 5 }}
                submitLabel="Add shot"
                onSubmit={(values) => act(() => send(`${path}/shots`, "POST", values), "Shot added.")}
              />
            </details>
          </section>
        );
      })}
      <h2>New scene</h2>
      <RecordForm
        key={data.scenes.length}
        fields={SCENE}
        initial={{ scene_number: next(data.scenes.map((s) => s.scene_number)) }}
        submitLabel="Add scene"
        onSubmit={(values) => act(() => send(`${base}/scenes`, "POST", values), "Scene added.")}
      />
    </>
  );
}

const voiceOptions = (voices: string[], unset: string): [string, string][] => [
  ["", unset], ...voices.map((v): [string, string] => [v, v]),
];

export function Characters() {
  const { data, act } = useStudio();
  const fields: Field[] = [
    ...CHARACTER,
    { name: "voice", label: "Speaking voice", type: "select", options: voiceOptions(data.voices, "Default voice") },
  ];
  const base = `/projects/${data.project.id}/characters`;
  return (
    <>
      <BatchButton type="character_reference" label="Generate all missing references" />
      <div className="project-grid">
        {data.characters.map((c) => (
          <RecordCard key={c.id} title={c.name} badge={c.role} detail={c.description} fields={fields} record={c} path={`${base}/${c.id}`}>
            <GenerateButton type="character_reference" targetId={c.id} label="Full body" />
            <GenerateButton type="character_reference" targetId={c.id} label="Close-up detail" params={{ framing: "close_up" }} />
            <MediaList ownerType="character" ownerId={c.id} accept={`${IMAGES},${AUDIO},.mp4,.webm,.mov`} uploadLabel="Add picture, voice sample or performance clip" />
          </RecordCard>
        ))}
      </div>
      <h2>New character</h2>
      <RecordForm fields={fields} submitLabel="Add character" onSubmit={(v) => act(() => send(base, "POST", v), "Character added.")} />
    </>
  );
}

export function Assets() {
  const { data, act } = useStudio();
  const base = `/projects/${data.project.id}/assets`;
  return (
    <>
      <BatchButton type="asset_reference" label="Generate all missing references" />
      <div className="project-grid">
        {data.assets.map((a) => (
          <RecordCard key={a.id} title={a.name} badge={`${a.kind} · ${a.status}`} detail={a.description} fields={ASSET_EDIT} record={a} path={`${base}/${a.id}`}>
            <GenerateButton type="asset_reference" targetId={a.id} label="Generate reference" />
            <MediaList ownerType="asset" ownerId={a.id} accept={IMAGES} />
          </RecordCard>
        ))}
      </div>
      <h2>New location, prop or vehicle</h2>
      <RecordForm fields={ASSET} submitLabel="Add asset" onSubmit={(v) => act(() => send(base, "POST", v), "Asset added.")} />
    </>
  );
}

export function Storyboard() {
  const { data, act } = useStudio();
  const base = `/projects/${data.project.id}/storyboards`;
  if (!data.shots.length) return <p className="section-description">Add a shot first; panels belong to shots.</p>;
  return (
    <>
      <BatchButton type="storyboard_image" label="Generate all missing images" />
      {data.shots.map((shot) => {
        const scene = data.scenes.find((s) => s.id === shot.scene_id);
        const panels = data.panels.filter((p) => p.shot_id === shot.id);
        return (
          <section className="scene" key={shot.id}>
            <h3>Scene {scene?.scene_number}, shot {shot.shot_number}: {shot.title}</h3>
            <div className="project-grid">
              {panels.map((p) => (
                <RecordCard key={p.id} title={`Panel ${p.panel_number}: ${p.title}`} badge={p.status}
                  detail={[p.camera_framing, p.description].filter(Boolean).join(" · ")}
                  fields={PANEL} record={p} path={`${base}/${p.id}`}>
                  <GenerateButton type="storyboard_image" targetId={p.id} label="Generate image" />
                  <MediaList ownerType="panel" ownerId={p.id} accept={IMAGES} />
                </RecordCard>
              ))}
            </div>
            <details>
              <summary>Add a panel</summary>
              <RecordForm key={panels.length} fields={PANEL}
                initial={{ panel_number: next(panels.map((p) => p.panel_number)) }}
                submitLabel="Add panel"
                onSubmit={(v) => act(() => send(base, "POST", { ...v, shot_id: shot.id }), "Panel added.")} />
            </details>
          </section>
        );
      })}
    </>
  );
}

export function Jobs() {
  const { data, act } = useStudio();
  const base = `/projects/${data.project.id}/jobs`;
  const names = new Map<string, string>([
    [data.project.id, data.project.title],
    ...data.shots.map((s) => [s.id, s.title] as const),
    ...data.panels.map((p) => [p.id, p.title] as const),
    ...data.characters.map((c) => [c.id, c.name] as const),
    ...data.assets.map((a) => [a.id, a.name] as const),
    ...data.cues.map((c) => [c.id, c.text.slice(0, 60)] as const),
  ]);
  if (!data.jobs.length) return <p className="section-description">No generation jobs yet.</p>;
  return (
    <>
    {data.jobs.some((j) => j.status === "failed" || j.status === "cancelled") && (
      <button className="refresh-button" onClick={() => void act(() => send(base, "DELETE"), "Failed jobs deleted.")}>Delete all failed jobs</button>
    )}
    <table className="jobs">
      <thead><tr><th>Job</th><th>For</th><th>Status</th><th>Details</th><th /></tr></thead>
      <tbody>
        {data.jobs.map((job) => (
          <tr key={job.id}>
            <td>{job.type === "cue_audio" ? "audio" : job.type === "video_upscale" ? "sharpen video" : job.type.replaceAll("_", " ")}</td>
            <td>{names.get(job.target_id) ?? "—"}</td>
            <td>{job.status}{job.status === "running" && ` ${Math.round(job.progress * 100)}%`}</td>
            <td className="job-error">{job.error}</td>
            <td>
              {(job.status === "queued" || job.status === "running") && (
                <button className="text-button danger-text" onClick={() => void act(() => send(`${base}/${job.id}/cancel`, "POST"), "Job cancelled.")}>Cancel</button>
              )}
              {(job.status === "failed" || job.status === "cancelled") && (
                <span className="row">
                  <button className="text-button" onClick={() => void act(() => send(`${base}/${job.id}/retry`, "POST"), "Job queued again.")}>Retry</button>
                  <button className="text-button danger-text" onClick={() => void act(() => send(`${base}/${job.id}`, "DELETE"), "Job deleted.")}>Delete</button>
                </span>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
    </>
  );
}
