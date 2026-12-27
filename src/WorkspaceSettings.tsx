import { Database, Download, FileInput, Globe2, Info, Layers, RefreshCw } from "lucide-react";
import { type ReactNode } from "react";

import { desktop,engine,type DesktopWorkspace } from "./data";
import { t,setLanguage,useLanguage,type Language } from "./i18n";
import { fmt } from "./Analytics";

type Props={data:DesktopWorkspace;compact:boolean;setCompact:()=>void;refreshArchive:()=>void;
  importer:ReactNode;exportDiagnostics:()=>void;busy:boolean};

export function WorkspaceSettings({data,compact,setCompact,refreshArchive,importer,exportDiagnostics,busy}:Props){
  const lang=useLanguage(),ru=lang==="ru";
  return <section className="settings wb-settings">
    <section className="fa-about"><small>Design edition · Windows x64</small>
      <h2><i className="fa-signet"/>Feltarc</h2>
      <p>{ru?"Отдельный локальный профиль. Автообновления отключены.":"Independent local profile. Automatic updates are disabled."}</p>
    </section>
    <section className="wb-setting-section">
      <h2 className="wb-section-heading">{ru?"Интерфейс":"Interface"}</h2>
      <div className="wb-setting-row"><Globe2/><label htmlFor="wb-language">{t("Language")}</label>
        <select id="wb-language" className="btn wb-row-control" aria-label={t("Language")} value={lang}
          onChange={event=>setLanguage(event.currentTarget.value as Language)}>
          <option value="ru">Русский</option><option value="en">English</option>
        </select>
      </div>
      <div className="wb-setting-row"><Layers/><div><label htmlFor="wb-density">{t("Compact tables")}</label>
        <p>{t("Reduce the height of data rows.")}</p></div>
        <input id="wb-density" className="wb-switch wb-row-control" type="checkbox" aria-label={t("Compact tables")}
          checked={compact} onChange={setCompact}/>
      </div>
    </section>
    <section className="wb-setting-section">
      <h2 className="wb-section-heading">{ru?"Архив и импорт":"Archive and import"}</h2>
      <div className="wb-setting-row"><Database/><div className="wb-path">
        <h3>{t(desktop?"Local database":"Demo database")}{data.database?" · "+data.database:""}</h3>
        <p>{data.path}</p>
        <p>Rush {fmt(data.totals.rush||0)} · Final {fmt(data.totals.final||0)} {t("· Unknown")} {fmt(data.totals.unknown||0)}</p>
      </div><button className="btn wb-row-control" onClick={refreshArchive}><RefreshCw/>{t("Refresh")}</button></div>
      <div className="wb-setting-row"><FileInput/><div><h3>{t("PokerCraft import")}</h3>
        <p>{t("Offline · TXT and ZIP · Desktop only")}</p></div><div className="wb-row-control">{importer}</div></div>
    </section>
    <section className="wb-setting-section">
      <h2 className="wb-section-heading">{ru?"Версия и обслуживание":"Version and maintenance"}</h2>
      
      {desktop&&<div className="wb-setting-row"><Info/><div><h3>{t("Local diagnostics")}</h3>
        <p>{t("Export bounded application timings and error categories. Nothing is sent online.")}</p></div>
        <button className="btn wb-row-control" disabled={busy} onClick={exportDiagnostics}>{t("Export diagnostics")}</button></div>}
      {!desktop&&<div className="wb-setting-row"><Download/><div><h3>{t("Desktop build")}</h3><p>npm ci · npm run build · python desktop.py</p></div></div>}
      <div className="wb-setting-row wb-build-info"><Info/><div>{t("Engine ·")} {data.engine||engine.core} {t("· Analysis schema v")} {data.analysis??3}<p>{t("UI")} {engine.ui}</p></div></div>
    </section>
  </section>;
}
