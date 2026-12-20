import { useState } from "react";
import { ArrowLeft, ArrowRight, Camera, Volume2, X } from "lucide-react";

export default function CookModeOverlay({ recipe, dadiMode, onOpenAskDadi, onClose }) {
  const [idx, setIdx] = useState(0);
  const [mediaTab, setMediaTab] = useState("clip");
  const step = recipe.steps[idx];

  function speakCurrentStep() {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const text = dadiMode
      ? `Step ${step.step_number}. ${step.title}. ${step.dadi_quote}`
      : `Step ${step.step_number}. ${step.title}. ${step.first_timer_instruction}`;
    const utter = new SpeechSynthesisUtterance(text);
    utter.rate = 0.95;
    window.speechSynthesis.speak(utter);
  }

  return (
    <div className="cook-overlay">
      <div style={{ maxWidth: 980, width: "100%", margin: "0 auto", display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
        <div>
          <span style={{ fontSize: "0.75rem", color: "#e58a57", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.06em" }}>
            Cook Mode · Step {idx + 1} of {recipe.steps.length}
          </span>
          <h2 className="serif" style={{ margin: "2px 0 0", fontSize: "1.35rem" }}>{recipe.title}</h2>
        </div>

        <div style={{ display: "flex", gap: 8 }}>
          <button className="btn" onClick={speakCurrentStep}>
            <Volume2 size={15} /> Read Aloud
          </button>
          <button className="btn" onClick={onClose}>
            <X size={15} /> Exit
          </button>
        </div>
      </div>

      <div className="cook-main">
        <div>
          <span style={{ fontSize: "0.78rem", color: "#c9b8a8", fontWeight: 600 }}>
            {step.timestamp_label}
          </span>
          <h1 className="serif" style={{ margin: "6px 0 14px", fontSize: "2rem", lineHeight: 1.15 }}>
            {step.title}
          </h1>
          <p style={{ fontSize: "1.08rem", lineHeight: 1.65, color: "#f3ece4", margin: 0 }}>
            {dadiMode ? step.dadi_quote : step.first_timer_instruction}
          </p>

          <ul style={{ margin: "18px 0 0", paddingLeft: 18, color: "#d6c8b8", fontSize: "0.92rem", lineHeight: 1.65 }}>
            {step.visual_cues.map((c, i) => (
              <li key={i}>{c}</li>
            ))}
            {step.acoustic_cue && <li>Sound: {step.acoustic_cue}</li>}
          </ul>

          {step.guardrail_warning && (
            <div style={{ marginTop: 16, padding: "10px 14px", borderLeft: "3px solid #e06c64", background: "rgba(224, 108, 100, 0.12)", borderRadius: "0 8px 8px 0", fontSize: "0.88rem", color: "#f8b4af" }}>
              <strong>Dadi's note:</strong> {step.guardrail_warning}
            </div>
          )}
        </div>

        <div>
          <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 10 }}>
            <div className="segmented" style={{ background: "rgba(255,255,255,0.08)" }}>
              <button
                className={mediaTab === "clip" ? "active" : ""}
                style={mediaTab === "clip" ? { background: "#fff", color: "#171412" } : { color: "#d6c8b8" }}
                onClick={() => setMediaTab("clip")}
              >
                Motion Clip
              </button>
              <button
                className={mediaTab === "frame" ? "active" : ""}
                style={mediaTab === "frame" ? { background: "#fff", color: "#171412" } : { color: "#d6c8b8" }}
                onClick={() => setMediaTab("frame")}
              >
                Target Photo
              </button>
            </div>
          </div>

          {mediaTab === "clip" ? (
            <video
              key={step.clip_url}
              src={step.clip_url}
              autoPlay
              loop
              muted
              playsInline
              style={{ width: "100%", borderRadius: 14, border: "1px solid rgba(255,255,255,0.16)", aspectRatio: "16 / 9", objectFit: "cover" }}
            />
          ) : (
            <img
              src={step.target_frame_url}
              alt="Target checkpoint"
              style={{ width: "100%", borderRadius: 14, border: "1px solid rgba(255,255,255,0.16)", aspectRatio: "16 / 9", objectFit: "cover" }}
            />
          )}
        </div>
      </div>

      <div className="cook-footer">
        <button
          className="btn"
          disabled={idx === 0}
          onClick={() => setIdx((v) => Math.max(0, v - 1))}
        >
          <ArrowLeft size={16} /> Previous
        </button>

        <button className="btn btn-primary" onClick={() => onOpenAskDadi(step)}>
          <Camera size={16} /> Ask Dadi About This Step
        </button>

        <button
          className="btn"
          disabled={idx === recipe.steps.length - 1}
          onClick={() => setIdx((v) => Math.min(recipe.steps.length - 1, v + 1))}
        >
          Next <ArrowRight size={16} />
        </button>
      </div>
    </div>
  );
}
