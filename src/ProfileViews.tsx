import {useState} from "react";
import {t} from "./i18n";
import {initial,type Filters} from "./data";
import {validBasics,validResearch} from "./ResearchFilters";
import {profileGroups,profilePositionOrder} from "./profileLayout";
import {defaultView,type ProfileView} from "./profileInteraction";

type Saved={name:string;view:ProfileView;filters:Filters};
function valid(item:Saved){
 const {view:v,filters:{research,...basic},name}=item;
 const pick=v.pinned;
 return typeof name==="string" && name.trim() && validBasics(basic,true) && validResearch(research)
   && [v.search,v.holding,v.position,v.seats,v.depth].every(x=>typeof x==="string")
   && (!v.position||profilePositionOrder.includes(v.position))
   && ["","under10","mid10","mid20","over40"].includes(v.depth)
   && ["hits","opportunities","missed"].includes(v.outcome)
   && (!pick||pick.stat==="@sample"||profileGroups.some(g=>g.stats.includes(pick.stat)))
   && (!pick?.position||profilePositionOrder.includes(pick.position))
   && (!v.advanced||["hero","vs","missed"].includes(v.advanced))
   && v.local && typeof v.local==="object" && Object.values(v.local).every(x=>typeof x==="string"||x===true);
}
function read(key:string):Saved[]{
 try{
  const items=JSON.parse(localStorage.getItem(key)??"[]");
  return Array.isArray(items)?items.filter(item=>{try{return valid(item);}catch{return false;}}):[];
 }catch{return [];}
}
export type ViewControls={view:ProfileView;change:(view:ProfileView)=>void};
export function ProfileViews({view,change,stage,filters,restore}:ViewControls&{
 stage:string;filters:Filters;restore:(value:Filters)=>void
}){
 const key="mbr-profile-views-v1-"+stage;
 const [items,setItems]=useState(()=>read(key));
 const [editing,edit]=useState(false),[name,rename]=useState(""),[failed,fail]=useState(false);
 const index=items.findIndex(i=>i.name===name.trim());
 function write(next:Saved[]){
  try{localStorage.setItem(key,JSON.stringify(next));setItems(next);fail(false);edit(false);rename("");}
  catch{fail(true);}
 }
 return <div className="profile-views">
  <select className="btn" aria-label={t("Saved views")} value="" disabled={!items.length} onChange={e=>{
    const item=items[Number(e.target.value)];
    change(item.view);restore({...initial,...item.filters});edit(false);rename("");
  }}>
   <option value="" disabled>{t("Saved views")} ({items.length})</option>
   {items.map(({name},i)=><option key={name} value={i}>{name}</option>)}
  </select>
  <button className="btn" aria-expanded={editing} onClick={()=>edit(!editing)}>{t("Save view")}</button>
  <button className="btn" onClick={()=>{change(defaultView);edit(false);}}>{t("Reset profile")}</button>
  {editing&&<form className="panel profile-save" onSubmit={e=>{
    e.preventDefault();
    if(name.trim()&&index<0)write([...items,{name:name.trim(),view,filters}]);
  }} onKeyDown={e=>{if(e.key==="Escape")edit(false);}}>
   <span>{t("Includes applied global filters, profile and detail. Loading replaces current filters.")}</span>
   <input autoFocus aria-label={t("View name")} placeholder={t("View name")} value={name} maxLength={60} onChange={e=>rename(e.target.value)}/>
   {index<0?<button className="btn primary" disabled={!name.trim()}>{t("Save")}</button>:
    <button className="btn primary" type="button" onClick={()=>write(items.map((item,i)=>i===index?{...item,view,filters}:item))}>{t("Overwrite")}</button>}
   {items.map((item,i)=><div key={item.name}><button type="button" onClick={()=>rename(item.name)}>{item.name}</button>
    <button className="btn" type="button" onClick={()=>write(items.filter((_,k)=>i!==k))}>{t("Delete")}</button></div>)}
   {failed&&<span role="alert">{t("Could not save views")}</span>}
  </form>}
 </div>;
}
