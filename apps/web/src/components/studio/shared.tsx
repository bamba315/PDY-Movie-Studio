"use client";

import { createContext, useContext, useState } from "react";

import { mediaUrl, send, uploadFile, type Job, type Media, type Studio } from "@/lib/api";

type Actions = {
  data: Studio;
  /** Run a change, show any error, then reload. Resolves true on success. */
  act: (work: () => Promise<unknown>, done?: string) => Promise<boolean>;
};

export const StudioContext = createContext<Actions | null>(null);

export function useStudio() {
  const value = useContext(StudioContext);
  if (!value) throw new Error("useStudio needs a StudioContext");
  return value;
}

export type Field = {
  name: string;
  label: string;
  type?: "text" | "textarea" | "number" | "select";
  /** Plain values, or [value, label] pairs. */
  options?: (string | [string, string])[];
  required?: boolean;
  max?: number;
  min?: number;
  step?: number;
  /** Text the user can pick from or type over. */
  suggestions?: string[];
  /** Send null when left empty. */
  nullable?: boolean;
};
const pair = (option: string | [string, string]): [string, string] =>
  typeof option === "string" ? [option, option.replaceAll("_", " ")] : option;
type Values = Record<string, string | number | null>;

export function RecordForm({ fields, initial = {}, submitLabel, onSubmit, onCancel }: {
  fields: Field[];
  initial?: object;
  submitLabel: string;
  onSubmit: (values: Values) => Promise<boolean>;
  onCancel?: () => void;
}) {
  const start = () =>
    Object.fromEntries(
      fields.map((f) => [
        f.name,
        String((initial as Values)[f.name] ?? (f.options ? pair(f.options[0])[0] : "")),
      ]),
    );
  const [values, setValues] = useState<Record<string, string>>(start);
  const [saving, setSaving] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    const body: Values = {};
    for (const f of fields) {
      const value = values[f.name];
      if (f.type === "number") body[f.name] = value === "" ? null : Number(value);
      else body[f.name] = f.nullable && value === "" ? null : value;
    }
    const saved = await onSubmit(body);
    setSaving(false);
    if (saved) {
      if (onCancel) onCancel();
      else setValues(start());
    }
  }

  return (
    <form className="project-form" onSubmit={submit}>
      {fields.map((f) => {
        const common = {
          value: values[f.name],
          required: f.required,
          onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
            setValues((v) => ({ ...v, [f.name]: e.target.value })),
        };
        return (
          <label key={f.name}>
            {f.label}
            {f.type === "textarea" ? (
              <textarea {...common} rows={3} maxLength={f.max} />
            ) : f.type === "select" ? (
              <select {...common}>
                {f.options?.map(pair).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            ) : (
              <input {...common} type={f.type ?? "text"} min={f.type === "number" ? (f.min ?? 1) : undefined} step={f.step} maxLength={f.max} list={f.suggestions && `list-${f.name}`} />
            )}
            {f.suggestions && (
              <datalist id={`list-${f.name}`}>
                {f.suggestions.map((value) => <option key={value} value={value} />)}
              </datalist>
            )}
          </label>
        );
      })}
      <div className="row">
        <button className="primary-button" disabled={saving}>{saving ? "Saving…" : submitLabel}</button>
        {onCancel && <button type="button" className="text-button" onClick={onCancel}>Cancel</button>}
      </div>
    </form>
  );
}

export function GenerateButton({ type, targetId, label, params }: {
  type: string; targetId: string; label: string; params?: object;
}) {
  const { data, act } = useStudio();
  const job = data.jobs.find((j) => j.type === type && j.target_id === targetId);
  const busy = job && (job.status === "queued" || job.status === "running");
  return (
    <span className="generate">
      <button
        className="refresh-button"
        disabled={busy}
        onClick={() => void act(
          () => send(`/projects/${data.project.id}/jobs`, "POST", { type, target_id: targetId, params }),
          "Job queued.",
        )}
      >
        {busy ? `${job.status}… ${Math.round(job.progress * 100)}%` : label}
      </button>
      {job?.status === "failed" && <span className="job-error">{job.error}</span>}
    </span>
  );
}

export function MediaList({ ownerType, ownerId, accept, uploadLabel = "Upload file" }: {
  ownerType: string; ownerId: string; accept: string; uploadLabel?: string;
}) {
  const { data, act } = useStudio();
  const items = data.media.filter((m) => m.owner_type === ownerType && m.owner_id === ownerId);
  return (
    <div className="media-list">
      {items.map((m) => <MediaItem key={m.id} media={m} />)}
      <label className="upload">
        {uploadLabel}
        <input
          type="file"
          accept={accept}
          onChange={(event) => {
            const input = event.target;
            const file = input.files?.[0];
            if (!file) return;
            void act(() => uploadFile(data.project.id, ownerType, ownerId, file), "File uploaded.")
              .then(() => { input.value = ""; });
          }}
        />
      </label>
    </div>
  );
}

function MediaItem({ media }: { media: Media }) {
  const { data, act } = useStudio();
  const url = mediaUrl(data.project.id, media.id);
  return (
    <figure className="media-item">
      {/* Files come from the local API, so next/image optimisation does not apply. */}
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {media.kind === "image" && <a href={url} target="_blank" rel="noreferrer"><img src={url} alt={media.name} /></a>}
      {media.kind === "video" && <video src={url} controls preload="metadata" />}
      {media.kind === "audio" && <audio src={url} controls preload="none" />}
      <figcaption>
        <a href={url} target="_blank" rel="noreferrer">{media.name}</a>
        <button
          className="text-button danger-text"
          onClick={() => {
            if (window.confirm(`Delete ${media.name}?`)) {
              void act(() => send(`/projects/${data.project.id}/media/${media.id}`, "DELETE"), "File deleted.");
            }
          }}
        >Delete</button>
      </figcaption>
    </figure>
  );
}

export function RecordCard({ title, badge, detail, fields, record, path, children }: {
  title: string; badge?: string; detail?: string; fields: Field[]; record: object; path: string;
  children?: React.ReactNode;
}) {
  const { act } = useStudio();
  const [editing, setEditing] = useState(false);
  return (
    <article className="project-card">
      <div className="project-card-top">
        <h3>{title}</h3>
        {badge && <span className="project-status">{badge.replace("_", " ")}</span>}
      </div>
      {editing ? (
        <RecordForm
          fields={fields}
          initial={record}
          submitLabel="Save changes"
          onCancel={() => setEditing(false)}
          onSubmit={(values) => act(() => send(path, "PATCH", values), "Saved.")}
        />
      ) : (
        <>
          {detail && <p className="project-description">{detail}</p>}
          {children}
          <div className="row">
            <button className="text-button" onClick={() => setEditing(true)}>Edit</button>
            <button
              className="text-button danger-text"
              onClick={() => {
                if (window.confirm(`Delete "${title}" and everything attached to it?`)) {
                  void act(() => send(path, "DELETE"), "Deleted.");
                }
              }}
            >Delete</button>
          </div>
        </>
      )}
    </article>
  );
}

export function BatchButton({ type, label }: { type: string; label: string }) {
  const { data, act } = useStudio();
  const [result, setResult] = useState("");
  return (
    <span className="generate">
      <button
        className="primary-button"
        onClick={() => void act(async () => {
          const batch = await send<{ created: Job[]; skipped: { reason: string }[] }>(
            `/projects/${data.project.id}/jobs/batch`, "POST", { type },
          );
          setResult(
            `${batch.created.length} queued` +
            (batch.skipped.length ? `, ${batch.skipped.length} skipped: ${batch.skipped[0].reason}` : ""),
          );
        })}
      >{label}</button>
      {result && <span className="section-description">{result}</span>}
    </span>
  );
}
