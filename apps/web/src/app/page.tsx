"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Brand, Engine } from "@/components/studio/chrome";
import { Idea } from "@/components/studio/idea";
import { RecordForm } from "@/components/studio/shared";
import { request, send, type Project } from "@/lib/api";

export default function Dashboard() {
  const [projects, setProjects] = useState<Project[] | null>(null);
  const [error, setError] = useState("");
  const [showForm, setShowForm] = useState(false);
  const router = useRouter();

  const load = useCallback(
    () =>
      request<Project[]>("/projects")
        .then((list) => {
          setProjects(list);
          setError("");
        })
        .catch((reason: Error) => setError(reason.message)),
    [],
  );

  useEffect(() => {
    void load();
  }, [load]);

  async function run(work: () => Promise<unknown>) {
    try {
      await work();
      await load();
      return true;
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Something went wrong.");
      return false;
    }
  }

  return (
    <main className="home">
      <header className="appbar">
        <Brand />
        <Engine />
      </header>

      <div className="page">
        <div className="page-head">
          <div>
            <h1>Productions</h1>
            <p className="hint">{projects ? `${projects.length} in this studio` : "Loading…"}</p>
          </div>
          <button className="primary-button" onClick={() => setShowForm(!showForm)}>
            {showForm ? "Close" : "New production"}
          </button>
        </div>

        {error && <div className="message error-message">{error}</div>}

        <Idea
          onStart={(prompt, minutes, look) => run(async () => {
            const project = await send<Project>("/projects", "POST", {
              title: prompt.length > 60 ? `${prompt.slice(0, 57)}...` : prompt,
              ...look,
            });
            await send(`/projects/${project.id}/jobs`, "POST", {
              type: "story", target_id: project.id, params: { prompt, minutes },
            });
            router.push(`/studio?id=${project.id}`);
          })}
        />

        {showForm && (
          <RecordForm
            fields={[
              { name: "title", label: "Title", required: true, max: 150 },
              { name: "genre", label: "Genre", max: 80 },
              { name: "description", label: "Logline", type: "textarea", max: 5000 },
            ]}
            submitLabel="Create production"
            onCancel={() => setShowForm(false)}
            onSubmit={(values) => run(() => send("/projects", "POST", values))}
          />
        )}

        {projects?.length === 0 && !showForm && (
          <div className="empty">
            <h2>Roll the first one</h2>
            <p>A production holds its script, cast, shots, sound and finished film.</p>
          </div>
        )}

        <div className="slates">
          {projects?.map((project) => (
            <article className="slate" key={project.id}>
              <Link className="slate-frame" href={`/studio?id=${project.id}`} aria-label={`Open ${project.title}`}>
                <span>{project.genre || "Unsorted"}</span>
                <strong>{project.title}</strong>
              </Link>
              <p>{project.description || "No logline yet."}</p>
              <footer>
                <span className="chip">{project.status.replace("_", " ")}</span>
                <time>{new Date(project.updated_at).toLocaleDateString()}</time>
                <button
                  className="text-button danger-text"
                  onClick={() => {
                    if (window.confirm(`Delete "${project.title}"? This cannot be undone.`)) {
                      void run(() => send(`/projects/${project.id}`, "DELETE"));
                    }
                  }}
                >Delete</button>
              </footer>
            </article>
          ))}
        </div>
      </div>
    </main>
  );
}
