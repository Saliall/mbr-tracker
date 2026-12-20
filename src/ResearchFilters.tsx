import {LineBuilder,type Rule,describeRule,validTree} from "./LineBuilder";
import {getLanguage} from "./i18n";
import "./line-builder.css";
import {useRef,useState,type Dispatch,type SetStateAction} from "react";
import {formatMessage,t} from "./i18n";
import {handClasses} from "./RangeEditor";
import type {Filters} from "./data";

const groups = [
  ["Preflop", [
    ["pre_event","Preflop event",[["limp","Limp"],["open","Open raise"],["call_open","Call vs open"],["threebet","3bet"],["fourbet","4bet"],["squeeze","Squeeze"],["fold_threebet","Fold vs 3bet"],["push","Hero all-in preflop"],["call_push","Call push"],["open_push","Open shove"],["cold_call","Cold Call"],["rejam","Rejam"],["call_direct_push","Call direct shove"],["fold_fourbet","Fold vs 4-Bet"]]],
    ["pots","Pot type",[["unraised","Unraised"],["single","Single-raised pot"],["threebet","3-bet pot"],["fourbet","4-bet pot"],["reraised","Reraised"]]],
    ["table_players","Players dealt in",Array.from({length:8},(_,i)=>[String(i+2),String(i+2)])],
    ["opponent","Sole opponent position",["UTG","UTG+1","MP","MP+1","HJ","CO","BTN","BTN/SB","SB","BB"].map(x=>[x,x])]
  ]],
  ["Postflop", [
    ["post_street","Street seen",[["flop","Flop"],["turn","Turn"],["river","River"]]],
    ["post_action","Postflop action",[["bets","Bets"],["checks","Checks"],["calls","Calls"],["raises","Raises"],["folds","Folds"],["cbet","Continuation bet"],["fold_cbet","Fold to continuation bet"],["check_raise","Check raise"],["missed_cbet","Missed Flop C-Bet"],["delayed_cbet","Delayed Turn C-Bet"],["turn_probe","Turn probe"]]],
    ["relative","Relative position",[["ip","In position (IP)"],["oop","Out of position (OOP)"]]]
  ]],
  ["Results", [
    ["outcome","Net result",[["won","Won"],["lost","Lost"],["flat","Even"]]],
    ["showdown","Hero showdown",[["yes","Yes"],["no","No"]]],
  ]]
] as const;
const numeric = [["net_min","Net min"],["net_max","Net max"],["delta_min","Net minus EV min"],["delta_max","Net minus EV max"]] as const;
const selectFields = groups.flatMap(([,items])=>items as readonly (readonly [string,string,readonly (readonly string[])[]])[]);
const inputNames:Record<string,string> = Object.fromEntries([...selectFields,...numeric].map(([key,title])=>[key,title]));
const allowed:Record<string,readonly (readonly string[])[]> = Object.fromEntries(selectFields.map(([key,,options])=>[key,options]));
export type Research = {tree?:Rule;holding?:string[]} & Partial<Record<
  "pre_event"|"pots"|"table_players"|"opponent"|"post_street"|"post_action"|"relative"|"outcome"|"showdown"|
  "net_min"|"net_max"|"delta_min"|"delta_max",string>>;
const basicKeys=["position","min_bb","max_bb","buyin","date_from","date_to","level"] as const;
type Basic=Omit<Filters,"research">;
type Saved = Record<string,{stage?:"rush"|"final";basic:Partial<Basic>;research:Research}>;

function clean(obj:unknown):Research {
  if(typeof obj!=="object"||!obj||Array.isArray(obj))return {};
  const next=Object.fromEntries(Object.entries(obj).filter(([k,v])=>typeof v==="string"&&v!==""&&
    (allowed[k]?.some(([value])=>v===value)||numeric.some(([key])=>k===key)&&Number.isFinite(Number(v))))) as Research;
  const tree=(obj as Research).tree;
  if(tree?.v===1&&Array.isArray(tree.items)&&tree.items.length)next.tree=tree;
  const holding=(obj as Research).holding;
  if(Array.isArray(holding)) {
    const valid=handClasses.filter(c=>holding.includes(c));
    if(valid.length) next.holding=valid;
  }
  if(!next.post_street) delete next.relative;
  return next;
}
export function normalizeResearch(value:Research):Research {
  return clean(value);
}
function getSaved():Saved {
  try {
    const s:unknown=JSON.parse(localStorage.getItem("mbr-research-presets-v1")??"null");
    return s&&typeof s==="object"&&!Array.isArray(s)?Object.fromEntries(Object.entries(s).map(([k,v])=>{
      const valid=v&&typeof v==="object";
      const basic=Object.fromEntries(basicKeys.filter(key=>valid&&typeof v.basic?.[key]==="string").map(key=>[key,v.basic[key]]));
      return [k,{basic,stage:valid&&(v.stage==="rush"||v.stage==="final")?v.stage:undefined,research:clean(valid&&v.research?v.research:v)}];
    })):{};
  } catch {return {};}
}
export function researchCount(r:Research){return Object.keys(clean(r)).length;}

export function ResearchFilters({stage,changeStage,draft,basics,setDraft,applied,apply,loadPreset}:{
  stage:"rush"|"final";changeStage:(stage:"rush"|"final")=>void;
  draft:Research;basics:Basic;setDraft:Dispatch<SetStateAction<Research>>;applied:Research;apply:(value:Research)=>void;
  loadPreset:(value:Partial<Basic>&{research:Research})=>void;
}) {
  const [presets,setPresets]=useState(getSaved),[name,setName]=useState(""),[saveError,setSaveError]=useState(false);
  const [transfer,text]=useState("");
  const panel=useRef<HTMLDetailsElement>(null);
  const selected=new Set(draft.holding??[]);
  const combos=Array.from(selected).reduce((sum,h)=>sum+(h.length===2?6:h.endsWith("s")?4:12),0);
  const update=(key:string,value:string|string[])=>setDraft(prev=>{
    const next={...prev,[key]:value};
    if(key==="post_street"&&!value)delete next.relative;
    return next;
  });
  const remove=(key:string)=>{
    const without=(r:Research)=>{const rest={...r} as Record<string,unknown>;delete rest[key];return clean(rest);};
    setDraft(without(draft));
    apply(without(applied));
  };
  const ru=getLanguage()==="ru";
  function persist(next:Saved){
    try {localStorage.setItem("mbr-research-presets-v1",JSON.stringify(next));setPresets(next);setSaveError(false);}
    catch {setSaveError(true);}
  }
  function save() {
    const title=name.trim().slice(0,40);
    if(!title)return;
    persist({...presets,[title]:{stage,basic:basics,research:clean(draft)}});
  }
  function importDraft(){
    try {
      const item=JSON.parse(transfer);
      if(item?.version!==1||!['rush','final'].includes(item.stage)||!item.basic||!item.research||
        !basicKeys.every(k=>typeof item.basic[k]==='string'&&item.basic[k].length<40)||
        item.research.tree&&!validTree(item.research.tree))throw Error();
      const research=clean(item.research);
      if(JSON.stringify(research)!==JSON.stringify(item.research))throw Error();
      const basic=Object.fromEntries(basicKeys.map(k=>[k,item.basic[k]]));
      changeStage(item.stage);loadPreset({...basic,research});setSaveError(false);
    } catch {setSaveError(true)}
  }
  const quickSets=[["Pairs",(h:string)=>h.length===2],["Suited",(h:string)=>h.endsWith("s")],["Offsuit",(h:string)=>h.endsWith("o")],["Select all hands",()=>true],["Clear matrix",()=>false]] as const;
  const draftValues=draft as Record<string,string>;
  return <div className="research-control">
    <details className="research-panel" ref={panel} onKeyDown={e=>{if(e.key==="Escape"&&panel.current){e.preventDefault();panel.current.open=false;}}}><summary>{t("Advanced hand filters")}{researchCount(draft)>0&& <b> {researchCount(draft)}</b>}</summary>
      <div className="research-popup">
        <fieldset className="research-matrix-box"><legend>{t("Hero starting hands")}</legend>
          <div className="research-quick">{quickSets.map(([title,predicate])=><button type="button" className="btn" key={title}
            onClick={()=>update("holding",handClasses.filter(predicate))}>{t(title)}</button>)}</div>
          <div className="research-matrix" role="group" aria-label={t("Starting-hand matrix")}>
            {handClasses.map(h=><button type="button" key={h} className={h.length===2?"pair":h.endsWith("s")?"suited":"offsuit"}
              aria-pressed={selected.has(h)} onClick={()=>setDraft(prev=>{
                const set=new Set(prev.holding??[]);
                if(set.has(h))set.delete(h);else set.add(h);
                return {...prev,holding:handClasses.filter(x=>set.has(x))};
              })}>{h}</button>)}
          </div>
          <p aria-live="polite">{formatMessage("{combos} of 1,326 combinations",{combos})} · {t("Only dealt Hero cards match a matrix selection.")}</p>
        </fieldset>
        <div className="research-options">
          <button type="submit" className="btn primary" onClick={()=>{if(panel.current)panel.current.open=false;}}>{t("Apply hand filters")}</button>
          <LineBuilder ru={ru} tree={draft.tree} change={tree=>setDraft(prev=>({...prev,tree}))}/>
          {groups.map(([group,items])=><fieldset key={group}><legend>{t(group)}</legend><div className="research-fields">
            {items.map(([key,label,options])=><label key={key}>{t(label)}<select aria-label={t(label)} value={draftValues[key]??""}
              disabled={key==="relative"&&!draft.post_street} onChange={e=>update(key,e.target.value)}><option value="">{t("All")}</option>
              {options.map(([value,title])=><option key={value} value={value}>{t(title)}</option>)}</select></label>)}
            {group==="Results"&&numeric.map(([key,label])=><label key={key}>{t(label)}<input aria-label={t(label)} type="number" step="any"
              value={draftValues[key]??""} onChange={e=>update(key,e.target.value)}/></label>)}
          </div></fieldset>)}
          <small>{t("Result limits are in chips. Opponent and IP/OOP filters exclude ambiguous spots.")}</small>
          <div className="research-presets">
            <label>{t("Filter preset name")}<input aria-label={t("Filter preset name")} type="text" maxLength={40} value={name} onChange={e=>setName(e.target.value)}/></label>
            <button type="button" className="btn" disabled={!name.trim()} onClick={save}>{t("Save filter preset")}</button>
            {Object.keys(presets).length>0&&<label>{t("Load filter preset")}<select aria-label={t("Load filter preset")} value="" onChange={e=>{if(e.target.value){setName(e.target.value);const preset=presets[e.target.value];if(preset.stage)changeStage(preset.stage);loadPreset({...preset.basic,research:preset.research});}}}>
              <option value="">{t("Presets…")}</option>{Object.keys(presets).sort().map(k=><option key={k}>{k}</option>)}</select></label>}
            {Object.prototype.hasOwnProperty.call(presets,name)&&<><button className="btn" type="button" onClick={()=>{let i=2;let copy;do{copy=`${name.slice(0,32)} (${i++})`}while(Object.prototype.hasOwnProperty.call(presets,copy));persist({...presets,[copy]:presets[name]});setName(copy)}}>{ru?"Копия":"Duplicate"}</button>
            <button type="button" className="btn" onClick={()=>{const next={...presets};delete next[name];persist(next);setName("")}}>{ru?"Удалить":"Delete"}</button></>}
          </div>
          <details><summary>{ru?"Перенос пресета · JSON":"Transfer preset · JSON"}</summary>
            <textarea aria-label="JSON" rows={4} style={{width:"100%"}} maxLength={32000} value={transfer} onChange={e=>text(e.target.value)}/>
            <button type="button" className="btn" onClick={()=>text(JSON.stringify({version:1,stage,basic:basics,research:clean(draft)}))}>{ru?"Экспорт":"Export"}</button>
            <button type="button" className="btn" disabled={!transfer} onClick={importDraft}>{ru?"Загрузить в редактор":"Load into editor"}</button>
          </details>
          {saveError&&<span role="alert">{t("Unable to save filter preset.")}</span>}
        </div>
      </div>
    </details>
    <div className="research-active">{Object.entries(applied).map(([k,value])=>{
      const option=allowed[k]?.find(([v])=>v===value)?.[1];
      const label=k==="tree"?describeRule(value as Rule,ru):k==="holding"?t("Hero starting hands")+": "+(value as string[]).length:t(inputNames[k]??k)+": "+(option?t(option):value);
      return <button type="button" className="badge" key={k} title={label} onClick={()=>remove(k)} aria-label={t("Remove filter")+": "+label}>{label} ×</button>;
    })}</div>
  </div>;
}
