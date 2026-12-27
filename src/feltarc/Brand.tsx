import {ArrowUpRight, Database, Grid2X2, Layers3, Target, Upload} from "lucide-react";
import {useLanguage} from "../i18n";
import type {Page} from "../WorkspaceShell";

export function Identity(){
  return <><span className="wb-brand-mark" aria-hidden="true"/><span className="wb-wordmark">Feltarc</span></>;
}

export function FirstArchive({navigate,importFiles,busy}:{navigate:(p:Page)=>void; importFiles:()=>void;busy:boolean}){
  const ru=useLanguage()==="ru";
  return <section className="first-archive fa-first" data-first-archive="true">
    <div className="fa-entrance">
      <div className="fa-refraction" aria-hidden="true"><i/><i/><i/></div>
      <div className="fa-intro">
        <small>Feltarc &nbsp; / &nbsp; {ru?"Локальный архив":"Local archive"}</small>
        <h2>{ru?"Начните":"Start with"}<br/>{ru?"с раздачи":"a hand"}<em>.</em></h2>
        <p>{ru?"Добавьте раздачи PokerCraft в TXT или ZIP. Для расчёта прибыли и ROI выберите также файлы Tournament Summary.":"Add PokerCraft hands as TXT or ZIP. Include Tournament Summary files to track profit and ROI."}</p>
        <div>
          <button type="button" className="btn primary" disabled={busy} onClick={importFiles}><Upload size={15}/>{ru?"Выбрать файлы":"Choose files"}</button>
          <button type="button" className="btn" disabled={busy} onClick={()=>document.querySelector<HTMLButtonElement>(".workspace-database")?.click()}><Database size={15}/>{ru?"Открыть копию базы":"Open a database copy"}</button>
        </div>
      </div>
    </div>
    <div className="fa-start">
      {([[Grid2X2,"Range Lab",ru?"Разобрать диапазон":"Explore a range"],[Layers3,"Strategy Lab",ru?"Создать стратегию":"Build a strategy"],[Target,"Trainer",ru?"Настроить тренировку":"Set up a drill"]] as const).map(([Icon,page,hint])=>
        <button key={page} onClick={()=>navigate(page)}><Icon/><span>{page==="Trainer"&&ru?"Тренажёр":page}<small>{hint}</small></span><ArrowUpRight/></button>)}
    </div>
  </section>;
}
