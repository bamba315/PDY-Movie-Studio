"use client";

import { Box, Film, Image as ImageIcon, LayoutGrid, List, Music } from "lucide-react";
import { useState } from "react";

import { uploadFile, type Media } from "@/lib/api";
import { fileUrl } from "./cut";
import { useStudio } from "./shared";

const FILTERS = ["all", "image", "video", "audio", "model"] as const;
const ICONS = { image: ImageIcon, video: Film, audio: Music, model: Box };

/** The bin: every file in the production. Music added here plays under the whole film. */
export function Library({ selected, onSelect }: { selected?: string; onSelect: (media: Media) => void }) {
  const { data, act } = useStudio();
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("all");
  const [view, setView] = useState<"frames" | "list">("frames");
  const [search, setSearch] = useState("");
  const items = data.media
    .filter((m) => (filter === "all" || m.kind === filter) && m.name.toLowerCase().includes(search.toLowerCase()))
    .reverse();

  return (
    <>
      <div className="bin-tools">
        <select aria-label="Show" value={filter} onChange={(e) => setFilter(e.target.value as typeof filter)}>
          {FILTERS.map((name) => <option key={name} value={name}>{name === "all" ? "All files" : name}</option>)}
        </select>
        <input type="search" aria-label="Find in bin" placeholder="Find" value={search} onChange={(e) => setSearch(e.target.value)} />
        <button aria-label="Frame view" aria-pressed={view === "frames"} onClick={() => setView("frames")}><LayoutGrid size={14} /></button>
        <button aria-label="List view" aria-pressed={view === "list"} onClick={() => setView("list")}><List size={14} /></button>
        <label className="import">
          Import music
          <input
            type="file" accept=".wav,.mp3,.flac,.ogg,.m4a"
            onChange={(event) => {
              const input = event.target;
              const file = input.files?.[0];
              if (!file) return;
              void act(() => uploadFile(data.project.id, "project", data.project.id, file), "Music added.")
                .then(() => { input.value = ""; });
            }}
          />
        </label>
      </div>

      {!items.length && <p className="hint">No files yet. Generate a shot or import music.</p>}
      {view === "frames" ? (
        <div className="thumbs">
          {items.map((m) => (
            <button className={`thumb ${selected === m.id ? "selected" : ""}`} key={m.id} title={m.name} onClick={() => onSelect(m)}>
              <span className="picture">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                {m.kind === "image" && <img src={fileUrl(data, m)} alt="" loading="lazy" />}
                {m.kind === "video" && <video src={fileUrl(data, m)} preload="metadata" muted />}
                {m.kind === "audio" && <Music size={22} />}
                {m.kind === "model" && <Box size={22} />}
              </span>
              {m.name}
            </button>
          ))}
        </div>
      ) : (
        <table className="bin-list">
          <thead><tr><th>Name</th><th>Type</th><th>Size</th><th>Created</th></tr></thead>
          <tbody>
            {items.map((m) => {
              const Icon = ICONS[m.kind];
              return (
                <tr key={m.id} className={selected === m.id ? "selected" : ""}>
                  <td><button onClick={() => onSelect(m)}><Icon size={13} /> {m.name}</button></td>
                  <td>{m.kind}</td>
                  <td>{(m.size_bytes / 1e6).toFixed(1)} MB</td>
                  <td>{new Date(m.created_at).toLocaleString([], { dateStyle: "short", timeStyle: "short" })}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </>
  );
}
