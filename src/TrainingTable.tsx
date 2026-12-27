import {useEffect,useState} from "react";
import {MatrixFill} from "./MatrixFill";
import {Cards} from "./HandReplayer";
import {useLanguage} from "./i18n";
import {matrixClasses} from "./rangeLabUI";
import {pct,UNIT} from "./strategyModel";
import {study} from "./StudyLayer";
import {rollText,grade,frequencies,intervals,misses,type Question,type Session,type Spot,type Answer} from "./trainerModel";

const cards=(q:Question)=>[q.combo.slice(2),q.combo.slice(0,2)];
const rate=(v:number,n:number)=>n?(100*v/n).toFixed(1)+"%":"—";
function Board({q,spot}:{q:Question;spot:Spot}){
 const ru=useLanguage()==="ru",c=spot.context;
 const table=!!(c.hero||c.stack||c.opponents||c.players||c.previous||c.sizes);
 const seats=(c.opponents??"").split(/[,;\n]+/).map(x=>x.trim()).filter(Boolean);
 const seatsOnTable=seats.slice(0,8);
 return <div className="ut-board">
  <div className="ut-situation">{[c.format,c.stage,c.players&&(c.players+(ru?" игр.":" players")),c.description].filter(Boolean).join(" · ")}</div>
  {table?<div className="ut-felt"><i aria-hidden="true" className="fa-table-mark"/>
    {seatsOnTable.map((seat,i)=>{
     const angle=seatsOnTable.length===1?0:(i/(seatsOnTable.length-1)-.5)*(seatsOnTable.length>5?4.5:3.2);
     return <span key={i} className="ut-seat" title={seat} style={{left:(50+48*Math.sin(angle))+"%",top:(50-48*Math.cos(angle))+"%"}}>{seat.split(/\s+/).length>1&&/^[A-Z][A-Z0-9+\/]*$/.test(seat.split(" ")[0])?<><b>{seat.split(" ")[0]}</b> {seat.slice(seat.indexOf(" ")+1)}</>:seat}</span>
    })}
    <div className="ut-prior">{[c.previous,c.sizes,seats.slice(8).join(", ")].filter(Boolean).join(" · ")}</div>
    <div className="ut-hole" key={q.combo}><Cards list={cards(q)}/></div>
    <span className="ut-seat ut-hero">{["Hero",c.hero,c.stack].filter(Boolean).join(" · ")}</span>
  </div>:<div className="ut-bare"><div className="ut-grid">{matrixClasses.map(h=><span key={h} data-lit={h===q.hand}>{h}</span>)}</div>
   <div><h2>{q.hand}</h2><div className="ut-hole" key={q.combo}><Cards list={cards(q)}/></div></div></div>}
 </div>
}
function Reference({spot,a,compact=false}:{spot:Spot;a:Answer;compact?:boolean}){
 const ru=useLanguage()==="ru",g=grade(spot,a);
 return <div className="ut-reference" data-allowed={g.allowed} role="status">
   <h3 className={g.allowed?"ut-ok":"ut-bad"}>{g.allowed?(ru?"Действие допустимо":"Action allowed"):(ru?"Действия нет в миксе":"Outside the mix")}</h3>
   {g.matched!==null&&<p className={g.matched?"ut-ok":"ut-warn"}>{g.matched?(ru?"Попадание в RNG":"RNG hit"):(ru?"По RNG выбрано другое действие":"RNG points elsewhere")} · {g.expected?.name}</p>}
   <div className="ut-ruler"><MatrixFill parts={intervals(spot,a).map(x=>({fraction:(x.end-x.begin)/UNIT,color:x.color}))}/>
   {a.roll!==null&&<b style={{left:pct(a.roll)+"%"}}/>}</div>
   {!compact&&intervals(spot,a).map(x=><div key={x.id} className="ut-ref-row" data-picked={x.id===a.choice}>
     <span><i className="ut-dot" style={{background:x.color}}/>{x.name}{x.id===a.choice?(ru?" · ваш выбор":" · chosen"):""}</span><b>{pct(x.end-x.begin)}%</b>
     {a.roll!==null&&x.end>x.begin&&<small className="ut-interval">[{pct(x.begin)}, {pct(x.end)})</small>}
   </div>)}
 </div>
}
export function Table({session,questions,answer,finish}:{session:Session;questions:Question[];answer:(a:Answer)=>void;finish:()=>void}){
 const ru=useLanguage()==="ru",[at,setAt]=useState(0);
 const q=questions[at],spot=session.spots[q.id],a=session.answers[at],last=at+1===questions.length;
 const choose=(choice:string)=>{if(!a)answer({...q,choice})};
 const advance=()=>{if(!a)return;if(last)finish();else{setAt(at+1)}};
 useEffect(()=>{
   const key=(e:KeyboardEvent)=>{
     if(e.repeat||e.ctrlKey||e.altKey||e.metaKey||!document.querySelector(".ut-play"))return;
     if(a&&(e.code==="Space"||e.key==="Enter")){e.preventDefault();advance()}
     if(!a&&/^[1-9]$/.test(e.key)&&spot.actions[+e.key-1]){e.preventDefault();choose(spot.actions[+e.key-1].id)}
   };
   window.addEventListener("keydown",key,true);return ()=>window.removeEventListener("keydown",key,true);
 });
 const bands=a?intervals(spot,a):[];
 return <div className="ut-play">
   <section className="ut-center">
    <div className="ut-row ut-round">
     <h2>{spot.name}</h2>
     {!!session.answers.length&&<div className="fa-score">{ru?"По стратегии":"In mix"} <b>{session.answers.filter(r=>grade(session.spots[r.id],r).allowed).length} / {session.answers.length}</b></div>}
     <button className="btn" popoverTarget="ut-rounds" disabled={!session.answers.length}>
       {ru?"Раздача":"Hand"} {at+1} / {questions.length} {session.answers.length?"▾":""}
     </button>
     <div id="ut-rounds" popover="auto" className="ut-log">{session.answers.map((r,i)=>{
      const s=session.spots[r.id],g=grade(s,r);
      return <div key={i} title={s.name}><Cards list={cards(r)}/><span>{s.actions.find(x=>x.id===r.choice)?.name}</span><b className={!g.allowed?"ut-bad":g.miss?"ut-warn":"ut-ok"}>{!g.allowed?"×":g.miss?"RNG":"✓"}</b></div>
    }).reverse()}</div>
     {q.roll!==null&&<b className="ut-rng" title={pct(q.roll)}>RNG {rollText(spot,q)}</b>}
    </div>
    <progress max={questions.length} value={session.answers.length}/>
    <div className="fa-streak" aria-hidden="true">{questions.map((v,i)=>{
      const r=session.answers[i], g=r&&grade(session.spots[v.id],r);
      return <i key={i} data-grade={!g?i===at?"now":"later":!g.allowed?"outside":g.miss?"rng":"ok"}/>;
    })}</div>
    <Board q={q} spot={spot}/>
    <div className="ut-response">
     {a?<><Reference spot={spot} a={a} compact/>
       <button className="btn primary ut-next" onClick={advance}>{last?(ru?"Итоги":"Results"):(ru?"Дальше":"Next")} ↵</button></>:
       <div className="ut-prompt">{q.roll===null?(ru?"Выберите допустимое действие":"Choose an allowed action"):(ru?"Выберите действие по RNG · от 0 до 100 слева направо":"Match RNG · 0 to 100 from left to right")}</div>}
    </div>
    <div className="ut-choices">{spot.actions.map((x,i)=>{
      const band=bands[i];
      return <button key={x.id} data-answer={x.id} aria-pressed={a?.choice===x.id}
        disabled={!!a} style={{"--action":x.color} as React.CSSProperties} onClick={()=>choose(x.id)}>
        <span>{!a&&i<9&&<kbd>{i+1}</kbd>}{x.name}</span>
        {band&&<small>{pct(band.end-band.begin)}%
          {a.roll!==null&&band.end>band.begin&&" · ["+pct(band.begin)+", "+pct(band.end)+")"}
          {x.id===a.choice&&(ru?" · ваш выбор":" · chosen")}</small>}
      </button>
    })}</div>
   </section>
 </div>
}

export function Results({session,retry,reset}:{session:Session;retry:(q:Question[])=>void;reset:()=>void}){
 const ru=useLanguage()==="ru",{answers,spots}=session;
 const grades=answers.map(a=>grade(spots[a.id],a)),wrong=misses(session);
 const ok=grades.filter(g=>g.allowed).length,rng=grades.filter(g=>g.matched!==null),hit=rng.filter(g=>g.matched).length;
 const [i,setI]=useState(()=>Math.max(0,grades.findIndex(g=>g.miss)));
 const [subset,filter]=useState(0);
 const sections=[ru?"Все":"All",ru?"Вне микса":"Outside mix",ru?"Только RNG":"RNG only"];
 const accepts=(k:number,j:number)=>!k||(k===1?!grades[j].allowed:grades[j].allowed&&grades[j].miss);
 const a=answers[i],spot=spots[a.id];
 const [series,showSeries]=useState(false);
 const [history,load]=useState<{key:string;data:Answer[];error?:string}>();
 const key=JSON.stringify([a.id,a.roll!==null]);
 useEffect(()=>{
   if(!series)return;
   let live=true;
   study<Answer[]>("study_distance",{id:a.id,spot,rng:a.roll!==null}).then(data=>{
     if(live)load({key,data});
   }).catch(e=>{if(live)load({key,data:[],error:String(e)})});
   return ()=>{live=false};
 },[series,key]);
 const current=history?.key===key?history:undefined;
 const rows=frequencies(spot,series?current?.data??[]:answers.filter(r=>r.id===a.id));
 return <div className="ut-results">
  <section className="ut-side">
   <h3>{ru?"Решения":"Decisions"} · {answers.length}</h3>
   <div className="fa-review">{sections.map((name,k)=>{
      const first=grades.findIndex((_,j)=>accepts(k,j));
      if(k===2&&!rng.length)return null;
      return <button key={k} className="btn" aria-pressed={subset===k} disabled={first<0} onClick={()=>{filter(k);if(!accepts(k,i))setI(first)}}>{name}</button>
   })}</div>
   <div className="ut-scroll">{answers.map((r,j)=>accepts(subset,j)&&<button className="ut-result-choice" key={j} aria-pressed={i===j} onClick={()=>setI(j)}>
    <Cards list={cards(r)}/><span>{spots[r.id].name}<small>{spots[r.id].actions.find(x=>x.id===r.choice)?.name}</small></span>
    <b className={!grades[j].allowed?"ut-bad":grades[j].miss?"ut-warn":"ut-ok"}>{!grades[j].allowed?"×":grades[j].miss?"RNG":"✓"}</b>
   </button>)}</div>
  </section>
  <section className="ut-center ut-analysis">
   <h2>{ru?"Итоги тренировки":"Training results"}</h2>
   <div className="ut-summary"><span>{ru?"Допустимые действия":"Allowed actions"}<b>{ok} / {answers.length} · {rate(ok,answers.length)}</b></span>
    {!!rng.length&&<span>{ru?"Совпадение с RNG":"RNG hits"}<b>{hit} / {rng.length} · {rate(hit,rng.length)}</b></span>}</div>
   <h3>{spot.name} · {ru?"Смешанные решения":"Mixed hands"} ({rows[0].n})</h3>
   <div className="ut-series"><button className="btn" aria-pressed={!series} onClick={()=>showSeries(false)}>{ru?"Эта тренировка":"This session"}</button>
    <button className="btn ut-distance" aria-pressed={series} onClick={()=>showSeries(true)}>{ru?"Дистанция":"Across sessions"}</button>
    {series&&<small>{ru?"До 1 000 решений без повторов ошибок":"Up to 1,000 decisions excluding retries"} · {a.roll===null?(ru?"без RNG":"no RNG"):"RNG"}</small>}</div>
   {series&&!current?<p>…</p>:series&&current?.error?<p>{current.error}</p>:!rows[0].n?<p>{ru?"В этой ситуации выпали только чистые действия.":"Only pure decisions dealt here."}</p>:
    <div className="ut-scroll"><table><thead><tr><th>{ru?"Действие":"Action"}</th><th>{ru?"Выбор":"Actual"}</th><th>{ru?"Эталон":"Target"}</th><th>{ru?"Разница, п. п.":"Gap, pp"}</th></tr></thead>
    <tbody>{rows.map(x=><tr key={x.action.id}><td><i className="ut-dot" style={{background:x.action.color}}/>{x.action.name}</td><td><MatrixFill parts={[{fraction:x.count/x.n}]}/>{rate(x.count,x.n)}</td>
    <td><MatrixFill parts={[{fraction:x.target/x.n,color:"#17786f"}]}/>{rate(x.target,x.n)}</td><td>{(100*(x.count-x.target)/x.n).toFixed(1)}</td></tr>)}</tbody></table>
    <p>{ru?"Эталон усреднён по выпавшим смешанным комбинациям. На короткой дистанции доли могут заметно отличаться.":"Target averaged over the mixed combos dealt. Small samples can vary widely."}</p></div>}
   <div className="ut-row"><button className="btn" onClick={reset}>{ru?"Новая тренировка":"New session"}</button>
    <button className="btn primary ut-retry" disabled={!wrong.length} onClick={()=>retry(wrong)}>{ru?"Повторить ошибки":"Retry misses"} · {wrong.length}</button></div>
  </section>
  <section className="ut-side"><h3>{a.hand}{a.roll!==null?" · RNG "+rollText(spot,a):""}</h3><div className="ut-hole"><Cards list={cards(a)}/></div><Reference spot={spot} a={a}/></section>
 </div>
}
