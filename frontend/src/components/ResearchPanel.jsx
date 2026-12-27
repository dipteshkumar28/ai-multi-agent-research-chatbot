import React, { useState, useEffect, useRef } from "react";
import { apiFetch } from "../auth";
import { Search, Download, RotateCcw, Database } from "lucide-react";
import AgentPipeline from "./AgentPipeline";
import ReportView from "./ReportView";
import MemoryDashboard from "./MemoryDashboard";

const AGENT_ORDER = ["planner", "search", "writer", "challenger", "reviewer"];

const AGENT_INFO = {
  planner: { label: "Planner Agent", icon: "🗺️", color: "#8b5cf6" },
  search:  { label: "Search Agent",  icon: "🔍", color: "#3b82f6" },
  writer:  { label: "Writer Agent",  icon: "✍️", color: "#10b981" },
  challenger:{ label: "Research Challenger", icon: "⚖️", color: "#eab308" },
  reviewer:{ label: "Reviewer Agent",icon: "✅", color: "#f59e0b" },
};

export default function ResearchPanel({ sessionId, onSessionCreated, onSessionsRefresh }) {
  const [query, setQuery] = useState("");
  const [researcherId, setResearcherId] = useState("");
  const [activeView, setActiveView] = useState("research");
  const [isRunning, setIsRunning] = useState(false);
  const [agents, setAgents] = useState({});       // { agentName: { status, output } }
  const [currentAgent, setCurrentAgent] = useState(null);
  const [finalReport, setFinalReport] = useState(null);
  const [reviewNotes, setReviewNotes] = useState(null);
  const [activeSessionId, setActiveSessionId] = useState(sessionId);
  const [loadedSession, setLoadedSession] = useState(null);
  const [activeTab, setActiveTab] = useState("pipeline"); // "pipeline" | "report"
  const abortRef = useRef(null);

  // Load existing session
  useEffect(() => {
    if (sessionId) {
      loadSession(sessionId);
    } else {
      resetState();
    }
    setActiveSessionId(sessionId);
  }, [sessionId]);

  const loadSession = async (id) => {
    try {
      const res = await apiFetch(`/api/sessions/${id}`);
      const data = await res.json();
      setLoadedSession(data);
      // Find last assistant message as the report
      const msgs = data.messages || [];
      const last = msgs.filter((m) => m.role === "assistant").slice(-1)[0];
      if (last) {
        setFinalReport(last.content);
        setActiveTab("report");
      }
    } catch (e) {
      console.error(e);
    }
  };

  const resetState = () => {
    setAgents({});
    setCurrentAgent(null);
    setFinalReport(null);
    setReviewNotes(null);
    setLoadedSession(null);
    setActiveTab("pipeline");
  };

  const handleSubmit = async (e) => {
    e?.preventDefault();
    if (!query.trim() || isRunning) return;

    resetState();
    setIsRunning(true);
    setActiveTab("pipeline");

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const res = await apiFetch("/api/research/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: query.trim(), session_id: activeSessionId, researcher_id: researcherId.trim() || null }),
        signal: controller.signal,
      });

      if (!res.ok) { const data = await res.json().catch(() => ({})); throw new Error(data.detail || "Research request failed."); }
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split(/\r?\n\r?\n/);
        buffer = frames.pop() || "";

        for (const frame of frames) {
          processSseFrame(frame, handleStreamMessage);
        }
      }

      buffer += decoder.decode();
      if (buffer.trim()) {
        processSseFrame(buffer, handleStreamMessage);
      }

    } catch (err) {
      if (err.name !== "AbortError") console.error(err);
    } finally {
      setIsRunning(false);
    }
  };

  const handleStreamMessage = (msg) => {
    switch (msg.type) {
      case "session":
        setActiveSessionId(msg.session_id);
        onSessionCreated?.(msg.session_id);
        break;

      case "agent_start":
        setCurrentAgent(msg.agent);
        setAgents((prev) => ({
          ...prev,
          [msg.agent]: { status: "running", output: null },
        }));
        break;

      case "agent_done":
        setAgents((prev) => ({
          ...prev,
          [msg.agent]: { status: "done", output: msg.output },
        }));
        if (msg.is_final) {
          setFinalReport(msg.output);
          setReviewNotes(msg.review_notes);
          setCurrentAgent(null);
          setActiveTab("report");
          onSessionsRefresh?.();
        }
        break;

      case "error":
        setAgents((prev) => ({
          ...prev,
          error: msg.message,
        }));
        break;

      default:
        break;
    }
  };

  const handleStop = () => {
    abortRef.current?.abort();
    setIsRunning(false);
  };

  const handleExportPDF = async () => {
    if (!activeSessionId) return;
    const res = await apiFetch(`/api/export/pdf/${activeSessionId}`, { method: "POST" });
    if (!res.ok) { const data = await res.json().catch(() => ({})); window.alert(data.detail || "Could not export report."); return; }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `research-report-${activeSessionId.slice(0, 8)}.pdf`;
    a.click();
  };

  const handleReset = () => {
    handleStop();
    setQuery("");
    resetState();
    setActiveSessionId(null);
  };

  const completedAgents = Object.values(agents).filter((a) => a.status === "done").length;
  const progress = AGENT_ORDER.length > 0 ? (completedAgents / AGENT_ORDER.length) * 100 : 0;

  return (
    <div className="research-panel">
      {/* Header */}
      <div className="panel-header">
        <div className="panel-title">
          <h1>AI Research Assistant</h1>
        </div>
        <div className="panel-actions">
          <button
            className="btn-export"
            onClick={() => setActiveView(activeView === "research" ? "memory" : "research")}
          >
            <Database size={15} />
            {activeView === "research" ? "Research Memory" : "Research"}
          </button>
          {activeView === "research" && finalReport && (
            <button className="btn-export" onClick={handleExportPDF}>
              <Download size={15} />
              Export PDF
            </button>
          )}
          <button className="btn-reset" onClick={handleReset} title="Reset">
            <RotateCcw size={15} />
          </button>
        </div>
      </div>

      {activeView === "memory" ? (
        <MemoryDashboard
          researcherId={researcherId}
          onResearcherIdChange={setResearcherId}
        />
      ) : (
        <>
      {/* Search bar */}
      <form className="search-form" onSubmit={handleSubmit}>
        <div className="search-wrap">
          <Search size={18} className="search-icon" />
          <input
            className="search-input"
            type="text"
            placeholder="Ask anything... e.g. 'What are the latest advancements in quantum computing?'"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            disabled={isRunning}
          />
          {isRunning ? (
            <button type="button" className="btn-stop" onClick={handleStop}>
              Stop
            </button>
          ) : (
            <button type="submit" className="btn-research" disabled={!query.trim()}>
              Research
            </button>
          )}
        </div>

        <div className="memory-workspace-row">
          <label htmlFor="researcher-memory-id">Research memory workspace (optional)</label>
          <input
            id="researcher-memory-id"
            className="memory-workspace-input"
            type="text"
            value={researcherId}
            onChange={(e) => setResearcherId(e.target.value)}
            placeholder="e.g. demo-researcher"
            disabled={isRunning}
          />
        </div>

        {/* Progress bar */}
        {isRunning && (
          <div className="progress-bar">
            <div className="progress-fill" style={{ width: `${progress}%` }} />
          </div>
        )}
      </form>

      {/* Tabs */}
      {(Object.keys(agents).length > 0 || finalReport) && (
        <div className="tabs">
          <button
            className={`tab ${activeTab === "pipeline" ? "active" : ""}`}
            onClick={() => setActiveTab("pipeline")}
          >
            Agent Pipeline
            {isRunning && <span className="tab-dot" />}
          </button>
          <button
            className={`tab ${activeTab === "report" ? "active" : ""}`}
            onClick={() => setActiveTab("report")}
            disabled={!finalReport}
          >
            Research Report
            {finalReport && !isRunning && <span className="tab-check">✓</span>}
          </button>
        </div>
      )}

      {/* Content */}
      <div className="panel-body">
        {!Object.keys(agents).length && !finalReport && (
          <EmptyState />
        )}

        {activeTab === "pipeline" && Object.keys(agents).length > 0 && (
          <AgentPipeline
            agents={agents}
            currentAgent={currentAgent}
            agentOrder={AGENT_ORDER}
            agentInfo={AGENT_INFO}
          />
        )}

        {activeTab === "report" && finalReport && (
          <ReportView
            report={finalReport}
            reviewNotes={reviewNotes}
            query={loadedSession?.title || query}
          />
        )}
      </div>
        </>
      )}
    </div>
  );
}

function EmptyState() {
  const examples = [
    "Impact of AI on software engineering jobs in 2024",
    "Latest developments in nuclear fusion energy",
    "How does Retrieval Augmented Generation work?",
    "Climate change mitigation strategies comparison",
  ];

  return (
    <div className="empty-state">
      <div className="empty-icon">🔬</div>
      <h2>Start a Research Query</h2>
      <p>Our research workflow will plan, synthesize, challenge assumptions, and review a comprehensive report.</p>
      <div className="example-queries">
        <p className="example-label">Try asking about:</p>
        <div className="examples-grid">
          {examples.map((ex, i) => (
            <div key={i} className="example-chip">{ex}</div>
          ))}
        </div>
      </div>
      <div className="agent-flow-preview">
        {["🗺️ Planner", "🔍 Search", "✍️ Writer", "⚖️ Challenger", "✅ Reviewer"].map((a, i, arr) => (
          <React.Fragment key={a}>
            <span className="flow-agent">{a}</span>
            {i < arr.length - 1 && <span className="flow-arrow">→</span>}
          </React.Fragment>
        ))}
      </div>
    </div>
  );
}


function processSseFrame(frame, onMessage) {
  const data = frame
    .split(/\r?\n/)
    .filter((line) => line.startsWith("data:"))
    .map((line) => line.slice(5).trim())
    .join("\n");

  if (!data) return;

  try {
    onMessage(JSON.parse(data));
  } catch (error) {
    console.error("Could not parse research stream event", error, data);
  }
}
