import { useEffect, useRef, useState } from "react";
import {
  Camera,
  CheckCircle2,
  ChefHat,
  ChevronDown,
  Download,
  Eye,
  MessageCircleHeart,
  Play,
  Upload,
  Utensils,
} from "lucide-react";
import AgentTraceDrawer from "./components/AgentTraceDrawer.jsx";
import AskDadiView from "./components/AskDadiView.jsx";
import CookModeOverlay from "./components/CookModeOverlay.jsx";

function formatScaledAmount(baseAmount, unit, scale) {
  const scaled = baseAmount * scale;
  const rounded = scaled >= 10 ? Math.round(scaled) : Math.round(scaled * 4) / 4;
  return `${rounded} ${unit}`;
}

export default function App() {
  const [activeTab, setActiveTab] = useState("studio");
  const [health, setHealth] = useState(null);
  const [panSamples, setPanSamples] = useState([]);
  const [voiceStatus, setVoiceStatus] = useState(null);
  const [recipe, setRecipe] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [servings, setServings] = useState(4);
  const [dadiMode, setDadiMode] = useState(false);
  const [activeProofId, setActiveProofId] = useState(null);
  const [showTranscript, setShowTranscript] = useState(false);
  const [showTrace, setShowTrace] = useState(false);
  const [showUploadForm, setShowUploadForm] = useState(false);
  const [hinglishNotes, setHinglishNotes] = useState("");
  const [askDadiStep, setAskDadiStep] = useState(null);
  const [cookModeOpen, setCookModeOpen] = useState(false);

  const videoRef = useRef(null);

  useEffect(() => {
    fetch("/api/health").then((r) => r.json()).then(setHealth).catch(() => {});
    fetch("/api/demo/samples")
      .then((r) => r.json())
      .then((d) => setPanSamples(d.pan_samples || []))
      .catch(() => {});
    fetch("/api/dadi-voice/status").then((r) => r.json()).then(setVoiceStatus).catch(() => {});
  }, []);

  async function analyzeDemo() {
    setLoading(true);
    setError("");
    try {
      const form = new FormData();
      form.append("use_demo", "true");
      const res = await fetch("/api/recipes/analyze", { method: "POST", body: form });
      if (!res.ok) throw new Error("Failed to analyze demo video");
      const data = await res.json();
      setRecipe(data);
      setServings(data.base_servings);
      setActiveProofId(data.ingredients[0]?.id || null);
      setActiveTab("studio");
    } catch (err) {
      setError(err.message || "Analysis failed");
    } finally {
      setLoading(false);
    }
  }

  async function handleUploadVideo(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    setError("");
    try {
      const form = new FormData();
      form.append("use_demo", "false");
      form.append("hinglish_notes", hinglishNotes);
      form.append("video", file);
      const res = await fetch("/api/recipes/analyze", { method: "POST", body: form });
      if (!res.ok) throw new Error("Failed to process uploaded video");
      const data = await res.json();
      setRecipe(data);
      setServings(data.base_servings);
      setActiveProofId(data.ingredients[0]?.id || null);
      setShowUploadForm(false);
      setActiveTab("studio");
    } catch (err) {
      setError(err.message || "Upload analysis failed");
    } finally {
      setLoading(false);
    }
  }

  function exportRecipeMarkdown() {
    if (!recipe) return;
    const scale = servings / recipe.base_servings;
    const ingLines = recipe.ingredients
      .map(
        (i) =>
          `- **${formatScaledAmount(i.base_amount, i.unit, scale)}** ${i.name} _("${i.dadi_phrase}" @ ${i.timestamp_label})_`
      )
      .join("\n");
    const stepLines = recipe.steps
      .map(
        (s) =>
          `### Step ${s.step_number}: ${s.title} (${s.timestamp_label})\n` +
          `- **Dadi says:** ${s.dadi_quote}\n` +
          `- **Guide:** ${s.first_timer_instruction}\n` +
          (s.guardrail_warning ? `- **Guardrail:** ${s.guardrail_warning}\n` : "")
      )
      .join("\n");
    const md = `# ${recipe.title} (${servings} servings)\n\n## Ingredients\n${ingLines}\n\n## Steps\n${stepLines}`;
    const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${recipe.title.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

  function seekVideo(seconds) {
    if (!videoRef.current) return;
    videoRef.current.currentTime = seconds;
    videoRef.current.play().catch(() => {});
  }

  const scaleFactor = recipe ? servings / recipe.base_servings : 1;

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">
            <ChefHat size={18} />
          </div>
          <span className="brand-name">Andaaz Se</span>
          {health && (
            <span className={`env-dot ${health.execution_mode === "aws" ? "aws" : ""}`}>
              {health.execution_mode === "aws" ? "AWS Live" : "Local Demo"}
            </span>
          )}
        </div>

        <nav className="nav-tabs" aria-label="Primary views">
          <button
            className={`nav-tab ${activeTab === "studio" ? "active" : ""}`}
            onClick={() => setActiveTab("studio")}
          >
            Recipe Studio
          </button>
          <button
            className={`nav-tab ${activeTab === "ask" ? "active" : ""}`}
            onClick={() => {
              setAskDadiStep(null);
              setActiveTab("ask");
            }}
          >
            <MessageCircleHeart size={15} />
            {voiceStatus?.enrolled ? `Ask ${voiceStatus.profile?.display_name || "Dadi"}` : "Ask Dadi"}
          </button>
        </nav>

        <div style={{ display: "flex", gap: 8 }}>
          {recipe && activeTab === "studio" && (
            <button className="btn" onClick={() => setCookModeOpen(true)}>
              <Utensils size={15} /> Cook Mode
            </button>
          )}
        </div>
      </header>

      {activeTab === "ask" ? (
        <AskDadiView
          step={askDadiStep}
          panSamples={panSamples}
          scaleFactor={scaleFactor}
          voiceStatus={voiceStatus}
          onVoiceUpdated={(profile) =>
            setVoiceStatus({
              enrolled: true,
              voice_engine: profile.voice_engine,
              elevenlabs_configured: Boolean(health?.elevenlabs_configured),
              profile,
            })
          }
          onBackToRecipe={recipe ? () => setActiveTab("studio") : null}
        />
      ) : !recipe ? (
        <main className="landing-wrap">
          <div className="landing-header">
            <span className="eyebrow">Visual Kitchen Wisdom</span>
            <h1>Turn Dadi’s “thoda sa” into steps anyone can cook.</h1>
            <p>
              Align Hinglish cooking commentary with exact kadhai keyframes—or snap a live photo
              mid-cooking to get calm, elder-style guidance when you’re cooking alone.
            </p>
          </div>

          <div className="landing-cards">
            <div className="card">
              <span className="eyebrow">From Video to Recipe</span>
              <h2 style={{ marginTop: 8, fontSize: "1.35rem" }}>Learn a Family Recipe</h2>
              <p className="muted" style={{ fontSize: "0.9rem", lineHeight: 1.55, margin: "0 0 18px" }}>
                Watch how a 32-second Gajar ka Halwa clip becomes calibrated measurements, looping
                motion clips, and pre-milk visual checkpoints.
              </p>

              <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
                <button className="btn btn-primary" onClick={analyzeDemo} disabled={loading}>
                  <Play size={15} />
                  {loading ? "Aligning Video..." : "Try Gajar Ka Halwa Demo"}
                </button>
                <button className="btn" onClick={() => setShowUploadForm((v) => !v)}>
                  <Upload size={15} /> Upload Video
                </button>
              </div>

              {showUploadForm && (
                <div className="upload-disclosure">
                  <textarea
                    className="input-field"
                    rows={2}
                    placeholder="Optional: paste Hinglish notes (e.g. 'thoda sa ghee, jab rang badal jaaye tab doodh')"
                    value={hinglishNotes}
                    onChange={(e) => setHinglishNotes(e.target.value)}
                  />
                  <label className="btn" style={{ marginTop: 10 }}>
                    Choose MP4 / MOV File
                    <input type="file" accept="video/*" onChange={handleUploadVideo} disabled={loading} style={{ display: "none" }} />
                  </label>
                </div>
              )}

              {error && <p style={{ color: "var(--rose)", fontSize: "0.85rem", marginTop: 12 }}>{error}</p>}
            </div>

            <div className="card" style={{ display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
              <div>
                <span className="eyebrow">Cooking Alone Right Now?</span>
                <h2 style={{ marginTop: 8, fontSize: "1.35rem" }}>Ask Dadi Live</h2>
                <p className="muted" style={{ fontSize: "0.9rem", lineHeight: 1.55, margin: 0 }}>
                  Not sure if the carrots are dry enough or why milk is splitting? Share a photo of
                  your pan and hear Dadi’s advice in her voice profile.
                </p>
              </div>

              <button
                className="btn"
                style={{ marginTop: 20, alignSelf: "flex-start" }}
                onClick={() => {
                  setAskDadiStep(null);
                  setActiveTab("ask");
                }}
              >
                <Camera size={15} /> Share Pan Photo With Dadi
              </button>
            </div>
          </div>
        </main>
      ) : (
        <main>
          <div className="workspace-header">
            <div>
              <span className="eyebrow">Aligned Recipe · {recipe.video_duration_sec}s video</span>
              <h1>{recipe.title}</h1>
            </div>

            <div className="toolbar">
              <div className="segmented" role="group" aria-label="Instruction mode">
                <button className={!dadiMode ? "active" : ""} onClick={() => setDadiMode(false)}>
                  First-Timer
                </button>
                <button className={dadiMode ? "active" : ""} onClick={() => setDadiMode(true)}>
                  Dadi (Hinglish)
                </button>
              </div>

              <select
                className="select-sm"
                aria-label="Servings"
                value={servings}
                onChange={(e) => setServings(Number(e.target.value))}
              >
                {[2, 4, 8, 12].map((s) => (
                  <option key={s} value={s}>{s} servings</option>
                ))}
              </select>

              <button className="btn" onClick={exportRecipeMarkdown}>
                <Download size={14} /> Export
              </button>

              <button className="btn btn-ghost" onClick={() => setRecipe(null)}>
                New Video
              </button>
            </div>
          </div>

          <div className="workspace-grid">
            <aside className="sidebar-sticky">
              <div className="card" style={{ padding: 16 }}>
                <video
                  ref={videoRef}
                  className="video-player"
                  src={recipe.video_url}
                  controls
                  playsInline
                />

                <button
                  className="link-btn"
                  style={{ marginTop: 10 }}
                  onClick={() => setShowTranscript((v) => !v)}
                >
                  <ChevronDown size={14} style={{ transform: showTranscript ? "rotate(180deg)" : "none" }} />
                  {showTranscript ? "Hide Transcript" : "View Hinglish Transcript"}
                </button>

                {showTranscript && (
                  <p style={{ margin: "8px 0 0", fontSize: "0.8rem", lineHeight: 1.5, color: "var(--muted)" }}>
                    {recipe.transcript_full}
                  </p>
                )}
              </div>

              <div className="card" style={{ padding: 18 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 6 }}>
                  <h3 style={{ margin: 0, fontSize: "1.05rem" }}>Ingredients</h3>
                  <span style={{ fontSize: "0.75rem", color: "var(--muted)" }}>{servings} servings</span>
                </div>

                {servings !== recipe.base_servings && (
                  <p style={{ margin: "6px 0 10px", padding: "7px 10px", borderRadius: 8, background: "var(--amber-soft)", color: "var(--amber)", fontSize: "0.76rem", lineHeight: 1.4 }}>
                    {recipe.scaling_note_template.replace("{servings}", String(servings))}
                  </p>
                )}

                <div>
                  {recipe.ingredients.map((ing) => {
                    const isOpen = activeProofId === ing.id;
                    return (
                      <div className="ingredient-row" key={ing.id}>
                        <div className="ingredient-top">
                          <span style={{ fontWeight: 600 }}>{ing.name}</span>
                          <span style={{ fontWeight: 700, color: "var(--accent)" }}>
                            {formatScaledAmount(ing.base_amount, ing.unit, scaleFactor)}
                          </span>
                        </div>
                        <button
                          className="link-btn"
                          onClick={() => {
                            setActiveProofId(isOpen ? null : ing.id);
                            seekVideo(ing.timestamp_sec);
                          }}
                        >
                          <Eye size={12} /> “{ing.dadi_phrase}” @ {ing.timestamp_label}
                        </button>
                        {isOpen && (
                          <div className="proof-preview">
                            <img src={ing.frame_url} alt={ing.dadi_phrase} />
                            <p>{ing.visual_reasoning}</p>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            </aside>

            <section>
              <div className="steps-list">
                {recipe.steps.map((step) => (
                  <article
                    key={step.step_number}
                    className={`step-card ${step.is_critical_checkpoint ? "checkpoint" : ""}`}
                  >
                    <div className="step-head">
                      <div>
                        <div className="step-meta">
                          Step {String(step.step_number).padStart(2, "0")} · {step.timestamp_label}
                          {step.is_critical_checkpoint ? " · Critical Checkpoint" : ""}
                        </div>
                        <h3 className="step-title">{step.title}</h3>
                      </div>

                      <button
                        className={`btn ${step.is_critical_checkpoint ? "btn-primary" : ""}`}
                        onClick={() => {
                          setAskDadiStep(step);
                          setActiveTab("ask");
                        }}
                      >
                        <Camera size={14} />
                        {step.is_critical_checkpoint ? "Check My Pan" : "Ask Dadi"}
                      </button>
                    </div>

                    <div className="step-content">
                      <div>
                        {dadiMode ? (
                          <blockquote className="dadi-quote-inline">{step.dadi_quote}</blockquote>
                        ) : (
                          <p className="step-copy">{step.first_timer_instruction}</p>
                        )}

                        <ul className="cue-list">
                          {step.visual_cues.map((cue, idx) => (
                            <li key={idx}>
                              <CheckCircle2 size={14} color="#2b674b" style={{ flexShrink: 0, marginTop: 3 }} />
                              <span>{cue}</span>
                            </li>
                          ))}
                        </ul>

                        {step.guardrail_warning && (
                          <div className="guardrail-note">{step.guardrail_warning}</div>
                        )}
                      </div>

                      <video
                        className="step-clip"
                        src={step.clip_url}
                        autoPlay
                        loop
                        muted
                        playsInline
                        onClick={() => seekVideo(step.timestamp_start)}
                      />
                    </div>
                  </article>
                ))}
              </div>

              <div style={{ marginTop: 18 }}>
                <button className="link-btn" onClick={() => setShowTrace((v) => !v)} style={{ color: "var(--muted)" }}>
                  <ChevronDown size={13} style={{ transform: showTrace ? "rotate(180deg)" : "none" }} />
                  {showTrace ? "Hide Pipeline Trace" : "Inspect Strands & Media Pipeline Trace"}
                </button>
                {showTrace && (
                  <AgentTraceDrawer trace={recipe.agent_trace} awsDetails={recipe.aws_details} />
                )}
              </div>
            </section>
          </div>
        </main>
      )}

      {cookModeOpen && recipe && (
        <CookModeOverlay
          recipe={recipe}
          dadiMode={dadiMode}
          onOpenAskDadi={(s) => {
            setCookModeOpen(false);
            setAskDadiStep(s);
            setActiveTab("ask");
          }}
          onClose={() => setCookModeOpen(false)}
        />
      )}
    </div>
  );
}
