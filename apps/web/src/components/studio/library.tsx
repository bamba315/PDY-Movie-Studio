"use client";

import { Music, Box } from "lucide-react";
import { useState } from "react";

import { send, uploadFile, type Media } from "@/lib/api";
import { fileUrl } from "./cut";
import { useStudio } from "./shared";

const FILTERS = ["all", "image", "video", "audio"] as const;

/** Every file in the production. Music added here plays under the whole film. */
export function Library() {
  const { data, act } = useStudio();
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("all");
  const [open, setOpen] = useState<Media | null>(null);
  const items = data.media.filter((m) => filter === "all" || m.kind === filter).reverse();
  const shown = open && data.media.some((m) => m.id === open.id) ? open : null;

  return (
    <>
      <div className="segmented">
        {FILTERS.map((name) => (
          <button key={name} className={name === filter ? "active" : ""} aria-pressed={name === filter} onClick={() => setFilter(name)}>{name}</button>
        ))}
      </div>

      {shown && (
        <figure className="media-item viewer">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          {shown.kind === "image" && <img src={fileUrl(data, shown)} alt={shown.name} />}
          {shown.kind === "video" && <video src={fileUrl(data, shown)} controls autoPlay />}
          {shown.kind === "audio" && <audio src={fileUrl(data, shown)} controls autoPlay />}
          <figcaption>
            <a href={fileUrl(data, shown)} target="_blank" rel="noreferrer">Open {shown.name}</a>
            <button
              className="text-button danger-text"
              onClick={() => {
                if (window.confirm(`Delete ${shown.name}?`)) {
                  void act(() => send(`/projects/${data.project.id}/media/${shown.id}`, "DELETE"), "File deleted.");
                }
              }}
            >Delete</button>
          </figcaption>
        </figure>
      )}

      <div className="thumbs">
        <label className="thumb import">
          <span aria-hidden="true">+</span>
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
        {items.map((m) => (
          <button className={`thumb ${shown?.id === m.id ? "selected" : ""}`} key={m.id} onClick={() => setOpen(m)}>
            <span className="picture">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              {m.kind === "image" && <img src={fileUrl(data, m)} alt="" loading="lazy" />}
              {m.kind === "video" && <video src={fileUrl(data, m)} preload="metadata" muted />}
              {m.kind === "audio" && <Music size={26} />}
              {m.kind === "model" && <Box size={26} />}
            </span>
            {m.name}
          </button>
        ))}
      </div>
    </>
  );
}
