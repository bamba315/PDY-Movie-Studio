"use client";

import { Music } from "lucide-react";
import { useState } from "react";

import { send, type Media } from "@/lib/api";
import { fileUrl, framecode } from "./cut";
import { useStudio } from "./shared";

/** The source monitor: look at a file from the bin before or after it is in the film. */
export function Source({ media }: { media?: Media }) {
  const { data, act } = useStudio();
  const [detail, setDetail] = useState({ id: "", text: "" });
  const shown = media && data.media.find((m) => m.id === media.id);
  const note = (text: string) => shown && setDetail({ id: shown.id, text });

  return (
    <section className="monitor" aria-label="Source monitor">
      <header className="window-title">Source {shown && <span>{shown.name}</span>}</header>
      <div className="screen">
        {!shown && <p>Click a file in the bin to view it here.</p>}
        {shown?.kind === "image" && (
          // Files come from the local API, so next/image optimisation does not apply.
          // eslint-disable-next-line @next/next/no-img-element
          <img key={shown.id} src={fileUrl(data, shown)} alt={shown.name}
            onLoad={(e) => note(`${e.currentTarget.naturalWidth} × ${e.currentTarget.naturalHeight}`)} />
        )}
        {shown?.kind === "video" && (
          <video key={shown.id} src={fileUrl(data, shown)} controls
            onLoadedMetadata={(e) => note(`${e.currentTarget.videoWidth} × ${e.currentTarget.videoHeight} · ${framecode(e.currentTarget.duration)}`)} />
        )}
        {shown?.kind === "audio" && (
          <div className="audio-source">
            <Music size={42} />
            <audio key={shown.id} src={fileUrl(data, shown)} controls
              onLoadedMetadata={(e) => note(framecode(e.currentTarget.duration))} />
          </div>
        )}
        {shown?.kind === "model" && <p>3D scene file. Render it from the shot in the inspector.</p>}
      </div>
      {shown && (
        <footer className="source-info">
          <span>{shown.kind}</span>
          <span>{detail.id === shown.id ? detail.text : ""}</span>
          <span>{(shown.size_bytes / 1e6).toFixed(1)} MB</span>
          <a href={fileUrl(data, shown)} target="_blank" rel="noreferrer">Open</a>
          <button className="text-button danger-text" onClick={() => {
            if (window.confirm(`Delete ${shown.name}?`)) {
              void act(() => send(`/projects/${data.project.id}/media/${shown.id}`, "DELETE"), "File deleted.");
            }
          }}>Delete</button>
        </footer>
      )}
    </section>
  );
}
