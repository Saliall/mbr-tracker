import {useEffect, useState} from "react";
import {Download, RefreshCw} from "lucide-react";
import {call, desktop, engine} from "./data";
import {useLanguage} from "./i18n";
import {pollUpdateStatus} from "./updateStatus";

type NetworkDiagnostic={kind:string;phase:string;http_status?:number;limit?:number;remaining?:number;reset_utc?:number;retry_after_seconds?:number;errno?:number;winerror?:number;verify_code?:number;manifest_failure?:NetworkDiagnostic};
type UpdateState={current:string;channel:string;enabled:boolean;available?:string;notes?:string;
  state:string;error?:string;diagnostic?:NetworkDiagnostic;received:number;total:number;rollback?:string;last?:string};

export default function UpdateSettings(){
  const ru=useLanguage()==="ru";
  const l=(en:string,rus:string)=>ru?rus:en;
  const [value,setValue]=useState<UpdateState>();
  const [fault,setFault]=useState("");
  const [statusFault,setStatusFault]=useState(false),[retry,setRetry]=useState(0);
  const state=value?.state??"idle";
  const busy=["checking","downloading","installing"].includes(state);
  // Test Settings observes the local controller continuously while mounted,
  // including when a late settled snapshot races an action. Alpha is unchanged.
  // Allow only one status read in flight.
  useEffect(()=>{
    if(!desktop)return;
    const abort=new AbortController();
    let timer:number|undefined;
    const refresh=async()=>{
      try{
        const result=await call<UpdateState>("ui_update",{action:"status"},abort.signal);
        if(abort.signal.aborted)return;
        if(!result.current)throw Error("status");
        setValue(result);setStatusFault(false);
        if(pollUpdateStatus(result,busy))
          timer=window.setTimeout(refresh,750);
      }catch{if(!abort.signal.aborted)setStatusFault(true);}
    };
    void refresh();
    return ()=>{window.clearTimeout(timer);abort.abort();};
  },[busy,retry]);
  const errors:Record<string,string>={
    manual_channel:l("This build is installed manually. Keep your previous EXE; the public Alpha feed is not used.","Эту сборку обновляют вручную. Сохраните предыдущий EXE. Канал Alpha не используется."),
    busy:l("Wait for the current database operation to finish.","Дождитесь завершения операции с базой."),
    network:l("The update server is unavailable. Try again later.","Сервер обновлений недоступен. Попробуйте позже."),
    download:l("Download interrupted. Try again.","Скачивание прервалось. Попробуйте ещё раз."),
    integrity:l("The file failed verification and was not installed.","Файл не прошёл проверку. Установка не началась."),
    space:l("Not enough disk space for the update and backup.","Недостаточно места для обновления и резервной копии."),
    permission:l("Cannot write beside the EXE. Move the app to a folder you can edit.","Нет доступа к папке EXE. Переместите приложение в папку, где можно записывать файлы."),
    metadata:l("No compatible, verifiable release.","Нет совместимого релиза с контрольной суммой."),
    not_ready:l("Download and verify the update first.","Сначала скачайте обновление и дождитесь проверки."),
    disabled:l("Updates require the packaged Windows EXE.","Обновления доступны в собранном Windows EXE."),
  };
  function diagnosis(d:NetworkDiagnostic):string {
    const kinds:Record<string,string>={rate_limit:l("GitHub API rate limit reached","Исчерпан лимит запросов GitHub API"),dns:l("DNS name resolution failed","Ошибка DNS"),tls_certificate:l("TLS certificate verification failed","Сертификат TLS не прошёл проверку"),tls:l("TLS connection failed","Ошибка TLS-соединения"),timeout:l("Connection or response timed out","Истекло время ожидания соединения или ответа"),connection:l("Connection refused or interrupted","Соединение прервано или отклонено"),http_transport:l("HTTP response interrupted","HTTP-ответ прерван"),invalid_manifest:l("Invalid or outdated update manifest","Некорректный или устаревший файл обновлений"),http:l("HTTP request refused","Сервер отклонил HTTP-запрос")};
    const phase=d.phase==="github_api"?"GitHub API":d.phase==="test_manifest"?"raw.githubusercontent.com":d.phase;
    const items=[phase+": "+(kinds[d.kind]??d.kind),d.http_status!=null?"HTTP "+d.http_status:"",d.remaining!=null?l("Remaining","Осталось запросов")+": "+d.remaining+(d.limit!=null?"/"+d.limit:""):"",d.reset_utc!=null?l("Limit resets","Лимит сбросится")+": "+new Date(d.reset_utc*1000).toLocaleString():"",d.retry_after_seconds!=null?"Retry-After: "+d.retry_after_seconds+" s":"",d.errno!=null?"errno "+d.errno:"",d.winerror!=null?"WinError "+d.winerror:"",d.verify_code!=null?"TLS "+d.verify_code:""].filter(Boolean);
    return items.join(" · ")+(d.manifest_failure?"\n"+diagnosis(d.manifest_failure):"");
  }
  async function act(action:string){
    setFault("");
    try{
      const data=await call<UpdateState>("ui_update",{action});
      if(!data.current)setFault(data.error??"unknown");else setValue(data);
    }catch{setFault("unknown");}
  }
  const status:Record<string,string>={
    checking:l("Checking for updates…","Проверяю обновления…"),
    current:l("No newer version on this channel.","Новой версии в этом канале нет."),
    downloading:l("Downloading and verifying…","Скачиваю и проверяю…"),
    ready:l("Verified. Ready to install.","Файл проверен. Можно установить."),
    installing:l("Preparing restart. Keep this window open.","Готовлю перезапуск. Не закрывайте окно."),
    error:errors[value?.error??""]??l("Update failed. The installed version was not changed.","Не удалось обновить приложение. Установленная версия не изменилась."),
  };
  return <div className="update-settings" data-update-state={state}>
    <Download />
    <div>
      <h2>{l("Application updates","Обновления приложения")}</h2>
      <p>{l("Current","Текущая")}: {value?.current??engine.ui} · {l("Channel","Канал")}: {value?.channel==="Manual"?l("Manual","Вручную"):(value?.channel==="Test"?l("Test","Тестовый"):(value?.channel??"…"))}
        {value?.available&&" · "+l("Available","Доступна")+": "+value.available}</p>
      {value?.enabled===false&&<p>{value.channel==="Manual"?errors.manual_channel:errors.disabled}</p>}
      {statusFault&&<div className="update-status-error" role="alert">
        {l("Could not read the update status.","Не удалось прочитать состояние обновления.")}{" "}
        <button type="button" className="btn" onClick={()=>setRetry(n=>n+1)}>{l("Retry","Повторить")}</button>
      </div>}
      <p role="status">{fault?(errors[fault]??l("Update command failed.","Команда обновления не выполнена.")):status[state]??(
        value?.last==="restored"?l("The previous version was restored.","Предыдущая версия восстановлена."):"")}</p>
      {value?.channel==="Test"&&state==="error"&&value.diagnostic&&<details open className="update-network-diagnostic"><summary>{l("Local failure details","Причина сетевого сбоя")}</summary><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere",userSelect:"text"}}>{diagnosis(value.diagnostic)}</pre><small>{l("Saved locally as update-network-diagnostic.json in your tracker profile. If necessary, download the verified EXE manually from GitHub Releases.","Сохранено локально в update-network-diagnostic.json в профиле трекера. При необходимости скачайте проверенный EXE вручную из GitHub Releases.")}</small></details>}
      {state==="downloading"&&!!value?.total&&<progress value={value.received} max={value.total} aria-label={l("Download progress","Прогресс скачивания")}/>}
      {value?.notes&&<details><summary>{l("What’s new","Что нового")}</summary><pre>{value.notes}</pre></details>}
      <div className="update-buttons">
        <button className="btn" disabled={!value?.enabled||busy||statusFault} onClick={()=>act("check")}><RefreshCw />{l("Check for updates","Проверить обновления")}</button>
        {value?.available&&state!=="ready"&&<button className="btn" disabled={busy} onClick={()=>act("download")}>{l("Download","Скачать")}</button>}
        {state==="ready"&&<button className="btn" onClick={()=>act("install")}>{l("Install and restart","Установить и перезапустить")}</button>}
        {value?.rollback&&<button className="btn" disabled={busy} onClick={()=>act("rollback")}>{l("Roll back to","Откатиться на")} {value.rollback}</button>}
      </div>
    </div>
  </div>;
}
