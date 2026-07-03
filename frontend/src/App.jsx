import React, { useState, useEffect } from "react";
import Sidebar from "./components/Sidebar";
import ResearchPanel from "./components/ResearchPanel";
import "./styles/app.css";

export default function App() {
  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(true);

  const fetchSessions = async () => {
    try {
      const res = await fetch("/api/sessions");
      const data = await res.json();
      setSessions(data.sessions || []);
    } catch (e) {
      console.error("Failed to fetch sessions", e);
    } 
  };

  useEffect(() => {
    fetchSessions();
  }, []);

  const handleNewSession = () => {
    setActiveSessionId(null);
  };

  const handleSessionCreated = (sessionId) => {
    setActiveSessionId(sessionId);
    fetchSessions();
  };

  const handleDeleteSession = async (sessionId) => {
    await fetch(`/api/sessions/${sessionId}`, { method: "DELETE" });
    if (activeSessionId === sessionId) setActiveSessionId(null);
    fetchSessions();
  };

  return (
    <div className="app">
      <Sidebar
        open={sidebarOpen}
        sessions={sessions}
        activeSessionId={activeSessionId}
        onSelectSession={setActiveSessionId}
        onNewSession={handleNewSession}
        onDeleteSession={handleDeleteSession}
        onToggle={() => setSidebarOpen((o) => !o)}
      />
      <main className={`main-content ${sidebarOpen ? "sidebar-open" : ""}`}>
        <ResearchPanel
          sessionId={activeSessionId}
          onSessionCreated={handleSessionCreated}
          onSessionsRefresh={fetchSessions}
        />
      </main>
    </div>
  );
}
