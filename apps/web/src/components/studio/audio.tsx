"use client";

import { useState } from "react";

import { request, send, type Cue } from "@/lib/api";
import { latest } from "./cut";
import {
  BatchButton, GenerateButton, MediaList, RecordCard, RecordForm, useStudio, type Field,
} from "./shared";

const AUDIO = ".wav,.mp3,.flac,.ogg,.m4a";
const LABELS = { dialogue: "Dialogue", sfx: "Sound effect", music: "Music" };
type Kind = Cue["kind"];

/** Measures the beat of a music cue's newest audio and saves its tempo. */
function Tempo({ cueId }: { cueId: string }) {
  const { data, act } = useStudio();
  const [beats, setBeats] = useState<{ bpm: number; beat_count: number; first_beat: number; saved: boolean }>();
  const media = latest(data, cueId, "audio");
  if (!media) return null;

  return (
    <>
      <button className="refresh-button" onClick={() => act(async () => {
        setBeats(await send(`/projects/${data.project.id}/cues/${cueId}/beats`, "POST", { media_id: media.id }));
      })}>Analyze beats</button>
      {beats && (
        <dl className="clip-info">
          <dt>Tempo</dt><dd>{beats.saved ? `${Math.round(beats.bpm)} BPM, saved` : "No steady beat found"}</dd>
          <dt>Beats</dt><dd>{beats.beat_count}</dd>
          <dt>First beat</dt><dd>{beats.first_beat}s</dd>
        </dl>
      )}
    </>
  );
}

type Track = { identifier: string; title: string; creator: string; license_url: string };

/** Searches the Internet Archive for music whose licence allows use in a film. */
function FreeMusic() {
  const { data, act } = useStudio();
  const [query, setQuery] = useState("");
  const [tracks, setTracks] = useState<Track[]>();
  const [busy, setBusy] = useState("");
  const base = `/projects/${data.project.id}/music`;

  return (
    <>
      <h2>Free music</h2>
      <form className="project-form" onSubmit={(event) => {
        event.preventDefault();
        setBusy("search");
        void act(async () => setTracks(await request<Track[]>(`${base}?q=${encodeURIComponent(query)}`)))
          .then(() => setBusy(""));
      }}>
        <label>Mood or instrument
          <input value={query} required minLength={2} maxLength={100} onChange={(e) => setQuery(e.target.value)} />
        </label>
        <div className="row"><button className="primary-button" disabled={Boolean(busy)}>{busy === "search" ? "Searching…" : "Search"}</button></div>
      </form>
      {tracks && !tracks.length && <p className="section-description">Nothing usable was found. Try another word.</p>}
      <div className="media-list">
        {tracks?.map((track) => (
          <div className="property" key={track.identifier}>
            <b>{track.title}</b>
            <p className="hint">{track.creator} · <a href={track.license_url} target="_blank" rel="noreferrer">licence</a></p>
            <button className="refresh-button" disabled={Boolean(busy)} onClick={() => {
              setBusy(track.identifier);
              void act(() => send(base, "POST", { identifier: track.identifier }), "Added as the film's music.")
                .then(() => setBusy(""));
            }}>{busy === track.identifier ? "Downloading…" : "Use in this film"}</button>
          </div>
        ))}
      </div>
      <MediaList ownerType="project" ownerId={data.project.id} accept={AUDIO} uploadLabel="Add your own music" />
      <p className="section-description">Credit the creator as the licence asks.</p>
    </>
  );
}

export function Audio() {
  const { data, act } = useStudio();
  const [kind, setKind] = useState<Kind>("dialogue");
  const base = `/projects/${data.project.id}/cues`;

  const shotName = (id: string | null) => {
    const shot = data.shots.find((s) => s.id === id);
    if (!shot) return "Whole film";
    const scene = data.scenes.find((s) => s.id === shot.scene_id);
    return `Scene ${scene?.scene_number}, shot ${shot.shot_number}: ${shot.title}`;
  };

  function fields(type: Kind): Field[] {
    const shots = data.shots.map((s): [string, string] => [s.id, shotName(s.id)]);
    const shot: Field = {
      name: "shot_id", label: "Shot", type: "select", nullable: true,
      options: type === "music" ? [["", "Whole film"], ...shots] : shots,
    };
    const timing: Field[] = [
      { name: "start_offset", label: "Start (seconds after the shot begins)", type: "number", min: 0, step: 0.1 },
      { name: "volume", label: "Volume (1 is unchanged)", type: "number", min: 0, step: 0.05 },
    ];
    if (type === "dialogue") {
      return [
        shot,
        {
          name: "character_id", label: "Speaker", type: "select", nullable: true,
          options: [["", "Narrator"], ...data.characters.map((c): [string, string] => [c.id, c.name])],
        },
        { name: "text", label: "Line", type: "textarea", required: true, max: 2000 },
        {
          name: "voice", label: "Voice", type: "select",
          options: [["", "Character's voice"], ...data.voices.map((v): [string, string] => [v, v])],
        },
        { name: "speed", label: "Speed", type: "number", min: 0.5, step: 0.05 },
        ...timing,
      ];
    }
    const length: Field = { name: "seconds", label: "Length in seconds", type: "number", nullable: true };
    if (type === "sfx") {
      return [shot, { name: "text", label: "Describe the sound", type: "textarea", required: true, max: 2000 }, length, ...timing];
    }
    return [
      shot,
      { name: "text", label: "Style and instruments", type: "textarea", required: true, max: 2000 },
      { name: "lyrics", label: "Lyrics (leave empty for instrumental)", type: "textarea", max: 10000 },
      length,
      { name: "bpm", label: "Tempo (BPM)", type: "number", min: 40, nullable: true },
      ...timing,
    ];
  }

  const defaults: Record<Kind, object> = {
    dialogue: { speed: 1, start_offset: 0, volume: 1 },
    sfx: { seconds: 5, start_offset: 0, volume: 0.8 },
    music: { seconds: 60, start_offset: 0, volume: 0.35 },
  };
  const needsShot = kind !== "music" && data.shots.length === 0;

  return (
    <>
      {!data.voicesLoading && !data.voices.length && (
        <p className="section-description">Speech is not set up on the backend, so dialogue cannot be generated yet. See the README.</p>
      )}
      <BatchButton type="cue_audio" label="Generate all missing or outdated audio" />{" "}
      <button
        className="refresh-button"
        onClick={() => void act(() => send(`/projects/${data.project.id}/ambience`, "POST"), "Ambience cues added.")}
      >Add ambience to every scene</button>
      <div className="project-grid">
        {data.cues.map((cue) => (
          <RecordCard
            key={cue.id}
            title={`${LABELS[cue.kind]}: ${cue.text.length > 60 ? `${cue.text.slice(0, 60)}…` : cue.text}`}
            badge={cue.status}
            detail={[
              shotName(cue.shot_id),
              data.characters.find((c) => c.id === cue.character_id)?.name,
              cue.start_offset > 0 && `starts at ${cue.start_offset}s`,
            ].filter(Boolean).join(" · ")}
            fields={fields(cue.kind)}
            record={cue}
            path={`${base}/${cue.id}`}
          >
            <GenerateButton type="cue_audio" targetId={cue.id} label="Generate audio" />
            {cue.character_id && <GenerateButton type="clone_voice" targetId={cue.id} label="Use character's own voice" />}
            <MediaList ownerType="cue" ownerId={cue.id} accept={AUDIO} />
            {cue.kind === "music" && <Tempo cueId={cue.id} />}
          </RecordCard>
        ))}
      </div>

      <FreeMusic />

      <h2>New audio</h2>
      <div className="tabs">
        {(Object.keys(LABELS) as Kind[]).map((k) => (
          <button key={k} className={k === kind ? "active" : ""} aria-pressed={k === kind} onClick={() => setKind(k)}>{LABELS[k]}</button>
        ))}
      </div>
      {needsShot ? (
        <p className="section-description">Add a shot first; dialogue and effects belong to shots.</p>
      ) : (
        <RecordForm
          key={`${kind}-${data.cues.length}-${data.shots.length}`}
          fields={fields(kind)}
          initial={defaults[kind]}
          submitLabel={`Add ${LABELS[kind].toLowerCase()}`}
          onSubmit={(values) => {
            // Leave empty numbers out so the server applies its defaults.
            const body = Object.fromEntries(Object.entries(values).filter(([, v]) => v !== null));
            return act(() => send(base, "POST", { ...body, kind }), "Audio cue added.");
          }}
        />
      )}
    </>
  );
}
