const KEY="research_assistant_access_token";
export const getToken=()=>window.sessionStorage.getItem(KEY);
export const setToken=(value)=>value?window.sessionStorage.setItem(KEY,value):window.sessionStorage.removeItem(KEY);
export async function apiFetch(url,options={}){
 const headers=new Headers(options.headers||{}),token=getToken();
 if(token)headers.set("Authorization","Bearer "+token);
 const response=await fetch(url,{...options,headers});
 if(response.status===401&&token){setToken(null);window.dispatchEvent(new Event("auth:expired"));}
 return response;
}