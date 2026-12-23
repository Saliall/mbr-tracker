import {t,localError,locale,formatMessage} from "./i18n";
import { useState } from 'react';
import { createPortal } from 'react-dom';
import { Database, X } from 'lucide-react';
import { call } from './data';

type FileInfo = {
  id: number; name: string; path: string; active: number; owned: number;
  size: number; rush: number; final: number; tournaments: number;
  start?: string; end?: string; version: number; error?: string;
};
type Recovery = {token:string; name:string; catalogued:boolean};
type Hand = { id: string; played: string; stage: string; tournament: string };
const request = <T,>(action: string, options = {}) => call<T>('database', {action, ...options});

export function DatabaseManager({ disabled,onActiveChange }: { disabled:boolean; onActiveChange:()=>void }) {
  const [open, show] = useState(false), [busy, wait] = useState(false);
  const [files, setFiles] = useState<FileInfo[]>([]), [key, select] = useState(0);
  const [name, edit] = useState(''), [message, notify] = useState('');
  const [form, setForm] = useState(''), [rows, page] = useState<Hand[]>([]);
  const [ids, pick] = useState<string[]>([]), [query, search] = useState('');
  const [recovery, setRecovery] = useState<Recovery[]>([]), [token, setToken] = useState('');
  const [withSummaries, setWithSummaries]=useState(false);
  const [history, move] = useState(['']);
  const selected = files.find(f => f.id === key), active = files.find(f => f.active);
  function reset() { setForm(''); setWithSummaries(false); setToken(''); edit(''); notify(''); pick([]); search(''); page([]); }
  async function run(task: () => Promise<void>) {
    if (busy || disabled) return;
    wait(true); notify('');
    try { await task(); } catch (e) { notify(localError(e)); } finally { wait(false); }
  }
  async function list(prefer = 0) {
    const data = await request<FileInfo[]>('list');
    setRecovery(await request<Recovery[]>('recovery_list'));
    setFiles(data); select(data.find(f => f.id === prefer)?.id ?? data[0]?.id ?? 0);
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
    <button className="nav" disabled={disabled} title={t("Manage databases")} onClick={() => {
      reset(); show(true); run(() => list());
    }}><Database/><span>{t("Databases")}</span></button>
    {open && createPortal(<div className="overlay">
      <div className="panel modal" role="dialog" aria-label={t("Databases")} style={{width:'min(1040px,100%)'}}>
        <div className="panelhead"><h2>{t("Databases · Active:")} {active?.name}</h2>
          <button className="icon ml-auto" aria-label={t("Close")} disabled={busy} onClick={() => show(false)}><X/></button>
        </div>
        <fieldset className="modalbody" disabled={busy}>
          <p>{t("Switch to a database before importing PokerCraft. Opening or restoring adds a separate entry.")}</p>
          <div style={{overflow:'auto',maxHeight:'32vh'}}>
            <table><thead><tr>{['Database','File size','Rush','Final','Tournaments','History','Schema'].map(x=><th key={x}>{t(x)}</th>)}</tr></thead>
              <tbody>{files.map(f=><tr key={f.id}>
                <td><button className={'btn '+(key===f.id?'selected':'')} onClick={()=>{reset(); select(f.id)}}>{f.active?'✓ ':''}{f.name}</button></td>
                {f.error ? <td colSpan={6}>{localError(f.error)}</td> : <><td>{f.size.toLocaleString(locale())} {t("B")}</td><td>{f.rush}</td><td>{f.final}</td><td>{f.tournaments}</td>
                  <td>{f.start?.slice(0,10) ?? '—'} – {f.end?.slice(0,10) ?? '—'}</td><td>{f.version}</td></>}
              </tr>)}</tbody>
            </table>
          </div>
          {!!recovery.length && <section aria-label={t("Archive recovery")}>
            <h3>{t("Archive recovery")}</h3>
            <p>{t("An interrupted operation or a missing catalogue can leave a disconnected database. Recovery verifies it and creates a separate entry without switching databases or overwriting its source.")}</p>
            {recovery.map(item=><button type="button" className="btn" key={item.token}
              onClick={()=>{reset();setToken(item.token);setForm('recover_copy')}}>{t("Recover")} {t(item.name)}…</button>)}
          </section>}
          <p style={{overflowWrap:'anywhere',marginBlock:12}}>{selected?.path}</p>
          <div className="flex flex-wrap gap-2">
            <button className="btn primary" disabled={!selected || !!selected.active || !!selected.error} onClick={()=>perform('switch')}>{t("Switch")}</button>
            {['create','open','restore','rename','remove'].map(a=><button key={a} className="btn capitalize"
              disabled={a==='remove' && (key===1 || !!selected?.active)} onClick={()=>{reset();setForm(a)}}>{t(a)}</button>)}
            <button className="btn" disabled={!selected || !!selected.error} onClick={()=>{reset();setForm('classify_copy')}}>{t("Check stages in a new copy")}</button>
            <button className="btn" disabled={!selected || !!selected.error} onClick={()=>perform('backup')}>{t("Backup")}</button>
            <button className="btn" disabled={!selected || !!selected.active || !!selected.error || !!active?.error}
              onClick={()=>{reset(); setForm('copy');load([''])}}>{t("Copy from active…")}</button>
          </div>
          {form && form!=='copy' && <form className="mt-4" onSubmit={e=>{e.preventDefault();perform(form)}}>
            <p>{form==='remove' ? formatMessage(selected?.owned?"Permanently delete this database file? Enter its exact name: {name}":"Remove this entry without deleting its file? Enter its exact name: {name}",{name:selected?.name}) : form==='classify_copy' ? t("A new verified copy will be created. Only proven stages will change. The original and active database will stay as they are.") : t("Enter a unique display name.")}</p>
            {form==='classify_copy' && <label style={{display:'block',marginBlock:'8px'}}><input type="checkbox" checked={withSummaries}
              onChange={event=>setWithSummaries(event.target.checked)} /> {t("Use original PokerCraft tournament summaries (optional)")}</label>}
            <input className="btn" required maxLength={100} value={name} onChange={e=>edit(e.target.value)} placeholder={t("Database name")}/>{' '}
            <button className="btn" disabled={!name.trim() || (form==='remove' && name!==selected?.name)}>{t("Confirm")} {t(form==='recover_copy'?'recovery':form==='classify_copy'?'new copy':form)}</button>
          </form>}
          {form==='copy' && <div className="mt-4">
            <h2>{active?.name} → {selected?.name} · {ids.length} {t("selected")}</h2>
            <input className="btn" placeholder={t("Hand or tournament ID")} value={query} onChange={e=>search(e.target.value)}/>{' '}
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
          <div role="status" className="mt-3">{busy?t("Working…"):message}</div>
        </fieldset>
      </div>
    </div>, document.body)}
  </>;
}
