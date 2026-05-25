import { useState, useEffect, useRef } from "react";

const STEPS = [
  { id: 1, label: "Clone Repo",        icon: "⬇" },
  { id: 2, label: "Scan Codebase",     icon: "🔍" },
  { id: 3, label: "Generate Dockerfile", icon: "🤖" },
  { id: 4, label: "Build Image",       icon: "🔨" },
  { id: 5, label: "Retry / Fix",       icon: "🔁" },
  { id: 6, label: "Verify Container",  icon: "✅" },
  { id: 7, label: "Done",              icon: "🎯" },
];

const API = import.meta.env.VITE_API_URL || "";

function StepBar({ current }) {
  return (
    <div style={{ display: "flex", gap: 0, marginBottom: "2rem", overflowX: "auto" }}>
      {STEPS.map((s, i) => {
        const done    = current > s.id;
        const active  = current === s.id;
        const pending = current < s.id;
        return (
          <div key={s.id} style={{ display: "flex", alignItems: "center", flex: 1, minWidth: 0 }}>
            <div style={{
              flex: 1,
              padding: "0.5rem 0.4rem",
              textAlign: "center",
              fontSize: "0.68rem",
              fontFamily: "'Space Mono', monospace",
              letterSpacing: "0.03em",
              borderTop: `2px solid ${done ? "#00ff87" : active ? "#ffdd00" : "#333"}`,
              color: done ? "#00ff87" : active ? "#ffdd00" : "#444",
              transition: "all 0.4s ease",
              whiteSpace: "nowrap",
              overflow: "hidden",
              textOverflow: "ellipsis",
            }}>
              <span style={{ marginRight: "0.3rem" }}>{s.icon}</span>
              {s.label}
            </div>
            {i < STEPS.length - 1 && (
              <div style={{ width: "1px", height: "28px", background: "#222" }} />
            )}
          </div>
        );
      })}
    </div>
  );
}

function LogLine({ entry }) {
  const colors = {
    info:    "#a0a0a0",
    success: "#00ff87",
    error:   "#ff4d6d",
    warn:    "#ffdd00",
    step:    "#60c8ff",
  };
  return (
    <div style={{
      fontFamily: "'Space Mono', monospace",
      fontSize: "0.78rem",
      lineHeight: "1.7",
      color: colors[entry.style] || colors.info,
      whiteSpace: "pre-wrap",
      wordBreak: "break-all",
    }}>
      <span style={{ color: "#333", userSelect: "none" }}>❯ </span>
      {entry.message}
    </div>
  );
}

function DockerfileViewer({ content }) {
  const [copied, setCopied] = useState(false);

  const copy = () => {
    navigator.clipboard.writeText(content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div style={{
      marginTop: "2rem",
      border: "1px solid #00ff87",
      borderRadius: "4px",
      overflow: "hidden",
    }}>
      <div style={{
        display: "flex",
        justifyContent: "space-between",
        alignItems: "center",
        background: "#0d1f0d",
        padding: "0.6rem 1rem",
        borderBottom: "1px solid #00ff87",
      }}>
        <span style={{
          fontFamily: "'Space Mono', monospace",
          fontSize: "0.75rem",
          color: "#00ff87",
          letterSpacing: "0.1em",
        }}>
          📄 DOCKERFILE
        </span>
        <button onClick={copy} style={{
          background: copied ? "#00ff87" : "transparent",
          color: copied ? "#000" : "#00ff87",
          border: "1px solid #00ff87",
          borderRadius: "3px",
          padding: "0.2rem 0.7rem",
          fontFamily: "'Space Mono', monospace",
          fontSize: "0.7rem",
          cursor: "pointer",
          transition: "all 0.2s",
        }}>
          {copied ? "COPIED!" : "COPY"}
        </button>
      </div>
      <pre style={{
        margin: 0,
        padding: "1rem",
        background: "#050d05",
        color: "#c8e6c9",
        fontFamily: "'Space Mono', monospace",
        fontSize: "0.78rem",
        lineHeight: "1.8",
        overflowX: "auto",
        maxHeight: "420px",
        overflowY: "auto",
      }}>
        {content}
      </pre>
    </div>
  );
}

export default function App() {
  const [url, setUrl]               = useState("");
  const [status, setStatus]         = useState("idle");  // idle | running | done | error
  const [currentStep, setCurrentStep] = useState(0);
  const [logs, setLogs]             = useState([]);
  const [dockerfile, setDockerfile] = useState("");
  const [containerOk, setContainerOk] = useState(null);
  const [errorMsg, setErrorMsg]     = useState("");
  const [structure, setStructure]   = useState("");
  const logsRef = useRef(null);

  useEffect(() => {
    if (logsRef.current) {
      logsRef.current.scrollTop = logsRef.current.scrollHeight;
    }
  }, [logs]);

  const addLog = (message, style = "info") =>
    setLogs(prev => [...prev, { message, style }]);

  const handleStart = async () => {
    const trimmed = url.trim();
    if (!trimmed || status === "running") return;

    setStatus("running");
    setCurrentStep(1);
    setLogs([]);
    setDockerfile("");
    setErrorMsg("");
    setContainerOk(null);
    setStructure("");

    try {
      const res = await fetch(`${API}/api/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ github_url: trimmed }),
      });

      if (!res.ok) {
        const err = await res.json();
        setErrorMsg(err.detail || "Failed to start job");
        setStatus("error");
        return;
      }

      const { job_id } = await res.json();
      const es = new EventSource(`${API}/api/stream/${job_id}`);

      es.onmessage = (evt) => {
        const data = JSON.parse(evt.data);

        switch (data.type) {
          case "step":
            setCurrentStep(data.step);
            addLog(`── ${data.message}`, "step");
            break;
          case "log":
            addLog(data.message, data.style || "info");
            break;
          case "structure":
            setStructure(data.summary);
            addLog(data.summary, "info");
            break;
          case "dockerfile":
            setDockerfile(data.content);
            addLog(`Dockerfile generated (attempt ${data.attempt})`, "success");
            break;
          case "build_result":
            if (data.success) {
              addLog(`Build succeeded on attempt ${data.attempt} ✓`, "success");
            } else {
              addLog(`Build attempt ${data.attempt} failed:`, "error");
              addLog(data.output.slice(-1200), "error");
            }
            break;
          case "run_result":
            addLog(data.output, data.success ? "success" : "warn");
            break;
          case "done":
            setCurrentStep(7);
            setContainerOk(data.container_ok);
            setStatus("done");
            es.close();
            break;
          case "error":
            setErrorMsg(data.message);
            setStatus("error");
            es.close();
            break;
          default:
            break;
        }
      };

      es.onerror = () => {
        if (status === "running") {
          setErrorMsg("Connection to server lost.");
          setStatus("error");
        }
        es.close();
      };

    } catch (e) {
      setErrorMsg(e.message);
      setStatus("error");
    }
  };

  const reset = () => {
    setStatus("idle");
    setCurrentStep(0);
    setLogs([]);
    setDockerfile("");
    setErrorMsg("");
    setContainerOk(null);
  };

  return (
    <div style={{
      minHeight: "100vh",
      background: "#080808",
      color: "#d0d0d0",
      fontFamily: "'Space Mono', monospace",
      padding: "0 1rem 4rem",
    }}>
      {/* Header */}
      <header style={{
        borderBottom: "1px solid #1a1a1a",
        padding: "1.5rem 0",
        marginBottom: "2rem",
        display: "flex",
        alignItems: "baseline",
        gap: "1rem",
      }}>
        <div>
          <span style={{
            fontSize: "1.6rem",
            fontWeight: 700,
            color: "#fff",
            letterSpacing: "-0.02em",
          }}>
            🐳 DockerForge
          </span>
          <span style={{
            fontSize: "0.7rem",
            color: "#444",
            marginLeft: "1rem",
            letterSpacing: "0.15em",
          }}>
            AI-POWERED DOCKERFILE GENERATOR
          </span>
        </div>
        <div style={{ marginLeft: "auto", fontSize: "0.65rem", color: "#333" }}>
          Powered by Claude
        </div>
      </header>

      <div style={{ maxWidth: "860px", margin: "0 auto" }}>

        {/* URL input */}
        <div style={{
          display: "flex",
          gap: "0.75rem",
          marginBottom: "2rem",
          alignItems: "stretch",
        }}>
          <div style={{
            flex: 1,
            position: "relative",
            display: "flex",
            alignItems: "center",
            background: "#0e0e0e",
            border: "1px solid #222",
            borderRadius: "4px",
            padding: "0 1rem",
          }}>
            <span style={{ color: "#444", marginRight: "0.5rem", fontSize: "0.85rem" }}>
              github.com/
            </span>
            <input
              value={url}
              onChange={e => setUrl(e.target.value)}
              onKeyDown={e => e.key === "Enter" && handleStart()}
              placeholder="owner/repo  (full URL accepted)"
              disabled={status === "running"}
              style={{
                flex: 1,
                background: "transparent",
                border: "none",
                outline: "none",
                color: "#e0e0e0",
                fontFamily: "'Space Mono', monospace",
                fontSize: "0.85rem",
                padding: "0.85rem 0",
              }}
            />
          </div>
          <button
            onClick={status === "done" || status === "error" ? reset : handleStart}
            disabled={status === "running"}
            style={{
              padding: "0 1.8rem",
              background: status === "running" ? "#1a1a1a"
                        : status === "done"    ? "#003d1a"
                        : "#003d1a",
              color: status === "running" ? "#444"
                   : "#00ff87",
              border: `1px solid ${status === "running" ? "#222" : "#00ff87"}`,
              borderRadius: "4px",
              cursor: status === "running" ? "not-allowed" : "pointer",
              fontFamily: "'Space Mono', monospace",
              fontSize: "0.8rem",
              letterSpacing: "0.05em",
              transition: "all 0.2s",
              whiteSpace: "nowrap",
            }}
          >
            {status === "running" ? "RUNNING…"
           : status === "done"   ? "↺ RESET"
           : status === "error"  ? "↺ RETRY"
           : "▶ FORGE"}
          </button>
        </div>

        {/* Example repos */}
        {status === "idle" && (
          <div style={{ marginBottom: "2rem", fontSize: "0.7rem", color: "#333" }}>
            Try:{" "}
            {[
              "https://github.com/tiangolo/fastapi",
              "https://github.com/expressjs/express",
              "https://github.com/pallets/flask",
            ].map(ex => (
              <button key={ex} onClick={() => setUrl(ex)} style={{
                background: "none", border: "none", color: "#444",
                cursor: "pointer", fontFamily: "inherit", fontSize: "inherit",
                textDecoration: "underline", marginRight: "1rem",
              }}>
                {ex.replace("https://github.com/", "")}
              </button>
            ))}
          </div>
        )}

        {/* Step bar */}
        {status !== "idle" && <StepBar current={currentStep} />}

        {/* Terminal log */}
        {logs.length > 0 && (
          <div ref={logsRef} style={{
            background: "#030303",
            border: "1px solid #1a1a1a",
            borderRadius: "4px",
            padding: "1rem",
            maxHeight: "320px",
            overflowY: "auto",
            marginBottom: "1.5rem",
          }}>
            {logs.map((entry, i) => <LogLine key={i} entry={entry} />)}
            {status === "running" && (
              <div style={{
                color: "#ffdd00",
                fontFamily: "'Space Mono', monospace",
                fontSize: "0.78rem",
                marginTop: "0.4rem",
                animation: "blink 1s step-end infinite",
              }}>▊</div>
            )}
          </div>
        )}

        {/* Error banner */}
        {status === "error" && (
          <div style={{
            background: "#1a0008",
            border: "1px solid #ff4d6d",
            borderRadius: "4px",
            padding: "1rem",
            color: "#ff4d6d",
            fontSize: "0.8rem",
            marginBottom: "1.5rem",
          }}>
            ✗ {errorMsg}
          </div>
        )}

        {/* Done banner */}
        {status === "done" && (
          <div style={{
            background: "#001a09",
            border: "1px solid #00ff87",
            borderRadius: "4px",
            padding: "1rem",
            color: "#00ff87",
            fontSize: "0.8rem",
            marginBottom: "1rem",
          }}>
            ✓ Dockerfile generated and verified.{" "}
            {containerOk === true  && "Container started successfully."}
            {containerOk === false && "Container started but exited — check logs above."}
          </div>
        )}

        {/* Dockerfile viewer */}
        {dockerfile && <DockerfileViewer content={dockerfile} />}
      </div>

      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&display=swap');
        * { box-sizing: border-box; }
        body { margin: 0; }
        ::-webkit-scrollbar { width: 6px; height: 6px; }
        ::-webkit-scrollbar-track { background: #0a0a0a; }
        ::-webkit-scrollbar-thumb { background: #222; border-radius: 3px; }
        @keyframes blink { 50% { opacity: 0; } }
      `}</style>
    </div>
  );
}
