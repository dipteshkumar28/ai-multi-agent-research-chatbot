import React,{useState,useEffect} from "react";
import Sidebar from "./components/Sidebar";import ResearchPanel from "./components/ResearchPanel";import AuthScreen from "./components/AuthScreen";import {apiFetch,getToken,setToken} from "./auth";import "./styles/app.css";
export default function App(){
 const [user,setUser]=useState(null),[ready,setReady]=useState(false),[sessions,setSessions]=useState([]),[activeSessionId,setActiveSessionId]=useState(null),[sidebarOpen,setSidebarOpen]=useState(true);
 useEffect(()=>{let mounted=true;const expired=()=>{setToken(null);setUser(null);setSessions([]);setActiveSessionId(null);setReady(true)};window.addEventListener("auth:expired",expired);
 if(!getToken())setReady(true);else apiFetch("/api/auth/me").then(async r=>{const d=await r.json();if(!r.ok)throw Error(d.detail);if(mounted)setUser(d.user)}).catch(()=>setToken(null)).finally(()=>{if(mounted)setReady(true)});
 return()=>{mounted=false;window.removeEventListener("auth:expired",expired)}},[]);
 const authenticated=d=>{setToken(d.access_token);setUser(d.user);setSessions([]);setActiveSessionId(null)};
 const signOut=()=>{setToken(null);setUser(null);setSessions([]);setActiveSessionId(null)};
 const fetchSessions=async()=>{if(!user)return;try{const r=await apiFetch("/api/sessions");const d=await r.json();if(r.ok)setSessions(d.sessions||[])}catch(e){console.error(e)}};
 useEffect(()=>{if(user)fetchSessions()},[user]);
 const remove=async id=>{const r=await apiFetch("/api/sessions/"+encodeURIComponent(id),{method:"DELETE"});if(r.ok){if(activeSessionId===id)setActiveSessionId(null);fetchSessions()}};
 if(!ready)return <div className="auth-loading">Loading secure workspace...</div>;
 if(!user)return <AuthScreen onAuthenticated={authenticated}/>;
 return <div className="app"><Sidebar open={sidebarOpen} sessions={sessions} activeSessionId={activeSessionId} onSelectSession={setActiveSessionId} onNewSession={()=>setActiveSessionId(null)} onDeleteSession={remove} onToggle={()=>setSidebarOpen(x=>!x)}/><main className={"main-content "+(sidebarOpen?"sidebar-open":"")}><div className="app-account-bar"><span>{user.display_name||user.email}</span><button onClick={signOut}>Sign out</button></div><ResearchPanel sessionId={activeSessionId} onSessionCreated={id=>{setActiveSessionId(id);fetchSessions()}} onSessionsRefresh={fetchSessions}/></main></div>;
}