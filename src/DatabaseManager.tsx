import {t,localError,locale,formatMessage,getLanguage} from "./i18n";
import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Database, X, Plus, FolderOpen, Check, HardDrive, ChevronDown } from 'lucide-react';
import { call } from './data';
import "./interactions-workspace.css";

type FileInfo = {
  id: number; name: string; path: string; active: number; owned: number;
  size: number; rush: number; final: number; tournaments: number;
  start?: string; end?: string; version: number; error?: string;
};
type Recovery = {token:string; name:string; catalogued:boolean};
type Hand = { id: string; played: string; stage: string; tournament: string };
const request = <T,>(action: string, options = {}) => call<T>('database', {action, ...options});

export function DatabaseManager({ disabled,activeName,onActiveChange }: { disabled:boolean; activeName?:string; onActiveChange:()=>void }) {
  const [open, show] = useState(false), [busy, wait] = useState(false);
  const [files, setFiles] = useState<FileInfo[]>([]), [key, select] = useState(0);
  const [name, edit] = useState(''), [message, notify] = useState('');
  const [form, setForm] = useState(''), [rows, page] = useState<Hand[]>([]);
  const [ids, pick] = useState<string[]>([]), [query, search] = useState('');
  const [recovery, setRecovery] = useState<Recovery[]>([]), [token, setToken] = useState('');
  const [withSummaries, setWithSummaries]=useState(false);
  const [history, move] = useState(['']);
  const [catalogueFailed, setCatalogueFailed]=useState(false);
  const trigger=useRef<HTMLButtonElement>(null), dialog=useRef<HTMLDivElement>(null);
  const local=(en:string,ru:string)=>getLanguage()==='ru'?ru:en;
  useEffect(()=>{
    if(!open)return;
    const element=dialog.current;
    element?.focus({preventScroll:true});
    const triggerElement=trigger.current;
    return ()=>{if(triggerElement?.isConnected && !triggerElement.disabled)triggerElement.focus({preventScroll:true});};
  },[open]);
  useEffect(()=>{
    if(open&&!busy&&dialog.current&&!dialog.current.contains(document.activeElement))dialog.current.focus({preventScroll:true});
  },[busy,open]);
  function close(){if(!busy)show(false);}
  const selected = files.find(f => f.id === key), active = files.find(f => f.active);
  function reset() { setForm(''); setWithSummaries(false); setToken(''); edit(''); notify(''); pick([]); search(''); page([]); }
  // If Escape removes the focused form field, keep focus inside the modal.
  function cancelForm() {
    reset();
    dialog.current?.focus({preventScroll:true});
  }
  async function run(task: () => Promise<void>) {
    if (busy || disabled) return;
    wait(true); notify('');
    try { await task(); } catch (e) { notify(localError(e)); } finally { wait(false); }
  }
  async function list(prefer = 0) {
    setCatalogueFailed(false);
    try {
      const data = await request<FileInfo[]>('list');
      setRecovery(await request<Recovery[]>('recovery_list'));
      setFiles(data); select(data.find(f => f.id === prefer)?.id ?? data.find(f=>f.active)?.id ?? data[0]?.id ?? 0);
    } catch (error) {
      // Do not call a busy/unreadable collection "empty", or leave stale
      // action targets selectable after a failed refresh.
      setFiles([]);setRecovery([]);select(0);setCatalogueFailed(true);
      throw error;
    }
  }
  function perform(action: string, whole = false) {
    run(async () => {
      const result = await request<number | 'cancelled' | {copied:number; duplicates:number} | {key:number;count:number} | null>(
        action, {key, name, ids, whole, token, confirm:action==='classify_copy', with_summaries:withSummaries});
      if (result === 'cancelled') return;
      if (action === 'switch' || (action === 'rename' && selected?.active)) {
        reset();
        show(false);
        onActiveChange();
        return;
      }
      reset();
      notify(action==='recover_copy' ? t("Copy verified and restored separately. Safety copy kept.") : result && typeof result === 'object' ? ('count' in result ? formatMessage("Separate copy created. Reclassified: {count}; original unchanged.",{count:result.count}) : formatMessage("Copied {count} · Duplicates {duplicates}",{count:result.copied,duplicates:result.duplicates})) : t("Done"));
      await list(typeof result === 'number' ? result : result && typeof result==='object' && 'key' in result ? result.key : key);
    });
  }
  function load(path: string[]) {
    run(async () => {
      page(await request<Hand[]>('page', {after: path[path.length-1], query: query.trim()}));
      move(path);
    });
  }
  return <>
    <button ref={trigger} className="nav db-launcher" disabled={disabled} title={t("Manage databases")} aria-label={t("Manage databases")} aria-haspopup="dialog" onClick={() => {
      reset(); show(true); run(() => list());
    }}><Database aria-hidden="true"/><span className="db-source-label">{activeName?local("Database","База"):t("Databases")}</span>{activeName&&<strong className="workspace-database" title={activeName}>{activeName}</strong>}<ChevronDown size={13} aria-hidden="true"/></button>
    {open && createPortal(<div className="overlay db-overlay">
      <div ref={dialog} tabIndex={-1} className="panel modal db-manager" role="dialog" aria-modal="true" aria-label={t("Databases")}
        onKeyDown={e=>{
          if(e.key==='Escape'){e.preventDefault();e.stopPropagation();if(!busy){if(form)cancelForm();else close();}return;}
          if(e.key!=='Tab')return;
          const nodes=[...e.currentTarget.querySelectorAll<HTMLElement>('button,input,select,textarea,summary,[tabindex="0"]')].filter(n=>!n.matches(':disabled')&&n.getClientRects().length);
          if(!nodes.length){e.preventDefault();return;}
          if((e.shiftKey&&document.activeElement===nodes[0])||(!e.shiftKey&&document.activeElement===nodes[nodes.length-1])||!nodes.includes(document.activeElement as HTMLElement)){e.preventDefault();nodes[e.shiftKey?nodes.length-1:0].focus();}
        }}>
        <div className="panelhead db-title"><div><span className="ix-kicker">{local("LOCAL WORKSPACE","ЛОКАЛЬНЫЙ АРХИВ")}</span><h2>{t("Databases")}</h2></div>
          <button type="button" className="icon ml-auto" aria-label={t("Close")} disabled={busy} onClick={close}><X size={16}/></button>
        </div>
        <fieldset className="modalbody db-content" disabled={busy}>
          <div className="db-commands"><span>{local("Library","Каталог")} <b>{files.length}</b></span>
            <div className="db-command-actions">
            {([['create',Plus],['open',FolderOpen]] as const).map(([a,Icon])=><button type="button" key={a} className="btn capitalize" aria-pressed={a===form} onClick={()=>{reset();setForm(a)}}><Icon size={14} aria-hidden="true"/>{a==="open"?local("Open a copy","Открыть копию"):t(a)}</button>)}
            </div></div>
          <p className="db-intro">{local("Open a database or backup as a verified copy, then switch to it. The original stays untouched.","Выберите базу или резервную копию. После проверки переключитесь на новую запись. Оригинал останется без изменений.")}</p>
          <div className="db-split">
            <div className="db-index" aria-label={t("Databases")}>
              {files.map(f=><button type="button" key={f.id} className="db-entry" aria-label={f.name} aria-pressed={key===f.id} onClick={()=>{reset(); select(f.id)}}>
                <Database size={16} aria-hidden="true"/><span className="db-entry-text"><b>{f.name}</b><small>{f.error?localError(f.error):[f.start?.slice(0,10),f.end?.slice(0,10)].filter(Boolean).join(" – ")||local("No history yet","Истории пока нет")}</small></span>
                {!!f.active&&<span className="db-active"><Check size={12}/>{t("Active")}</span>}
              </button>)}
              {!files.length&&!busy&&!catalogueFailed&&<p>{local("No databases in the catalogue.","В каталоге пока нет баз.")}</p>}
            </div>
            {selected&&<section className="db-inspector" aria-label={local("Selected database","Выбранная база")}>
              <div className="db-inspector-title"><HardDrive size={19}/><h3>{selected.name}</h3>
                <button type="button" className="btn primary ml-auto" disabled={!!selected.active||!!selected.error} onClick={()=>perform('switch')}>{t("Switch")}</button></div>
              {selected.error?<p role="alert">{localError(selected.error)}</p>:<dl className="db-facts">
                {[["Rush",selected.rush],["Final",selected.final],[t("Tournaments"),selected.tournaments]].map(([label,n])=><div key={label}><dt>{label}</dt><dd>{Number(n).toLocaleString(locale())}</dd></div>)}
              </dl>}
              <p className="db-location">{selected.path}</p>
              {!selected.error&&<p className="db-caption">{t("File size")}: {selected.size.toLocaleString(locale())} {t("B")} · {t("Schema")}: {selected.version}</p>}
              <div className="db-file-actions">
                <button type="button" className="btn" disabled={!!selected.error} onClick={()=>perform('backup')}>{t("Backup")}</button>
                <button type="button" className="btn capitalize" onClick={()=>{reset();setForm('rename')}}>{t("rename")}</button>
                <button type="button" className="btn" disabled={!!selected.error} onClick={()=>{reset();setForm('classify_copy')}}>{t("Check stages in a new copy")}</button>
                <button type="button" className="btn" disabled={!!selected.active || !!selected.error || !!active?.error} onClick={()=>{reset(); setForm('copy');load([''])}}>{t("Copy from active…")}</button>
                <button type="button" className="btn db-remove capitalize" disabled={key===1||!!selected.active} onClick={()=>{reset();setForm('remove')}}>{t("remove")}</button>
              </div></section>}
          </div>
          {!!recovery.length && <section className="db-recovery" aria-label={t("Archive recovery")}>
            <h3>{t("Archive recovery")}</h3>
            <p>{t("An interrupted operation or a missing catalogue can leave a disconnected database. Recovery verifies it and creates a separate entry without switching databases or overwriting its source.")}</p>
            {recovery.map(item=><button type="button" className="btn" key={item.token}
              onClick={()=>{reset();setToken(item.token);setForm('recover_copy')}}>{t("Recover")} {t(item.name)}…</button>)}
          </section>}
          {form && form!=='copy' && <form className={"db-operation"+(form==="remove"?" is-destructive":"")} onSubmit={e=>{e.preventDefault();perform(form)}}>
            <h3>{t(form==='recover_copy'?'Archive recovery':form==='classify_copy'?'Check stages in a new copy':form)}</h3>
            <p>{form==='open'?local("Name the copy, then select the original database or backup.","Задайте имя копии и выберите исходную базу или резервный файл."):form==='restore'?local("Choose a name for the separate restored copy. Your current database will not change.","Укажите имя для восстановленной копии. Текущая база не изменится."):form==='remove' ? formatMessage(selected?.owned?"Permanently delete this database file? Enter its exact name: {name}":"Remove this entry without deleting its file? Enter its exact name: {name}",{name:selected?.name}) : form==='classify_copy' ? t("A new verified copy will be created. Only proven stages will change. The original and active database will stay as they are.") : t("Enter a unique display name.")}</p>
            {form==='classify_copy' && <label style={{display:'block',marginBlock:'8px'}}><input type="checkbox" checked={withSummaries}
              onChange={event=>setWithSummaries(event.target.checked)} /> {t("Use original PokerCraft tournament summaries (optional)")}</label>}
            <input className="btn" key={form} autoFocus aria-label={t("Database name")} required maxLength={100} value={name} onChange={e=>edit(e.target.value)} placeholder={t("Database name")}/>{' '}
            <button className="btn" disabled={!name.trim() || (form==='remove' && name!==selected?.name)}>{t("Confirm")} {t(form==='recover_copy'?'recovery':form==='classify_copy'?'new copy':form)}</button>
            <button type="button" className="btn db-cancel" onClick={cancelForm}>{t("Cancel")}</button>
          </form>}
          {form==='copy' && <div className="db-operation">
            <h2>{active?.name} → {selected?.name} · {ids.length} {t("selected")}</h2>
            <input className="btn" aria-label={t("Hand or tournament ID")} placeholder={t("Hand or tournament ID")} value={query} onChange={e=>search(e.target.value)}/>{' '}
            <button className="btn" onClick={()=>load([''])}>{t("Search")}</button>{' '}
            <button className="btn" disabled={history.length<2} onClick={()=>load(history.slice(0,-1))}>{t("Previous")}</button>{' '}
            <button className="btn" disabled={rows.length<=100} onClick={()=>load([...history,rows[99].id])}>{t("Next")}</button>
            <div style={{maxHeight:'22vh',overflow:'auto',marginBlock:12}}>
              {!rows.length && !busy && t("No matching hands")}
              {rows.slice(0,100).map(r=><label key={r.id} style={{display:'block'}}>
                <input type="checkbox" checked={ids.includes(r.id)} onChange={e=>pick(e.target.checked?[...ids,r.id]:ids.filter(i=>i!==r.id))}/> {r.id} {t("· Tournament")} {r.tournament} · {r.stage} · {r.played}
              </label>)}
            </div>
            <button className="btn" disabled={!ids.length} onClick={()=>perform('copy')}>{t("Copy selected hands")}</button>{' '}
            <button className="btn" disabled={!ids.length} onClick={()=>perform('copy',true)}>{t("Copy their entire tournaments")}</button>
          </div>}
          {catalogueFailed&&!busy&&<button type="button" className="btn db-retry" onClick={()=>run(()=>list(key))}>{local("Reload database list","Повторить загрузку списка баз")}</button>}
          <div role="status" className="db-status">{busy?t("Working…"):message}</div>
        </fieldset>
      </div>
    </div>, document.body)}
  </>;
}
