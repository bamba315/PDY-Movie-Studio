"use client";

import { useStudio } from "./shared";

/** The whole film as one strip: each block is a shot, as wide as it is long. */
export function Timeline({ onOpen }: { onOpen: () => void }) {
  const { data } = useStudio();
  const shots = [...data.scenes]
    .sort((a, b) => a.scene_number - b.scene_number)
    .flatMap((scene) =>
      data.shots
        .filter((shot) => shot.scene_id === scene.id)
        .sort((a, b) => a.shot_number - b.shot_number)
        .map((shot) => ({ scene, shot })),
    );

  const has = (owner: string, kind: string) => data.media.some((m) => m.owner_id === owner && m.kind === kind);
  const state = (shotId: string) => {
    if (has(shotId, "video")) return "filmed";
    if (data.panels.some((p) => p.shot_id === shotId && has(p.id, "image"))) return "boarded";
    return "planned";
  };
  const sounded = (shotId: string) => data.cues.some((c) => c.shot_id === shotId && has(c.id, "audio"));

  return (
    <section className="timeline" aria-label="Film timeline">
      {shots.length === 0 ? (
        <p className="hint">No shots yet. Add a scene and its shots to lay out the film.</p>
      ) : (
        <>
          <div className="track">
            {shots.map(({ scene, shot }) => {
              const label = `Scene ${scene.scene_number}, shot ${shot.shot_number}: ${shot.title} (${state(shot.id)})`;
              return (
                <button
                  key={shot.id}
                  className={`clip ${state(shot.id)} ${sounded(shot.id) ? "sounded" : ""}`}
                  style={{ flexGrow: shot.duration_seconds || 5 }}
                  title={label}
                  aria-label={label}
                  onClick={onOpen}
                >
                  <span>{scene.scene_number}.{shot.shot_number}</span>
                </button>
              );
            })}
          </div>
          <ul className="legend">
            <li className="planned">Planned</li>
            <li className="boarded">Storyboarded</li>
            <li className="filmed">Video ready</li>
            <li className="sounded">Has sound</li>
          </ul>
        </>
      )}
    </section>
  );
}
