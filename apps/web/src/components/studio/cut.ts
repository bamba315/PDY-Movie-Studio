import { mediaUrl, type Cue, type Media, type Scene, type Shot, type Studio } from "@/lib/api";

type Data = Studio;

export type Clip = {
  shot: Shot;
  scene: Scene;
  start: number;
  seconds: number;
  video?: Media;
  image?: Media;
};
export type Sound = { id: string; track: Cue["kind"]; label: string; start: number; seconds: number; volume: number; media?: Media };

/** Newest file of one kind attached to a record (the list arrives oldest first). */
export function latest(data: Data, ownerId: string, kind: Media["kind"]) {
  return data.media.filter((m) => m.owner_id === ownerId && m.kind === kind).at(-1);
}

export const fileUrl = (data: Data, media: Media) => mediaUrl(data.project.id, media.id);

export function timecode(seconds: number) {
  return [seconds / 3600, (seconds / 60) % 60, seconds % 60]
    .map((part) => String(Math.floor(part)).padStart(2, "0"))
    .join(":");
}

/** Shots and sounds laid out in film order, as the assembled film will play them. */
export function buildCut(data: Data) {
  const clips: Clip[] = [];
  let total = 0;
  for (const scene of [...data.scenes].sort((a, b) => a.scene_number - b.scene_number)) {
    const shots = data.shots.filter((s) => s.scene_id === scene.id).sort((a, b) => a.shot_number - b.shot_number);
    for (const shot of shots) {
      const seconds = shot.duration_seconds || 5;
      const panel = data.panels.find((p) => p.shot_id === shot.id && latest(data, p.id, "image"));
      clips.push({
        shot, scene, seconds, start: total,
        video: latest(data, shot.id, "video"),
        image: panel && latest(data, panel.id, "image"),
      });
      total += seconds;
    }
  }

  const sounds: Sound[] = [];
  for (const cue of data.cues) {
    const clip = clips.find((c) => c.shot.id === cue.shot_id);
    const start = (clip?.start ?? 0) + cue.start_offset;
    const estimate = cue.kind === "dialogue" ? Math.max(1, cue.text.split(/\s+/).length * 0.4) : (clip?.seconds ?? total);
    sounds.push({
      id: cue.id, track: cue.kind, label: cue.text, start, volume: cue.volume,
      seconds: cue.seconds ?? estimate, media: latest(data, cue.id, "audio"),
    });
  }
  // Uploaded music beds play under the whole film.
  for (const media of data.media.filter((m) => m.owner_type === "project" && m.kind === "audio")) {
    sounds.push({ id: media.id, track: "music", label: media.name, start: 0, seconds: total, volume: 1, media });
  }
  return { clips, sounds, total };
}

export type Cut = ReturnType<typeof buildCut>;

export const FPS = 24;

/** Editor timecode: hours, minutes, seconds, frames. */
export function framecode(seconds: number) {
  const frames = Math.floor(seconds * FPS + 1e-6) % FPS;
  return `${timecode(seconds)}:${String(frames).padStart(2, "0")}`;
}

export function clipAt(cut: Cut, time: number) {
  return cut.clips.find((c) => time < c.start + c.seconds) ?? cut.clips.at(-1);
}
