import React, { useState } from "react";
import { ChevronDown, ChevronUp, Loader } from "lucide-react";

export default function AgentPipeline({ agents, currentAgent, agentOrder, agentInfo }) {
  const [expanded, setExpanded] = useState({});

  const toggleExpand = (name) => {
    setExpanded((prev) => ({ ...prev, [name]: !prev[name] }));
  };

  const getStatus = (name) => {
    if (agents[name]?.status === "done") return "done";
    if (currentAgent === name) return "running";
    return "pending";
  };

  return (
    <div className="agent-pipeline">
      {agentOrder.map((name, idx) => {
        const info = agentInfo[name];
        const status = getStatus(name);
        const agentData = agents[name];
        const isExpanded = expanded[name];

        return (
          <div key={name} className={`agent-card ${status}`}>
            {/* Connector line */}
            {idx < agentOrder.length - 1 && (
              <div className={`connector ${status === "done" ? "active" : ""}`} />
            )}

            {/* Card header */}
            <div className="agent-header" onClick={() => agentData?.output && toggleExpand(name)}>
              <div className="agent-left">
                <div className={`agent-status-dot ${status}`}>
                  {status === "running" ? (
                    <Loader size={12} className="spin" />
                  ) : status === "done" ? (
                    "✓"
                  ) : (
                    idx + 1
                  )}
                </div>
                <span className="agent-icon">{info.icon}</span>
                <div className="agent-label-wrap">
                  <span className="agent-label">{info.label}</span>
                  <span className={`agent-status-text ${status}`}>
                    {status === "running"
                      ? " Processing..."
                      : status === "done"
                      ? " Completed"
                      : " Waiting"}
                  </span>
                </div>
              </div>
              {agentData?.output && (
                <button className="expand-btn">
                  {isExpanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                </button>
              )}
            </div>

            {/* Running pulse */}
            {status === "running" && (
              <div className="agent-thinking">
                <span className="dot-pulse" />
                <span className="dot-pulse" style={{ animationDelay: "0.2s" }} />
                <span className="dot-pulse" style={{ animationDelay: "0.4s" }} />
                <span className="thinking-text">Agent is working...</span>
              </div>
            )}

            {/* Expanded output */}
            {isExpanded && agentData?.output && (
              <div className="agent-output">
                <pre>{agentData.output}</pre>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
