import { Cpu, Clock } from "lucide-react";

export default function AgentTraceDrawer({ trace, awsDetails }) {
  if (!trace || trace.length === 0) return null;

  return (
    <div className="trace-panel">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
        <span style={{ display: "inline-flex", alignItems: "center", gap: 7, fontWeight: 700, fontSize: "0.9rem" }}>
          <Cpu size={16} color="#d4511e" /> Strands Agents & Media Alignment Trace
        </span>
        <span style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{awsDetails}</span>
      </div>

      <div className="trace-grid">
        {trace.map((item, idx) => (
          <div className="trace-item" key={idx}>
            <div style={{ fontWeight: 700 }}>{item.agent_name}</div>
            <div style={{ fontSize: "0.74rem", color: "var(--muted)", marginTop: 2 }}>{item.aws_service}</div>
            <p style={{ margin: "6px 0", lineHeight: 1.45, color: "var(--ink)" }}>{item.summary}</p>
            <div style={{ fontSize: "0.72rem", color: "var(--muted)", display: "inline-flex", alignItems: "center", gap: 4 }}>
              <Clock size={12} /> {item.duration_ms} ms
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
