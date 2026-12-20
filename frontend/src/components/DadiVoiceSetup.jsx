import { useEffect, useRef, useState } from "react";
import { Mic, Square, Upload, Volume2 } from "lucide-react";

const ENGINE_LABELS = {
  elevenlabs_clone: "ElevenLabs Cloned Voice",
  aws_polly: "AWS Polly (Kajal en-IN)",
  browser_tts: "Local Sample + Hinglish TTS",
};

export default function DadiVoiceSetup({ voiceStatus, onVoiceUpdated }) {
  const [displayName, setDisplayName] = useState(voiceStatus?.profile?.display_name || "Dadi");
  const [recording, setRecording] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);
  const streamRef = useRef(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
      if (streamRef.current) streamRef.current.getTracks().forEach((t) => t.stop());
    };
  }, []);

  async function uploadVoiceBlob(blob, filename) {
    setUploading(true);
    setError("");
    try {
      const form = new FormData();
      form.append("display_name", displayName || "Dadi");
      form.append("audio", blob, filename);
      const res = await fetch("/api/dadi-voice/enroll", { method: "POST", body: form });
      if (!res.ok) throw new Error("Could not enroll voice sample");
      const profile = await res.json();
      onVoiceUpdated?.(profile);
    } catch (err) {
      setError(err.message || "Voice upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function startRecording() {
    setError("");
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Microphone recording not supported in this browser; please upload an audio file.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      chunksRef.current = [];
      const recorder = new MediaRecorder(stream);
      recorderRef.current = recorder;

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      recorder.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        uploadVoiceBlob(blob, "dadi_recording.webm");
      };

      recorder.start();
      setRecording(true);
      setElapsed(0);
      timerRef.current = setInterval(() => setElapsed((s) => s + 1), 1000);
    } catch {
      setError("Microphone permission denied. You can upload an audio file instead.");
    }
  }

  function stopRecording() {
    if (timerRef.current) clearInterval(timerRef.current);
    setRecording(false);
    recorderRef.current?.stop();
  }

  function handleFileUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    uploadVoiceBlob(file, file.name);
  }

  const activeProfile = voiceStatus?.profile;
  const activeEngine = activeProfile?.voice_engine || voiceStatus?.voice_engine || "browser_tts";

  return (
    <div className="voice-panel">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
        <span style={{ fontSize: "0.84rem", fontWeight: 700, display: "inline-flex", alignItems: "center", gap: 6 }}>
          <Volume2 size={15} color="#d4511e" /> Elder Voice Profile
        </span>
        <span style={{ fontSize: "0.74rem", color: "var(--muted)" }}>
          {ENGINE_LABELS[activeEngine] || activeEngine}
        </span>
      </div>

      <p style={{ margin: "6px 0 10px", fontSize: "0.78rem", color: "var(--muted)", lineHeight: 1.45 }}>
        Record or upload a 10–30s sample of your elder's voice. Add <code>ELEVENLABS_API_KEY</code> in{" "}
        <code>backend/.env</code> for cloned playback.
      </p>

      <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
        <input
          type="text"
          className="input-field"
          style={{ width: 135, padding: "6px 10px", fontSize: "0.82rem" }}
          value={displayName}
          onChange={(e) => setDisplayName(e.target.value)}
          placeholder="Name (e.g. Dadi)"
          aria-label="Elder display name"
        />

        {!recording ? (
          <button className="btn" onClick={startRecording} disabled={uploading} style={{ padding: "6px 11px", fontSize: "0.8rem" }}>
            <Mic size={13} color="#d4511e" /> Record
          </button>
        ) : (
          <button className="btn btn-primary" onClick={stopRecording} style={{ padding: "6px 11px", fontSize: "0.8rem" }}>
            <Square size={12} /> Stop ({elapsed}s)
          </button>
        )}

        <label className="btn" style={{ padding: "6px 11px", fontSize: "0.8rem" }}>
          <Upload size={13} /> Upload Clip
          <input type="file" accept="audio/*,video/*" onChange={handleFileUpload} style={{ display: "none" }} disabled={uploading} />
        </label>
      </div>

      {uploading && <p style={{ fontSize: "0.76rem", color: "var(--accent)", margin: "8px 0 0" }}>Saving voice sample...</p>}
      {error && <p style={{ fontSize: "0.76rem", color: "var(--rose)", margin: "8px 0 0" }}>{error}</p>}

      {activeProfile && (
        <div style={{ marginTop: 10, paddingTop: 10, borderTop: "1px solid var(--border)" }}>
          <div style={{ fontSize: "0.76rem", color: "var(--muted)", marginBottom: 6 }}>
            <strong style={{ color: "var(--ink)" }}>{activeProfile.display_name}</strong> ({activeProfile.duration_sec}s enrolled)
          </div>
          <audio controls src={activeProfile.sample_audio_url} style={{ width: "100%", height: 32 }} />
        </div>
      )}
    </div>
  );
}
