"use client";

import { useCallback, useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000";
const API_PREFIX = "/api/v1";

type Project = {
  id: string;
  title: string;
  description: string;
  genre: string;
  status: string;
  created_at: string;
  updated_at: string;
};

type MusicResult = {
  identifier: string;
  title: string;
  description: string;
  creator: string;
  license_url: string;
};

type ServiceStatus = {
  connected?: boolean;
  message?: string;
  environment?: string;
};

type VideoJob = {
  job_id: string;
  status: "queued" | "downloading" | "running" | "completed" | "failed";
  error?: string;
};

export default function Dashboard() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);
  const [comfyOnline, setComfyOnline] = useState<boolean | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [selectedProject, setSelectedProject] = useState<Project | null>(null);
  const [videoPrompt, setVideoPrompt] = useState("");
  const [videoSize, setVideoSize] = useState("1280*704");
  const [videoJob, setVideoJob] = useState<VideoJob | null>(null);
  const [videoGenerating, setVideoGenerating] = useState(false);
  const [directorRequest, setDirectorRequest] = useState("");
  const [directorPlan, setDirectorPlan] = useState("");
  const [directorPlanning, setDirectorPlanning] = useState(false);
  const [musicQuery, setMusicQuery] = useState("");
  const [musicResults, setMusicResults] = useState<MusicResult[]>([]);
  const [musicSelected, setMusicSelected] = useState<{ identifier: string; file_name: string } | null>(null);
  const [musicBeat, setMusicBeat] = useState<{ bpm: number; first_downbeat: number } | null>(null);
  const [musicLoading, setMusicLoading] = useState(false);
  const [lipVideo, setLipVideo] = useState<File | null>(null);
  const [lipAudio, setLipAudio] = useState<File | null>(null);
  const [lipOutput, setLipOutput] = useState("");
  const [lipLoading, setLipLoading] = useState(false);
  const [portraitSource, setPortraitSource] = useState<File | null>(null);
  const [portraitDriving, setPortraitDriving] = useState<File | null>(null);
  const [portraitOutput, setPortraitOutput] = useState("");
  const [portraitLoading, setPortraitLoading] = useState(false);
  const [identityReference, setIdentityReference] = useState<File | null>(null);
  const [identityTarget, setIdentityTarget] = useState<File | null>(null);
  const [identityOutput, setIdentityOutput] = useState("");
  const [identityLoading, setIdentityLoading] = useState(false);
  const [voiceText, setVoiceText] = useState("");
  const [voiceReference, setVoiceReference] = useState<File | null>(null);
  const [voiceOutput, setVoiceOutput] = useState("");
  const [voiceLoading, setVoiceLoading] = useState(false);
  const [qualityFile, setQualityFile] = useState<File | null>(null);
  const [qualityResult, setQualityResult] = useState("");
  const [qualityLoading, setQualityLoading] = useState(false);

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [genre, setGenre] = useState("");

  const loadProjects = useCallback(async () => {
    try {
      const response = await fetch(`${API}${API_PREFIX}/projects`, {
        cache: "no-store",
      });

      if (!response.ok) throw new Error("Could not load productions.");

      const data: Project[] = await response.json();
      setProjects(data);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load projects.");
    } finally {
      setLoading(false);
    }
  }, []);

  const generateVideo = async () => {
    if (!videoPrompt.trim()) {
      setError("Enter a video prompt.");
      return;
    }
    setVideoGenerating(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(`${API}${API_PREFIX}/videos/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          prompt: videoPrompt.trim(),
          size: videoSize,
          music_identifier: musicSelected?.identifier || "",
          music_file_name: musicSelected?.file_name || "",
          music_start_seconds: musicBeat?.first_downbeat || 0,
        }),
      });
      if (!response.ok) throw new Error("Could not start video generation.");
      setVideoJob(await response.json());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Video generation failed.");
      setVideoGenerating(false);
    }
  };

  const planMovie = async () => {
    if (!directorRequest.trim()) {
      setError("Enter a movie idea.");
      return;
    }
    setDirectorPlanning(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(`${API}${API_PREFIX}/director/plan`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ request: directorRequest.trim() }),
      });
      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Could not create a movie plan.");
      }
      setDirectorPlan(JSON.stringify(await response.json(), null, 2));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Movie planning failed.");
    } finally {
      setDirectorPlanning(false);
    }
  };

  const searchMusic = async () => {
    if (!musicQuery.trim()) return;
    setMusicLoading(true);
    setError("");
    try {
      const response = await fetch(`${API}${API_PREFIX}/music/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: musicQuery.trim() }),
      });
      if (!response.ok) throw new Error("Music search failed.");
      const data = await response.json();
      setMusicResults(data.results || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Music search failed.");
    } finally {
      setMusicLoading(false);
    }
  };

  const downloadMusic = async (identifier: string, fileName: string) => {
    setMusicLoading(true);
    setError("");
    try {
      const response = await fetch(`${API}${API_PREFIX}/music/download`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ identifier, file_name: fileName }),
      });
      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Music download failed.");
      }
      const data = await response.json();
      setMusicSelected({ identifier: data.identifier, file_name: data.file_name });
      setNotice("Music downloaded. Analyze beats before generating.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Music download failed.");
    } finally {
      setMusicLoading(false);
    }
  };

  const analyzeMusic = async () => {
    if (!musicSelected) return;
    setMusicLoading(true);
    setError("");
    try {
      const response = await fetch(`${API}${API_PREFIX}/music/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(musicSelected),
      });
      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Beat analysis failed.");
      }
      setMusicBeat(await response.json());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Beat analysis failed.");
    } finally {
      setMusicLoading(false);
    }
  };

  const generateLipSync = async () => {
    if (!lipVideo || !lipAudio) {
      setError("Choose a face video and audio file.");
      return;
    }
    setLipLoading(true);
    setError("");
    setNotice("");
    const form = new FormData();
    form.append("video", lipVideo);
    form.append("audio", lipAudio);
    try {
      const response = await fetch(`${API}${API_PREFIX}/lipsync/generate`, {
        method: "POST",
        body: form,
      });
      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Lip sync failed.");
      }
      const data = await response.json();
      setLipOutput(data.job_id);
      setNotice("Lip sync completed.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Lip sync failed.");
    } finally {
      setLipLoading(false);
    }
  };

  const generatePortrait = async () => {
    if (!portraitSource || !portraitDriving) {
      setError("Choose a portrait source and expression driving video.");
      return;
    }
    setPortraitLoading(true);
    setError("");
    setNotice("");
    const form = new FormData();
    form.append("source", portraitSource);
    form.append("driving", portraitDriving);
    try {
      const response = await fetch(`${API}${API_PREFIX}/portrait/generate`, {
        method: "POST",
        body: form,
      });
      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Portrait animation failed.");
      }
      const data = await response.json();
      setPortraitOutput(data.job_id);
      setNotice("Portrait animation completed.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Portrait animation failed.");
    } finally {
      setPortraitLoading(false);
    }
  };

  const generateIdentity = async () => {
    if (!identityReference || !identityTarget) {
      setError("Choose a character reference face and target video.");
      return;
    }
    setIdentityLoading(true);
    setError("");
    setNotice("");
    const form = new FormData();
    form.append("reference", identityReference);
    form.append("target", identityTarget);
    try {
      const response = await fetch(`${API}${API_PREFIX}/identity/generate`, {
        method: "POST",
        body: form,
      });
      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Identity consistency failed.");
      }
      const data = await response.json();
      setIdentityOutput(data.job_id);
      setNotice("Character identity applied.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Identity consistency failed.");
    } finally {
      setIdentityLoading(false);
    }
  };

  const generateVoice = async () => {
    if (!voiceText.trim() || !voiceReference) {
      setError("Enter dialogue and choose a reference voice.");
      return;
    }
    setVoiceLoading(true);
    setError("");
    setNotice("");
    const form = new FormData();
    form.append("text", voiceText.trim());
    form.append("reference", voiceReference);
    try {
      const response = await fetch(`${API}${API_PREFIX}/voice/generate`, {
        method: "POST",
        body: form,
      });
      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Voice generation failed.");
      }
      const data = await response.json();
      setVoiceOutput(data.job_id);
      setNotice("Voice dialogue generated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Voice generation failed.");
    } finally {
      setVoiceLoading(false);
    }
  };

  const analyzeQuality = async () => {
    if (!qualityFile) {
      setError("Choose a generated video.");
      return;
    }
    setQualityLoading(true);
    setError("");
    setNotice("");
    const form = new FormData();
    form.append("video", qualityFile);
    try {
      const response = await fetch(`${API}${API_PREFIX}/quality/analyze`, {
        method: "POST",
        body: form,
      });
      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Quality analysis failed.");
      }
      setQualityResult(JSON.stringify(await response.json(), null, 2));
      setNotice("Quality analysis completed.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Quality analysis failed.");
    } finally {
      setQualityLoading(false);
    }
  };

  useEffect(() => {
    if (!videoJob || videoJob.status === "completed" || videoJob.status === "failed") {
      if (videoJob?.status === "completed" || videoJob?.status === "failed") {
        setVideoGenerating(false);
      }
      return;
    }
    const timer = window.setTimeout(async () => {
      const response = await fetch(`${API}${API_PREFIX}/videos/jobs/${videoJob.job_id}`);
      if (response.ok) setVideoJob(await response.json());
    }, 2500);
    return () => window.clearTimeout(timer);
  }, [videoJob]);

  const checkServices = useCallback(async () => {
    try {
      const response = await fetch(`${API}${API_PREFIX}/health`, {
        cache: "no-store",
      });
      setBackendOnline(response.ok);
    } catch {
      setBackendOnline(false);
    }

    try {
      const response = await fetch(`${API}${API_PREFIX}/engines/comfyui/status`, {
        cache: "no-store",
      });
      if (!response.ok) throw new Error();
      const data: ServiceStatus = await response.json();
      setComfyOnline(Boolean(data.connected));
    } catch {
      setComfyOnline(false);
    }
  }, []);

  useEffect(() => {
    void loadProjects();
    void checkServices();

    const timer = setInterval(() => {
      void checkServices();
    }, 10000);

    return () => clearInterval(timer);
  }, [loadProjects, checkServices]);

  async function createProject(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!title.trim()) return;

    setSaving(true);
    setError("");
    setNotice("");

    try {
      const response = await fetch(`${API}${API_PREFIX}/projects`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: title.trim(),
          description: description.trim(),
          genre: genre.trim(),
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not create project.");
      }

      setTitle("");
      setDescription("");
      setGenre("");
      setShowForm(false);
      setNotice("Production created successfully.");
      await loadProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Project creation failed.");
    } finally {
      setSaving(false);
    }
  }

  async function deleteProject(project: Project) {
    if (!window.confirm(`Delete "${project.title}"? This cannot be undone.`)) return;

    setError("");
    setNotice("");

    try {
      const response = await fetch(
        `${API}${API_PREFIX}/projects/${project.id}`,
        { method: "DELETE" }
      );

      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Could not delete project.");
      }

      if (selectedProject?.id === project.id) setSelectedProject(null);

      setNotice("Production deleted.");
      await loadProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    }
  }

  function formatDate(value: string) {
    return new Date(value).toLocaleDateString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  }

  return (
    <main className="dashboard">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">P</div>
          <div><strong>PDY</strong><span>MOVIE STUDIO</span></div>
        </div>

        <div className="sidebar-label">WORKSPACE</div>
        <nav className="navigation">
          <a className="nav-link active" href="#overview"><span>▦</span> Overview</a>
          <a className="nav-link" href="#productions"><span>▣</span> Productions</a>
          <a className="nav-link" href="#workflow"><span>⌘</span> Workflow</a>
          <a className="nav-link" href="#engines"><span>◈</span> AI Engines</a>
        </nav>

        <div className="sidebar-bottom">
          <div className="sidebar-label">SYSTEM</div>
          <div className="sidebar-system"><span className="system-indicator" /> Development environment</div>
          <div className="sidebar-version">PDY Movie Studio · v0.1.0</div>
        </div>
      </aside>

      <section className="main-area">
        <header className="topbar">
          <div className="breadcrumb">Workspace <span>/</span> Overview</div>
          <div className="topbar-right">
            <span className="environment-tag">LOCAL DEVELOPMENT</span>
            <div className="avatar">PD</div>
          </div>
        </header>

        <div className="content">
          <section className="welcome" id="overview">
            <div>
              <div className="eyebrow">YOUR CREATIVE WORKSPACE</div>
              <h1>Welcome to <span>PDY Movie Studio.</span></h1>
              <p>Your production environment for building animated films with AI.</p>
            </div>
            <button className="refresh-button" onClick={() => { void loadProjects(); void checkServices(); }}>
              ↻ Refresh system
            </button>
          </section>

          <section className="section" id="music">
            <div className="eyebrow">FREE MUSIC SEARCH</div>
            <h2>Search licensed music</h2>
            <p className="section-description">Searches Internet Archive audio with CC/public-domain licenses. Copyrighted tracks are not automatically downloaded.</p>
            <div className="video-form">
              <label htmlFor="music-query">Music search</label>
              <input id="music-query" value={musicQuery} onChange={(event) => setMusicQuery(event.target.value)} />
              <button className="primary-button" disabled={musicLoading} onClick={() => void searchMusic()}>
                {musicLoading ? "Searching..." : "Search music"}
              </button>
            </div>
            <div className="music-results">
              {musicResults.map((item) => (
                <article className="music-result" key={item.identifier}>
                  <strong>{item.title || item.identifier}</strong>
                  <span>{item.creator}</span>
                  <a href={item.license_url} target="_blank" rel="noreferrer">License</a>
                  <button onClick={() => void downloadMusic(item.identifier, "")}>Download item</button>
                </article>
              ))}
            </div>
            {musicSelected && (
              <div className="video-status">
                <strong>Selected:</strong> {musicSelected.identifier}/{musicSelected.file_name}
                <button className="primary-button" disabled={musicLoading} onClick={() => void analyzeMusic()}>
                  Analyze beats
                </button>
                {musicBeat && <p>BPM: {musicBeat.bpm} · First downbeat: {musicBeat.first_downbeat}s</p>}
              </div>
            )}
          </section>

          <section className="section" id="lipsync">
            <div className="eyebrow">MUSEtalk LIP SYNC</div>
            <h2>Sync dialogue to a face video</h2>
            <p className="section-description">The first run downloads MuseTalk weights. Use a clear face video and a WAV/MP3 dialogue file.</p>
            <div className="video-form">
              <label htmlFor="lip-video">Face video</label>
              <input id="lip-video" type="file" accept="video/mp4,image/*" onChange={(event) => setLipVideo(event.target.files?.[0] || null)} />
              <label htmlFor="lip-audio">Dialogue audio</label>
              <input id="lip-audio" type="file" accept="audio/*" onChange={(event) => setLipAudio(event.target.files?.[0] || null)} />
              <button className="primary-button" disabled={lipLoading} onClick={() => void generateLipSync()}>
                {lipLoading ? "Generating lip sync..." : "Generate lip sync"}
              </button>
            </div>
            {lipOutput && (
              <video controls src={`${API}${API_PREFIX}/lipsync/file/${lipOutput}`} />
            )}
          </section>

          <section className="section" id="portrait">
            <div className="eyebrow">LIVEPORTRAIT EXPRESSIONS</div>
            <h2>Animate facial expressions and blinks</h2>
            <p className="section-description">A portrait image is driven by a reference face video. The first run downloads LivePortrait weights.</p>
            <div className="video-form">
              <label htmlFor="portrait-source">Portrait image</label>
              <input id="portrait-source" type="file" accept="image/*" onChange={(event) => setPortraitSource(event.target.files?.[0] || null)} />
              <label htmlFor="portrait-driving">Expression driving video</label>
              <input id="portrait-driving" type="file" accept="video/mp4" onChange={(event) => setPortraitDriving(event.target.files?.[0] || null)} />
              <button className="primary-button" disabled={portraitLoading} onClick={() => void generatePortrait()}>
                {portraitLoading ? "Animating portrait..." : "Animate portrait"}
              </button>
            </div>
            {portraitOutput && (
              <video controls src={`${API}${API_PREFIX}/portrait/file/${portraitOutput}`} />
            )}
          </section>

          <section className="section" id="identity">
            <div className="eyebrow">CHARACTER IDENTITY</div>
            <h2>Keep a character face consistent</h2>
            <p className="section-description">Upload a clear reference face and a generated target video. FaceFusion applies the reference identity to the target clip.</p>
            <div className="video-form">
              <label htmlFor="identity-reference">Reference face</label>
              <input id="identity-reference" type="file" accept="image/*" onChange={(event) => setIdentityReference(event.target.files?.[0] || null)} />
              <label htmlFor="identity-target">Target video</label>
              <input id="identity-target" type="file" accept="video/mp4" onChange={(event) => setIdentityTarget(event.target.files?.[0] || null)} />
              <button className="primary-button" disabled={identityLoading} onClick={() => void generateIdentity()}>
                {identityLoading ? "Applying identity..." : "Apply character identity"}
              </button>
            </div>
            {identityOutput && (
              <video controls src={`${API}${API_PREFIX}/identity/file/${identityOutput}`} />
            )}
          </section>

          <section className="section" id="voice">
            <div className="eyebrow">OPENVOICE DIALOGUE</div>
            <h2>Generate cloned character dialogue</h2>
            <p className="section-description">Upload a short clear reference voice and enter dialogue. OpenVoice clones the tone and speaks the text in English.</p>
            <div className="video-form">
              <label htmlFor="voice-text">Dialogue</label>
              <textarea id="voice-text" value={voiceText} onChange={(event) => setVoiceText(event.target.value)} maxLength={5000} />
              <label htmlFor="voice-reference">Reference voice</label>
              <input id="voice-reference" type="file" accept="audio/*" onChange={(event) => setVoiceReference(event.target.files?.[0] || null)} />
              <button className="primary-button" disabled={voiceLoading} onClick={() => void generateVoice()}>
                {voiceLoading ? "Generating voice..." : "Generate dialogue"}
              </button>
            </div>
            {voiceOutput && (
              <audio controls src={`${API}${API_PREFIX}/voice/file/${voiceOutput}`} />
            )}
          </section>

          <section className="section" id="editor">
            <div className="eyebrow">OPENCUT TIMELINE</div>
            <h2>Edit and export the movie</h2>
            <p className="section-description">OpenCut provides a local timeline for arranging generated clips, trimming, transitions, music, captions, and final export. Import generated MP4 files from the app.</p>
            <a className="primary-button" href="http://127.0.0.1:5173/editor" target="_blank" rel="noreferrer">Open OpenCut editor</a>
          </section>

          <section className="section" id="quality">
            <div className="eyebrow">AUTOMATIC QUALITY CHECK</div>
            <h2>Check a generated video</h2>
            <p className="section-description">Checks sampled frames for black frames, flicker, and missing faces. A review result should be rerendered or repaired.</p>
            <div className="video-form">
              <label htmlFor="quality-video">Generated MP4</label>
              <input id="quality-video" type="file" accept="video/mp4" onChange={(event) => setQualityFile(event.target.files?.[0] || null)} />
              <button className="primary-button" disabled={qualityLoading} onClick={() => void analyzeQuality()}>
                {qualityLoading ? "Analyzing..." : "Analyze quality"}
              </button>
            </div>
            {qualityResult && <pre className="director-plan">{qualityResult}</pre>}
          </section>

          {error && <div className="message error-message">{error}</div>}
          {notice && <div className="message success-message">{notice}</div>}

          <section className="metrics">
            <article className="metric-card">
              <div className="metric-heading">PRODUCTIONS <span>▣</span></div>
              <div className="metric-value">{projects.length}</div>
              <div className="metric-note">Saved movie projects</div>
            </article>
            <article className="metric-card">
              <div className="metric-heading">AI ENGINES <span>◈</span></div>
              <div className="metric-value">1</div>
              <div className="metric-note">ComfyUI integration configured</div>
            </article>
            <article className="metric-card">
              <div className="metric-heading">GPU WORKERS <span>▤</span></div>
              <div className="metric-value">0</div>
              <div className="metric-note">No remote GPU workers running</div>
            </article>
          </section>

          <section className="section" id="productions">
            <div className="section-heading">
              <div>
                <div className="eyebrow">PROJECT MANAGEMENT</div>
                <h2>Your productions</h2>
                <p>Create and manage your movie projects.</p>
              </div>
              <button className="primary-button" onClick={() => setShowForm(!showForm)}>
                {showForm ? "Close form" : "+ New production"}
              </button>
            </div>

            {showForm && (
              <form className="project-form" onSubmit={createProject}>
                <h3>Create a production</h3>

                <label htmlFor="project-title">Production title</label>
                <input
                  id="project-title"
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                  placeholder="Enter your movie title"
                  maxLength={150}
                  required
                />

                <label htmlFor="project-genre">Genre</label>
                <input
                  id="project-genre"
                  value={genre}
                  onChange={(event) => setGenre(event.target.value)}
                  placeholder="e.g. Animation, Adventure, Fantasy"
                  maxLength={80}
                />

                <label htmlFor="project-description">Description</label>
                <textarea
                  id="project-description"
                  value={description}
                  onChange={(event) => setDescription(event.target.value)}
                  placeholder="Describe the movie concept..."
                  maxLength={5000}
                  rows={4}
                />

                <button className="primary-button" type="submit" disabled={saving}>
                  {saving ? "Creating..." : "Create production"}
                </button>
              </form>
            )}

            {loading ? (
              <div className="empty-state"><p>Loading productions...</p></div>
            ) : projects.length === 0 ? (
              <div className="empty-state">
                <div className="empty-icon">▣</div>
                <h3>No productions yet</h3>
                <p>Create your first movie project to begin building your production.</p>
              </div>
            ) : (
              <div className="project-grid">
                {projects.map((project) => (
                  <article className="project-card" key={project.id}>
                    <div className="project-card-top">
                      <span className="project-symbol">▶</span>
                      <span className="project-status">{project.status}</span>
                    </div>
                    <h3>{project.title}</h3>
                    <p className="project-genre">{project.genre || "Genre not specified"}</p>
                    <p className="project-description">
                      {project.description || "No project description added."}
                    </p>
                    <div className="project-card-footer">
                      <span>Created {formatDate(project.created_at)}</span>
                      <div>
                        <button className="text-button" onClick={() => setSelectedProject(project)}>View</button>
                        <button className="text-button danger-text" onClick={() => void deleteProject(project)}>Delete</button>
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>

          {selectedProject && (
            <section className="section project-details">
              <div className="section-heading">
                <div>
                  <div className="eyebrow">PRODUCTION DETAILS</div>
                  <h2>{selectedProject.title}</h2>
                </div>
                <button className="refresh-button" onClick={() => setSelectedProject(null)}>Close details</button>
              </div>
              <div className="details-panel">
                <p><strong>Project ID:</strong> {selectedProject.id}</p>
                <p><strong>Genre:</strong> {selectedProject.genre || "Not specified"}</p>
                <p><strong>Status:</strong> {selectedProject.status}</p>
                <p><strong>Created:</strong> {formatDate(selectedProject.created_at)}</p>
                <p><strong>Description:</strong> {selectedProject.description || "No description provided."}</p>
              </div>
            </section>
          )}

          <section className="section" id="workflow">
            <div className="eyebrow">PRODUCTION PIPELINE</div>
            <h2>Creative workflow</h2>
            <p className="section-description">The planned stages of the movie production pipeline.</p>
            <div className="workflow-grid">
              {[
                ["01", "Story development", "Screenplay, characters and story structure"],
                ["02", "Pre-production", "Storyboards, scenes and shot planning"],
                ["03", "AI generation", "Visual generation and animation"],
                ["04", "Post-production", "Audio, editing and final rendering"],
              ].map(([number, heading, description]) => (
                <article className="workflow-card" key={number}>
                  <span className="workflow-number">{number}</span>
                  <h3>{heading}</h3>
                  <p>{description}</p>
                  <span className="planned-tag">PLANNED</span>
                </article>
              ))}
            </div>
          </section>

          <section className="section" id="generate">
            <div className="eyebrow">WAN2.2 VIDEO GENERATION</div>
            <h2>Generate a video</h2>
            <p className="section-description">The first generation downloads the TI2V-5B checkpoint. This can take time and requires a CUDA-capable NVIDIA GPU.</p>
            <div className="video-form">
              <label htmlFor="video-prompt">Prompt</label>
              <textarea id="video-prompt" value={videoPrompt} onChange={(event) => setVideoPrompt(event.target.value)} maxLength={5000} />
              <label htmlFor="video-size">Resolution</label>
              <select id="video-size" value={videoSize} onChange={(event) => setVideoSize(event.target.value)}>
                <option value="1280*704">720P · 1280×704</option>
                <option value="832*480">480P · 832×480</option>
              </select>
              <button className="primary-button" disabled={videoGenerating} onClick={() => void generateVideo()}>
                {videoGenerating ? "Generating..." : "Generate video"}
              </button>
            </div>
            {videoJob && (
              <div className="video-status">
                <strong>Status:</strong> {videoJob.status}
                {videoJob.error && <p>{videoJob.error}</p>}
                {videoJob.status === "completed" && (
                  <video controls src={`${API}${API_PREFIX}/videos/jobs/${videoJob.job_id}/file`} />
                )}
              </div>
            )}
          </section>

          <section className="section" id="director">
            <div className="eyebrow">LOCAL MOVIE DIRECTOR</div>
            <h2>Describe the movie</h2>
            <p className="section-description">The first plan uses a local Qwen GGUF model. No paid AI API is used.</p>
            <div className="video-form">
              <label htmlFor="director-request">Movie request</label>
              <textarea id="director-request" value={directorRequest} onChange={(event) => setDirectorRequest(event.target.value)} maxLength={10000} />
              <button className="primary-button" disabled={directorPlanning} onClick={() => void planMovie()}>
                {directorPlanning ? "Planning..." : "Create movie plan"}
              </button>
            </div>
            {directorPlan && <pre className="director-plan">{directorPlan}</pre>}
          </section>

          <section className="section" id="engines">
            <div className="eyebrow">INFRASTRUCTURE</div>
            <h2>System connections</h2>
            <p className="section-description">Live connection checks against your local backend services.</p>
            <div className="engine-list">
              <div className="engine-row">
                <div className="engine-icon">API</div>
                <div className="engine-info">
                  <strong>PDY Backend API</strong>
                  <span>FastAPI · http://127.0.0.1:8000</span>
                </div>
                <span className={`status ${backendOnline === null ? "checking" : backendOnline ? "online" : "offline"}`}>
                  <span className="status-dot" />{backendOnline === null ? "Checking" : backendOnline ? "Connected" : "Offline"}
                </span>
              </div>
              <div className="engine-row">
                <div className="engine-icon comfy-icon">C</div>
                <div className="engine-info">
                  <strong>ComfyUI</strong>
                  <span>http://127.0.0.1:8188</span>
                </div>
                <span className={`status ${comfyOnline === null ? "checking" : comfyOnline ? "online" : "offline"}`}>
                  <span className="status-dot" />{comfyOnline === null ? "Checking" : comfyOnline ? "Connected" : "Offline"}
                </span>
              </div>
            </div>
          </section>

          <footer className="footer">
            <span>PDY MOVIE STUDIO</span>
            <span>Built for independent AI-powered film production.</span>
          </footer>
        </div>
      </section>
    </main>
  );
}
