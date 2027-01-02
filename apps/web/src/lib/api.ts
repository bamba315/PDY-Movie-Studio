export const API = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
export const API_PREFIX = "/api/v1";

export type Project = {
  id: string; title: string; description: string; genre: string;
  status: string; created_at: string; updated_at: string;
  visual_style: string; video_engine: string;
};
export type Scene = {
  id: string; scene_number: number; title: string; location: string;
  summary: string; duration_seconds: number | null;
};
export type Shot = {
  id: string; scene_id: string; shot_number: number; title: string; description: string;
  camera_angle: string; visual_prompt: string; duration_seconds: number | null; status: string;
};
export type Character = {
  id: string; name: string; role: string; description: string;
  visual_prompt: string; voice_description: string; voice: string;
};
export type Asset = {
  id: string; kind: string; name: string; description: string;
  visual_prompt: string; status: string;
};
export type Panel = {
  id: string; shot_id: string; panel_number: number; title: string; description: string;
  visual_prompt: string; camera_framing: string; status: string;
};
export type Cue = {
  id: string; shot_id: string | null; character_id: string | null; kind: "dialogue" | "sfx" | "music";
  text: string; lyrics: string; voice: string; speed: number; seconds: number | null;
  bpm: number | null; start_offset: number; volume: number; status: string;
};
export type Media = {
  id: string; owner_type: string; owner_id: string; kind: "image" | "video" | "audio" | "model";
  name: string; size_bytes: number; created_at: string;
};
export type Job = {
  id: string; type: string; target_id: string; status: string; progress: number;
  error: string | null; attempts: number; created_at: string;
};
export type Progress = {
  scenes: number;
  shots: { total: number; with_video: number };
  panels: { total: number; with_image: number };
  characters: { total: number; with_image: number };
  assets: { total: number; with_image: number };
  cues: { total: number; with_audio: number };
  planned_seconds: number;
};
export type Studio = {
  project: Project; scenes: Scene[]; shots: Shot[]; characters: Character[];
  assets: Asset[]; panels: Panel[]; cues: Cue[]; voices: string[]; voicesLoading: boolean; media: Media[]; jobs: Job[]; progress: Progress;
};

type ValidationIssue = { loc: (string | number)[]; msg: string };

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API}${API_PREFIX}${path}`, { cache: "no-store", ...init });
  } catch {
    throw new Error("Cannot reach the backend. Check that the API is running.");
  }
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    throw new Error(
      Array.isArray(detail)
        ? detail.map((i: ValidationIssue) => `${i.loc.at(-1)}: ${i.msg}`).join("; ")
        : detail || `Request failed (${response.status})`,
    );
  }
  return data as T;
}

export function send<T>(path: string, method: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

export function uploadFile(projectId: string, ownerType: string, ownerId: string, file: File) {
  const query = new URLSearchParams({ owner_type: ownerType, owner_id: ownerId, filename: file.name });
  return request<Media>(`/projects/${projectId}/media?${query}`, {
    method: "POST",
    headers: { "Content-Type": "application/octet-stream" },
    body: file,
  });
}

export function mediaUrl(projectId: string, mediaId: string) {
  return `${API}${API_PREFIX}/projects/${projectId}/media/${mediaId}/file`;
}

/** Voices are loaded separately: the first call loads the speech model, which can be slow. */
export async function loadStudio(id: string): Promise<Omit<Studio, "voices" | "voicesLoading">> {
  const base = `/projects/${id}`;
  const [project, scenes, shots, characters, assets, panels, media, jobs, progress, cues] =
    await Promise.all([
      request<Project>(base),
      request<Scene[]>(`${base}/scenes`),
      request<Shot[]>(`${base}/shots`),
      request<Character[]>(`${base}/characters`),
      request<Asset[]>(`${base}/assets`),
      request<Panel[]>(`${base}/storyboards`),
      request<Media[]>(`${base}/media`),
      request<Job[]>(`${base}/jobs`),
      request<Progress>(`${base}/progress`),
      request<Cue[]>(`${base}/cues`),
    ]);
  // The server lists newest first; the editor reads files oldest first, newest last.
  return { project, scenes, shots, characters, assets, panels, media: media.reverse(), jobs, progress, cues };
}
