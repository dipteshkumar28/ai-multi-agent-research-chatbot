import React from "react";
import { Plus, Trash2, ChevronLeft, ChevronRight, Bot, Clock } from "lucide-react";
import { formatDistanceToNow } from "date-fns";

export default function Sidebar({
  open,
  sessions,
  activeSessionId,
  onSelectSession,
  onNewSession,
  onDeleteSession,
  onToggle,
}) {
  return (
    <>
      {/* Toggle tab */}
      <button className="sidebar-toggle" onClick={onToggle} title={open ? "Close sidebar" : "Open sidebar"}>
        {open ? <ChevronLeft size={16} /> : <ChevronRight size={16} />}
      </button>

      <aside className={`sidebar ${open ? "open" : "closed"}`}>
        {/* Brand */}
        <div className="sidebar-header">
          <div className="brand">
            <div className="brand-icon">
              <Bot size={18} />
            </div>
            <span className="brand-name">ResearchAI</span>
          </div>
          <button className="btn-new" onClick={onNewSession} title="New Research">
            <Plus size={16} />
            <span>New</span>
          </button>
        </div>

        {/* Sessions list */}
        <div className="sidebar-section-label">
          <Clock size={12} />
          Recent Research
        </div>

        <nav className="sessions-list">
          {sessions.length === 0 ? (
            <div className="empty-sessions">
              <p>No research sessions yet.</p>
              <p>Start a new query above.</p>
            </div>
          ) : (
            sessions.map((s) => (
              <div
                key={s.id}
                className={`session-item ${activeSessionId === s.id ? "active" : ""}`}
                onClick={() => onSelectSession(s.id)}
              >
                <div className="session-title">{s.title}</div>
                <div className="session-meta">
                  {s.updated_at
                    ? formatDistanceToNow(new Date(s.updated_at.endsWith("Z") ? s.updated_at :`${s.updated_at}Z`), { addSuffix: true })
                    : ""}
                </div>
                <button
                  className="session-delete"
                  onClick={(e) => {
                    e.stopPropagation();
                    onDeleteSession(s.id);
                  }}
                  title="Delete session"
                >
                  <Trash2 size={13} />
                </button>
              </div>
            ))
          )}
        </nav>

        {/* Footer */}
        <div className="sidebar-footer">
          <div className="stack-badge">
           <span>Made with ❤️ by Diptesh</span>
          </div>
        </div>
      </aside>
    </>
  );
}
