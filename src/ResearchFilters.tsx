import {LineBuilder,type Rule,describeRule,validTree} from "./LineBuilder";
import {getLanguage} from "./i18n";
import "./line-builder.css";
import {useRef,useState,useEffect,type Dispatch,type SetStateAction} from "react";
import {formatMessage,t} from "./i18n";
import {matrixTarget} from "./profileNavigation";
import {handClasses} from "./RangeEditor";
import type {Filters} from "./data";
import {profilePositionOrder} from "./profileLayout";
import {validPostedBlindRange} from "./blindFilter";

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
const basicKeys=["position","min_bb","max_bb","buyin","date_from","date_to","level","bb_from","bb_to"] as const;
type Basic=Omit<Filters,"research">;
type Preset = {version?:1;stage?:"rush"|"final";basic:Partial<Basic>;research:Research;invalid?:boolean;raw?:unknown};
type Saved = Record<string,Preset>;
// Alpha.14.1 rewrites its entire preset map when saving. Preserve the legacy
// namespace for rollback; copy it on first alpha.15 save into a separate
// version-specific namespace. Neither version can erase the other's presets.
const LEGACY_PRESETS="mbr-research-presets-v1";
const PRESETS="mbr-research-presets-alpha15-v1";
const isRecord=(x:unknown):x is Record<string,unknown>=>!!x&&typeof x==="object"&&!Array.isArray(x);
const reversedResearchBounds=(v:Record<string,unknown>)=>
  [["net_min","net_max"],["delta_min","delta_max"]].some(([lo,hi])=>
    typeof v[lo]==="string"&&v[lo]!==""&&typeof v[hi]==="string"&&v[hi]!==""&&Number(v[lo])>Number(v[hi]));
export function validResearch(value:unknown):value is Research {
  if(!isRecord(value))return false;
  return Object.entries(value).every(([k,v])=>{
    if(v===undefined)return true;
    if(k==="tree")return validTree(v as Rule);
    if(k==="holding")return Array.isArray(v)&&v.length<=169&&v.every(h=>typeof h==="string"&&handClasses.includes(h));
    if(Object.prototype.hasOwnProperty.call(allowed,k))return typeof v==="string"&&(v===""||allowed[k].some(([x])=>x===v));
    if(numeric.some(([key])=>k===key))return typeof v==="string"&&(v===""||fieldNumber(v));
    return false;
  })&&(!value.relative||!!value.post_street)&&!reversedResearchBounds(value);
}
// Validate the text the control can actually display. Date.parse accepts
// impossible days by rolling them forward; Number also accepts hexadecimal
// and whitespace that a number input silently renders as blank.
const fieldNumber=(v:string)=>/^-?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(v)&&Number.isFinite(Number(v));
const fieldDate=(v:string)=>{
  if(!/^\d{4}-\d{2}-\d{2}$/.test(v)||v.startsWith("0000"))return false;
  const stamp=Date.parse(v+"T00:00:00Z");
  return Number.isFinite(stamp)&&new Date(stamp).toISOString().slice(0,10)===v;
};
function validBasics(obj:unknown,complete=false):obj is Partial<Basic>{
  if(!isRecord(obj)||Object.keys(obj).some(k=>!basicKeys.includes(k as typeof basicKeys[number])))return false;
  if(!basicKeys.every(k=>obj[k]===undefined&&(!complete||k==="bb_from"||k==="bb_to"||k==="level") || typeof obj[k]==="string"&&obj[k].length<40))return false;
  const x=obj as Partial<Basic>;
  // Mirror the database monetary grammar losslessly: no float, exponent or zero.
  if(x.buyin&&(!/^[0-9]+(?:[.,][0-9]+)?$/.test(x.buyin)||!/[1-9]/.test(x.buyin)))return false;
  if(x.position&&!profilePositionOrder.includes(x.position))return false;
  if((x.date_from&&!fieldDate(x.date_from))||(x.date_to&&!fieldDate(x.date_to)))return false;
  if(x.date_from&&x.date_to&&x.date_from>=x.date_to)return false;
  for(const key of ["min_bb","max_bb"] as const)if(x[key]&&(!fieldNumber(x[key])||Number(x[key])<0))return false;
  if(x.level&&!/^\d+$/.test(x.level))return false;
  return validPostedBlindRange(x)&&!(x.min_bb&&x.max_bb&&Number(x.min_bb)>=Number(x.max_bb));
}


function clean(obj:unknown):Research {
  if(typeof obj!=="object"||!obj||Array.isArray(obj))return {};
  const next=Object.fromEntries(Object.entries(obj).filter(([k,v])=>typeof v==="string"&&v!==""&&
    ((Object.prototype.hasOwnProperty.call(allowed,k)&&allowed[k].some(([value])=>v===value))||numeric.some(([key])=>k===key)&&Number.isFinite(Number(v))))) as Research;
  const tree=(obj as Research).tree;
  if(tree&&validTree(tree))next.tree=tree;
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
    const s:unknown=JSON.parse(localStorage.getItem(PRESETS)??localStorage.getItem(LEGACY_PRESETS)??"null");
    if(!isRecord(s))return {};
    return Object.fromEntries(Object.entries(s).map(([k,v])=>{
      const raw=v;
      if(!isRecord(v))return [k,{invalid:true,raw,basic:{},research:{}}];
      const modern="research" in v;
      const research=modern?v.research:v;
      const basic=modern?(v.basic??{}):{};
      const valid=validResearch(research)&&validBasics(basic)&&
        (!modern||v.version===undefined||v.version===1)&&
        (!modern||v.stage===undefined||v.stage==="rush"||v.stage==="final");
      return [k,valid?{version:1,basic,stage:modern?v.stage:undefined,research:clean(research)}:
        {invalid:true,raw,basic:{},research:{}}];
    })) as Saved;
  } catch {return {};}
}
export function researchCount(r:Research){return Object.keys(clean(r)).length;}

export function ResearchFilters({stage,draft,basics,setDraft,applied,apply,loadPreset}:{
  stage:"rush"|"final";
  draft:Research;basics:Basic;setDraft:Dispatch<SetStateAction<Research>>;applied:Research;apply:(value:Research)=>void;
  loadPreset:(value:Partial<Basic>&{research:Research},stage?:"rush"|"final")=>void;
}) {
  const [presets,setPresets]=useState(getSaved),[name,setName]=useState(""),[saveError,setSaveError]=useState(false);
  const [transfer,text]=useState("");
  const panel=useRef<HTMLDetailsElement>(null);
  useEffect(()=>{
    const outside=(e:PointerEvent)=>{if(panel.current?.open&&e.target instanceof Node&&!panel.current.contains(e.target))panel.current.open=false;};
    const esc=(e:KeyboardEvent)=>{if(e.key==="Escape"&&panel.current?.open)panel.current.open=false;};
    document.addEventListener("pointerdown",outside,true);document.addEventListener("keydown",esc);
    return ()=>{document.removeEventListener("pointerdown",outside,true);document.removeEventListener("keydown",esc);};
  },[]);
  const [focusHand,setFocusHand]=useState(handClasses[0]);
  const selected=new Set(draft.holding??[]);
  const combos=Array.from(selected).reduce((sum,h)=>sum+(h.length===2?6:h.endsWith("s")?4:12),0);
  const update=(key:string,value:string|string[])=>setDraft(prev=>{
    const next={...prev,[key]:value};
    if(key==="post_street"&&!value)delete next.relative;
    return next;
  });
  const remove=(key:string)=>{
    const without=(r:Research)=>{const rest={...r} as Record<string,unknown>;delete rest[key];return clean(rest);};
    setDraft(prev=>{const rest={...prev};delete (rest as Record<string,unknown>)[key];if(key==="post_street")delete rest.relative;return rest;});
    apply(without(applied));
  };
  const ru=getLanguage()==="ru";
  function persist(next:Saved){
    try {
      const current=localStorage.getItem(PRESETS);
      // Preserve a malformed entire store locally rather than overwriting the only copy.
      if(current){try{if(!isRecord(JSON.parse(current)))throw Error()}catch{localStorage.setItem(PRESETS+"-corrupt-"+Date.now(),current)}}
      const saved=Object.fromEntries(Object.entries(next).map(([key,v])=>[key,v.invalid?v.raw:v]));
      localStorage.setItem(PRESETS,JSON.stringify(saved));setPresets(next);setSaveError(false);
    }
    catch {setSaveError(true);}
  }
  function save() {
    const title=name.trim().slice(0,40);
    if(!title)return;
    if(!validResearch(draft)||!validBasics(basics,true)){setSaveError(true);return;}
    persist({...presets,[title]:{version:1,stage,basic:basics,research:clean(draft)}});
  }
  function importDraft(){
    try {
      const item=JSON.parse(transfer);
      if(item?.version!==1||!['rush','final'].includes(item.stage)||!validBasics(item.basic,true)||!validResearch(item.research))throw Error();
      const research=clean(item.research);
      loadPreset({...item.basic,research},item.stage);setSaveError(false);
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
            {handClasses.map((h,index)=><button type="button" key={h} className={h.length===2?"pair":h.endsWith("s")?"suited":"offsuit"}
              aria-pressed={selected.has(h)} tabIndex={focusHand===h?0:-1}
              onFocus={()=>setFocusHand(h)} onKeyDown={e=>{const target=matrixTarget(e.key,index,e.ctrlKey||e.metaKey);if(target===undefined)return;e.preventDefault();e.currentTarget.parentElement?.querySelectorAll<HTMLButtonElement>("button")[target]?.focus();}} onClick={()=>setDraft(prev=>{
                const set=new Set(prev.holding??[]);
                if(set.has(h))set.delete(h);else set.add(h);
                return {...prev,holding:handClasses.filter(x=>set.has(x))};
              })}>{h}</button>)}
          </div>
          <p aria-live="polite">{formatMessage("{combos} of 1,326 combinations",{combos})} · {t("Only dealt Hero cards match a matrix selection.")}</p>
        </fieldset>
        <div className="research-options">
          <button type="submit" className="btn primary" disabled={!validResearch(draft)} onClick={()=>{if(panel.current&&validResearch(draft))panel.current.open=false;}}>{t("Apply hand filters")}</button>
          {applied.tree&&<details className="lf-applied"><summary>{ru?"Применённые условия":"Applied conditions"}</summary><p>{describeRule(applied.tree,ru)}</p><button type="button" className="btn" onClick={()=>remove("tree")}>{ru?"Сбросить дерево условий":"Clear condition tree"}</button></details>}
          <LineBuilder ru={ru} tree={draft.tree} change={tree=>setDraft(prev=>({...prev,tree}))}/>
          {groups.map(([group,items])=><fieldset key={group}><legend>{t(group)}</legend><div className="research-fields">
            {items.map(([key,label,options])=><label key={key}>{t(label)}<select aria-label={t(label)} value={draftValues[key]??""}
              disabled={key==="relative"&&!draft.post_street} onChange={e=>update(key,e.target.value)}><option value="">{t("All")}</option>
              {options.map(([value,title])=><option key={value} value={value}>{t(title)}</option>)}</select></label>)}
            {group==="Results"&&numeric.map(([key,label])=><label key={key}>{t(label)}<input aria-label={t(label)} type="number" step="any"
              value={draftValues[key]??""} onChange={e=>update(key,e.target.value)}/></label>)}
          </div></fieldset>)}
          {reversedResearchBounds(draft)&&<span role="alert" className="negative">{ru?"Минимум результата или разницы net − EV не может быть больше максимума.":"Minimum net or net minus EV cannot exceed its maximum."}</span>}
          <small>{t("Result limits are in chips. Opponent and IP/OOP filters exclude ambiguous spots.")}</small>
          <div className="research-presets">
            <label>{t("Filter preset name")}<input aria-label={t("Filter preset name")} type="text" maxLength={40} value={name} onChange={e=>setName(e.target.value)}/></label>
            <button type="button" className="btn" disabled={!name.trim()||!validResearch(draft)} onClick={save}>{t("Save filter preset")}</button>
            {Object.keys(presets).length>0&&<label>{t("Load filter preset")}<select aria-label={t("Load filter preset")} value="" onChange={e=>{if(e.target.value){setName(e.target.value);const preset=presets[e.target.value];if(preset.invalid){setSaveError(true);return;}loadPreset({...preset.basic,research:preset.research},preset.stage);setSaveError(false);}}}>
              <option value="">{t("Presets…")}</option>{Object.keys(presets).sort().map(k=><option key={k} value={k}>{k}{presets[k].invalid?(ru?" (повреждён)":" (invalid)"):""}</option>)}</select></label>}
            {Object.prototype.hasOwnProperty.call(presets,name)&&<><button className="btn" type="button" disabled={presets[name].invalid} onClick={()=>{let i=2;let copy;do{copy=`${name.slice(0,32)} (${i++})`}while(Object.prototype.hasOwnProperty.call(presets,copy));persist({...presets,[copy]:presets[name]});setName(copy)}}>{ru?"Копия":"Duplicate"}</button>
            <button type="button" className="btn" onClick={()=>{const next={...presets};delete next[name];persist(next);setName("")}}>{ru?"Удалить":"Delete"}</button></>}
          </div>
          <details><summary>{ru?"Перенос пресета · JSON":"Transfer preset · JSON"}</summary>
            <textarea aria-label="JSON" rows={4} style={{width:"100%"}} maxLength={32000} value={transfer} onChange={e=>text(e.target.value)}/>
            <button type="button" className="btn" disabled={!validResearch(draft)} onClick={()=>text(JSON.stringify({version:1,stage,basic:basics,research:clean(draft)}))}>{ru?"Экспорт":"Export"}</button>
            <button type="button" className="btn" disabled={!transfer} onClick={importDraft}>{ru?"Импортировать и применить":"Import and apply"}</button>
          </details>
          {saveError&&<span role="alert">{ru?"Не удалось загрузить или сохранить пресет. Проверьте формат и условия.":"Could not load or save preset. Check the format and conditions."}</span>}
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
