import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  Camera,
  CheckCircle2,
  Flame,
  Send,
  Upload,
  Video,
  Volume2,
} from "lucide-react";
import DadiVoiceSetup from "./DadiVoiceSetup.jsx";

const DISH_PRESETS = [
  "Gajar ka Halwa",
  "Dal Tadka",
  "Paneer Gravy",
  "Chai / Milk Boiling",
  "Custom Dish",
];

const QUICK_SYMPTOMS = [
  "Milk looks like it's splitting",
  "It's sticking to the bottom",
  "Too watery / not thickening",
];

const FLAME_LABELS = {
  off: "Flame: OFF",
  simmer_low: "Flame: Low Simmer",
  medium: "Flame: Medium",
  medium_high: "Flame: Medium-High",
};

export default function AskDadiView({
  step = null,
  panSamples = [],
  scaleFactor = 1,
  voiceStatus,
  onVoiceUpdated,
  onBackToRecipe,
}) {
  const [dishName, setDishName] = useState(step ? "Gajar ka Halwa" : DISH_PRESETS[0]);
  const [languageMode, setLanguageMode] = useState("hinglish");
  const [statusNote, setStatusNote] = useState("");
  const [selectedSample, setSelectedSample] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [photoFile, setPhotoFile] = useState(null);
  const [sessionId, setSessionId] = useState("");
  const [history, setHistory] = useState([]);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [showVoiceSetup, setShowVoiceSetup] = useState(false);

  const [cameraOpen, setCameraOpen] = useState(false);
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const audioRef = useRef(null);

  useEffect(() => {
    return () => {
      if (streamRef.current) streamRef.current.getTracks().forEach((t) => t.stop());
      window.speechSynthesis?.cancel();
    };
  }, []);

  async function openWebcam() {
    setError("");
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Camera capture is not available in this browser; please upload a photo.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
      });
      streamRef.current = stream;
      setCameraOpen(true);
      setTimeout(() => {
        if (videoRef.current) videoRef.current.srcObject = stream;
      }, 50);
    } catch {
      setError("Camera permission denied. Upload a photo or use a sample pan below.");
    }
  }

  function closeWebcam() {
    if (streamRef.current) streamRef.current.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    setCameraOpen(false);
  }

  function snapFromWebcam() {
    if (!videoRef.current) return;
    const canvas = document.createElement("canvas");
    canvas.width = videoRef.current.videoWidth || 640;
    canvas.height = videoRef.current.videoHeight || 360;
    canvas.getContext("2d").drawImage(videoRef.current, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => {
      if (!blob) return;
      const snappedFile = new File([blob], "webcam_kadhai.jpg", { type: "image/jpeg" });
      setSelectedSample(null);
      setPhotoFile(snappedFile);
      setPreviewUrl(URL.createObjectURL(snappedFile));
      closeWebcam();
      submitCheck({ file: snappedFile });
    }, "image/jpeg", 0.9);
  }

  async function submitCheck(opts = {}) {
    const fileToSend = opts.file ?? photoFile;
    const sampleToSend = opts.sampleKey ?? selectedSample;
    const noteToSend = opts.note ?? statusNote;

    if (!fileToSend && !sampleToSend) {
      setError("Upload a pan photo, snap with your camera, or try one of the sample states.");
      return;
    }

    setLoading(true);
    setError("");
    try {
      const form = new FormData();
      const scaledMilk = Math.round(500 * scaleFactor);
      const ctx = step
        ? `${step.title} (target milk: ${scaledMilk} ml): ${step.visual_cues.join("; ")}`
        : `${dishName} live kitchen check`;

      form.append("dish_name", dishName);
      form.append("step_context", ctx);
      form.append("user_status_note", noteToSend);
      form.append("language_mode", languageMode);
      form.append("session_id", sessionId);
      if (voiceStatus?.profile?.voice_profile_id) {
        form.append("voice_profile_id", voiceStatus.profile.voice_profile_id);
      }
      if (step?.target_frame_url) {
        form.append("target_frame_url", step.target_frame_url);
      }
      if (fileToSend) {
        form.append("photo", fileToSend);
      } else if (sampleToSend) {
        form.append("sample_key", sampleToSend);
      }

      const res = await fetch("/api/dadi-assist", { method: "POST", body: form });
      if (!res.ok) throw new Error("Could not reach Dadi advisor");
      const data = await res.json();
      setSessionId(data.session_id);
      setResult(data);
      setHistory((prev) => [...prev, data]);
    } catch (err) {
      setError(err.message || "Assessment failed");
    } finally {
      setLoading(false);
    }
  }

  function handleSelectSample(sample) {
    setSelectedSample(sample.path_key);
    setPhotoFile(null);
    setPreviewUrl(sample.image_url);
    submitCheck({ sampleKey: sample.path_key, file: null });
  }

  function handleFileChange(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setSelectedSample(null);
    setPhotoFile(file);
    setPreviewUrl(URL.createObjectURL(file));
    submitCheck({ file, sampleKey: null });
  }

  function speakAdvice(advice) {
    if (!advice) return;
    if (advice.audio_url && audioRef.current) {
      audioRef.current.src = advice.audio_url;
      audioRef.current.play().catch(() => {});
      return;
    }
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(
      `${advice.dadi_message} ${advice.immediate_actions.slice(0, 2).join(" ")}`
    );
    const indianVoice = window.speechSynthesis.getVoices().find((v) => v.lang.includes("IN"));
    if (indianVoice) utter.voice = indianVoice;
    utter.rate = 0.94;
    window.speechSynthesis.speak(utter);
  }

  return (
    <section>
      <audio ref={audioRef} style={{ display: "none" }} />

      <div className="workspace-header">
        <div>
          {onBackToRecipe && (
            <button className="link-btn" onClick={onBackToRecipe} style={{ marginBottom: 6 }}>
              <ArrowLeft size={13} /> Back to Recipe
            </button>
          )}
          <span className="eyebrow" style={{ display: "block" }}>
            {step ? `Step ${step.step_number} Check-In` : "Live Kitchen Companion"}
          </span>
          <h1>{step ? `Check: ${step.title}` : "Cooking Alone? Ask Dadi"}</h1>
        </div>

        <div className="toolbar">
          <div className="segmented">
            <button className={languageMode === "hinglish" ? "active" : ""} onClick={() => setLanguageMode("hinglish")}>
              Hinglish
            </button>
            <button className={languageMode === "english" ? "active" : ""} onClick={() => setLanguageMode("english")}>
              English
            </button>
          </div>
          <button className="btn" onClick={() => setShowVoiceSetup((v) => !v)}>
            <Volume2 size={15} /> {voiceStatus?.enrolled ? "Dadi Voice Ready" : "Voice Setup"}
          </button>
        </div>
      </div>

      <div className="ask-grid">
        {/* Left: Capture & Context */}
        <div className="card" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          {!step && (
            <div>
              <label style={{ display: "block", fontSize: "0.78rem", fontWeight: 700, color: "var(--muted)", marginBottom: 6 }}>
                What are you cooking?
              </label>
              <select
                className="select-sm"
                style={{ width: "100%" }}
                value={dishName}
                onChange={(e) => setDishName(e.target.value)}
              >
                {DISH_PRESETS.map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
            </div>
          )}

          <div className="preview-box">
            {cameraOpen ? (
              <video ref={videoRef} autoPlay playsInline muted />
            ) : previewUrl ? (
              <img src={previewUrl} alt="Your pan" />
            ) : (
              <span className="muted" style={{ fontSize: "0.85rem", padding: 20, textAlign: "center" }}>
                Share a photo of your kadhai or pan to get Dadi's assessment
              </span>
            )}
          </div>

          {cameraOpen ? (
            <div style={{ display: "flex", gap: 8 }}>
              <button className="btn btn-primary" onClick={snapFromWebcam} style={{ flex: 1 }}>
                <Camera size={15} /> Snap Photo
              </button>
              <button className="btn" onClick={closeWebcam}>Cancel</button>
            </div>
          ) : (
            <div style={{ display: "flex", gap: 8 }}>
              <label className="btn" style={{ flex: 1 }}>
                <Upload size={15} /> Upload / Phone Cam
                <input type="file" accept="image/*" capture="environment" onChange={handleFileChange} style={{ display: "none" }} />
              </label>
              <button className="btn" onClick={openWebcam}>
                <Video size={15} /> Camera
              </button>
            </div>
          )}

          {panSamples.length > 0 && (
            <div style={{ fontSize: "0.78rem", color: "var(--muted)", display: "flex", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
              <span>Try sample:</span>
              {panSamples.map((s) => (
                <button
                  key={s.id}
                  className="link-btn"
                  style={{ marginTop: 0, textDecoration: selectedSample === s.path_key ? "underline" : "none" }}
                  onClick={() => handleSelectSample(s)}
                  disabled={loading}
                >
                  {s.label}
                </button>
              ))}
            </div>
          )}

          <div style={{ paddingTop: 10, borderTop: "1px solid var(--border)" }}>
            <label style={{ display: "block", fontSize: "0.78rem", fontWeight: 700, color: "var(--muted)", marginBottom: 6 }}>
              What feels off? (optional)
            </label>
            <div style={{ display: "flex", gap: 8 }}>
              <input
                type="text"
                className="input-field"
                placeholder="e.g. Milk looks like it's splitting..."
                value={statusNote}
                onChange={(e) => setStatusNote(e.target.value)}
              />
              <button
                className="btn btn-primary"
                onClick={() => submitCheck()}
                disabled={loading || (!photoFile && !selectedSample)}
                style={{ flexShrink: 0 }}
              >
                <Send size={14} /> {loading ? "..." : "Ask"}
              </button>
            </div>
            <div className="chip-row" style={{ marginTop: 8 }}>
              {QUICK_SYMPTOMS.map((chip) => (
                <button
                  key={chip}
                  className={`chip ${statusNote === chip ? "active" : ""}`}
                  onClick={() => setStatusNote(statusNote === chip ? "" : chip)}
                >
                  {chip}
                </button>
              ))}
            </div>
          </div>

          {showVoiceSetup && (
            <DadiVoiceSetup voiceStatus={voiceStatus} onVoiceUpdated={onVoiceUpdated} />
          )}
        </div>

        {/* Right: Guidance Output */}
        <div>
          {step && (
            <div className="card" style={{ marginBottom: 16, display: "flex", gap: 16, alignItems: "center" }}>
              <img
                src={step.target_frame_url}
                alt="Dadi reference"
                style={{ width: 140, aspectRatio: "16 / 9", objectFit: "cover", borderRadius: 10, border: "1px solid var(--border)" }}
              />
              <div>
                <div style={{ fontSize: "0.74rem", fontWeight: 700, color: "var(--muted)", textTransform: "uppercase" }}>
                  Target Reference ({step.timestamp_label})
                </div>
                <div style={{ fontSize: "0.86rem", marginTop: 4, color: "var(--ink)" }}>
                  {step.visual_cues[0]}
                </div>
              </div>
            </div>
          )}

          {error && (
            <div className="guardrail-note" style={{ marginTop: 0, marginBottom: 14 }}>{error}</div>
          )}

          {!result ? (
            <div className="card" style={{ padding: 36, textAlign: "center" }}>
              <h3 className="serif" style={{ fontSize: "1.3rem", marginBottom: 8 }}>
                {loading ? "Dadi is inspecting your pan..." : "Ready whenever you are"}
              </h3>
              <p className="muted" style={{ maxWidth: 400, margin: "0 auto", fontSize: "0.9rem", lineHeight: 1.55 }}>
                Share a quick photo of your kadhai on the left. Dadi will check moisture, color, and scorching—and tell you exactly what flame setting and next step to take.
              </p>
            </div>
          ) : (
            <div className={`advice-card ${result.status}`}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  {result.status === "ready" ? (
                    <CheckCircle2 size={20} color="#2b674b" />
                  ) : (
                    <AlertTriangle size={20} color="#a82820" />
                  )}
                  <h2 className="serif" style={{ margin: 0, fontSize: "1.35rem" }}>
                    {result.headline}
                  </h2>
                </div>

                <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                  <span className="status-badge">
                    <Flame size={13} color="#d4511e" /> {FLAME_LABELS[result.flame_setting] || result.flame_setting}
                  </span>
                  <span className="status-badge">{result.readiness_score}/100</span>
                </div>
              </div>

              <div className="dadi-quote-box">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, marginBottom: 6 }}>
                  <span style={{ fontSize: "0.74rem", fontWeight: 700, textTransform: "uppercase", color: "var(--accent)" }}>
                    {voiceStatus?.profile?.display_name || "Dadi"} says
                  </span>
                  <button className="btn" onClick={() => speakAdvice(result)} style={{ padding: "5px 10px", fontSize: "0.78rem" }}>
                    <Volume2 size={14} /> Listen
                  </button>
                </div>
                <p className="serif" style={{ margin: 0, fontSize: "1.08rem", lineHeight: 1.55 }}>
                  “{result.dadi_message}”
                </p>
              </div>

              {result.progression_note && (
                <p style={{ margin: "0 0 10px", padding: "8px 12px", borderRadius: 8, background: "var(--sage-soft)", color: "var(--sage)", fontSize: "0.84rem", fontWeight: 600 }}>
                  {result.progression_note}
                </p>
              )}

              <p style={{ margin: "0 0 12px", fontSize: "0.88rem", color: "var(--muted)", lineHeight: 1.55 }}>
                <strong style={{ color: "var(--ink)" }}>Why:</strong> {result.beginner_explanation}
              </p>

              <div>
                <strong style={{ fontSize: "0.88rem" }}>Do this right now</strong>
                <ol style={{ margin: "6px 0 0", paddingLeft: 20, fontSize: "0.88rem", lineHeight: 1.6 }}>
                  {result.immediate_actions.map((act, i) => (
                    <li key={i}>{act}</li>
                  ))}
                </ol>
              </div>

              <div style={{ marginTop: 14, fontSize: "0.74rem", color: "var(--muted)" }}>
                Check #{result.check_number} · Deep Saffron {result.visual_metrics.deep_saffron_pct}% · Rim Moisture {result.visual_metrics.edge_moisture_pct}% · {result.execution_mode === "aws" ? "Bedrock Strands" : "Local CV"}
              </div>

              {history.length > 1 && (
                <div className="history-strip">
                  {history.map((h) => (
                    <div key={h.check_number} className="history-item" onClick={() => setResult(h)}>
                      <img src={h.photo_url} alt={`Check ${h.check_number}`} />
                      <div>
                        <strong>#{h.check_number}</strong> · {h.readiness_score}/100
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
