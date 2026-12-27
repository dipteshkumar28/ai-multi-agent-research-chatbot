import React,{useState} from "react";
export default function AuthScreen({onAuthenticated}){
 const [mode,setMode]=useState("login"),[email,setEmail]=useState(""),[password,setPassword]=useState(""),[name,setName]=useState(""),[busy,setBusy]=useState(false),[error,setError]=useState("");
 const register=mode==="register";
 async function submit(e){e.preventDefault();setBusy(true);setError("");try{
  const r=await fetch(register?"/api/auth/register":"/api/auth/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email,password,...(register?{display_name:name}:{})})});
  const data=await r.json().catch(()=>({}));if(!r.ok)throw new Error(data.detail||"Authentication failed.");onAuthenticated(data);
 }catch(err){setError(err.message)}finally{setBusy(false)}}
 return <main className="auth-screen"><section className="auth-card"><div className="auth-mark">RA</div><p className="auth-eyebrow">AI RESEARCH WORKSPACE</p><h1>{register?"Create your account":"Welcome back"}</h1><p className="auth-description">Sign in to access your private research sessions and memory workspace.</p>
 {error&&<div className="auth-error" role="alert">{error}</div>}
 <form className="auth-form" onSubmit={submit}>{register&&<label>Display name<input value={name} onChange={e=>setName(e.target.value)} maxLength={80} autoComplete="name"/></label>}
 <label>Email address<input type="email" required maxLength={254} autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)}/></label>
 <label>Password<input type="password" required minLength={register?8:1} maxLength={128} autoComplete={register?"new-password":"current-password"} value={password} onChange={e=>setPassword(e.target.value)}/></label>
 <button className="auth-submit" disabled={busy}>{busy?"Please wait...":register?"Create account":"Sign in"}</button></form>
 <p className="auth-switch">{register?"Already have an account?":"New to the workspace?"}<button type="button" onClick={()=>{setMode(register?"login":"register");setError("")}}>{register?"Sign in":"Create an account"}</button></p>
 <p className="auth-footnote">Use a unique password. Accounts are isolated from other users.</p></section></main>;
}