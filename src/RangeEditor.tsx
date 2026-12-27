import { MatrixFill } from "./MatrixFill";
import {t,formatMessage,locale,localError} from "./i18n";
import {useEffect,useRef,useState} from "react";
import {call} from "./data";

const ranks="AKQJT98765432";
export const handClasses=Array.from(ranks,(a,i)=>Array.from(ranks,(b,j)=>i===j?a+b:i<j?a+b+"s":b+a+"o")).flat();
type Cell={legal:number;blocked:number;selected:number;weighted:number};
type RangeStatus={classes:Record<string,Cell>;combinations:number;weighted:number;legal:number;fraction:number};

function rangesSaved():Record<string,string> {
  try {
    const d:unknown=JSON.parse(localStorage.getItem("mbr-offline-ranges-v1")??"{}");
    return d && typeof d==="object" && !Array.isArray(d)
      ? Object.fromEntries(Object.entries(d).filter(([,v])=>typeof v==="string")) : {};
  } catch {return {};}
}
const items=(text:string)=>text.split(/[,;\s]+/).filter(Boolean);
const field=(token:string)=>token.split(":")[0];

export function RangeEditor({value,onChange,hero,board}: {value:string;onChange:(text:string)=>void;hero:string[];board:string[]}) {
  const [weight,setWeight]=useState(100);
  const [name,setName]=useState("");
  const [saved,save]=useState(rangesSaved);
  const [result,setResult]=useState<{key:string;data?:RangeStatus;error?:string}>();
  const key=JSON.stringify({range:value,hero,board});
  useEffect(()=>{
    let active=true;
    const wake=setTimeout(()=>call<RangeStatus>("night_range",JSON.parse(key)).then(
      data=>{if(active)setResult({key,data});},error=>{if(active)setResult({key,error:String(error)});}),140);
    return()=>{active=false;clearTimeout(wake);};
  },[key]);
  const data=result?.key===key?result.data:undefined;
  const keys=new Set(items(value).map(field));
  const brush=useRef<{start:string;seen:Set<string>;clear:boolean;dragged:boolean}|null>(null);
  const buffer=useRef(value);
  buffer.current=value;
  function paint(list:string[],clear=false) {
    const replace=new Set(list);
    const rest=items(buffer.current).filter(t=>!replace.has(field(t)));
    if(!clear&&weight>0)rest.push(...list.map(s=>s+(weight===100?"":":"+weight)));
    buffer.current=rest.join(",");onChange(buffer.current);
  }
  function store() {
    if(name.trim()&&data) {
      const next={...saved,[name.trim().slice(0,80)]:value};
      localStorage.setItem("mbr-offline-ranges-v1",JSON.stringify(next));save(next);
    }
  }
  const rangeNumber = new Intl.NumberFormat(locale(),{maximumFractionDigits:2}).format;
  return <section className="night-range">
    <h3>{t("Opponent range editor")}</h3>
    <div className="night-row">
      <label>{t("Weight %")} <input type="number" aria-label={t("Range weight")} min={0} max={100} value={weight} onChange={e=>setWeight(Math.min(100,Math.max(0,+e.target.value)))}/></label>
      <button className="btn" onClick={()=>paint(handClasses.filter(s=>s.length===2))}>{t("Pairs")}</button>
      <button className="btn" onClick={()=>paint(handClasses.filter(s=>s.endsWith("s")))}>{t("Suited")}</button>
      <button className="btn" onClick={()=>paint(handClasses.filter(s=>s.endsWith("o")))}>{t("Offsuit")}</button>
      <button className="btn" onClick={()=>paint(handClasses)}>{t("All")}</button>
      <button className="btn" onClick={()=>onChange("")}>{t("Clear range")}</button>
    </div>
    <div className="night-matrix" aria-label={t("169 hand classes")}>
      {handClasses.map(s=>{
        const cell=data?.classes[s];
        return <button key={s} aria-label={s} type="button" aria-pressed={keys.has(s)||!!cell?.selected}
          data-blocked={cell?.legal===0?"full":cell?.blocked?"partial":"none"}
          style={{"--selection":cell?.legal?cell.weighted/cell.legal:0} as React.CSSProperties}
          title={cell?formatMessage("{hand} · {selected}/{legal} selected · {blocked} blocked · weighted {weight}",{hand:s,selected:cell.selected,legal:cell.legal,blocked:cell.blocked,weight:rangeNumber(cell.weighted)}):s}
          onPointerDown={e=>{if(e.pointerType==="mouse"&&e.button===0)
            brush.current={start:s,seen:new Set([s]),clear:keys.has(s)&&weight===100,dragged:false};}}
          onPointerEnter={e=>{const b=brush.current;if(!b||!(e.buttons&1)||b.seen.has(s))return;
            b.seen.add(s);const begin=!b.dragged;b.dragged=true;paint(begin?[b.start,s]:[s],b.clear);}}
          onClick={e=>{if(e.detail!==0&&brush.current?.dragged){brush.current=null;return;}
            brush.current=null;paint([s],keys.has(s)&&weight===100);}}>{!!cell?.legal&&cell.weighted>0&&<MatrixFill parts={[{fraction:cell.weighted/cell.legal}]}/>}{s}</button>;
      })}
    </div>
    <div className="night-row"><span role="status">{data?formatMessage("{count} combinations · weighted {weight} / {legal} legal · {share}%",{count:data.combinations,weight:rangeNumber(data.weighted),legal:data.legal,share:rangeNumber(100*data.fraction)}):t("Validating range…")}</span></div>
    {result?.key===key&&result.error&&<p role="alert">{localError(result.error)}</p>}
    <label className="night-field">{t("Range text (import / export: AA,AKs:50,AsKs:0)")}
      <textarea aria-label={t("Opponent range text")} value={value} onChange={e=>onChange(e.target.value)}/>
    </label>
    <div className="night-row">
      <label>{t("Range name")} <input value={name} onChange={e=>setName(e.target.value)} /></label>
      <button className="btn" disabled={!data||!name.trim()} onClick={store}>{t("Save range")}</button>
      <label>{t("Load range")} <select aria-label={t("Load range")} value="" onChange={e=>{onChange(saved[e.target.value]);setName(e.target.value)}}>
        <option value="" disabled>{t("Saved range…")}</option>{Object.keys(saved).sort().map(n=><option key={n}>{n}</option>)}
      </select></label>
    </div>
  </section>;
}
