import {useSyncExternalStore} from "react";
import catalogue from "./catalogue.json";

export type Language = "ru" | "en";
const KEY = "mbr-language";
const dictionaries: Record<string,string> = catalogue;
const listeners = new Set<()=>void>();
function persisted(): Language {
  try {return localStorage.getItem(KEY)==="en"?"en":"ru";}
  catch {return "ru";}
}
let language:Language = persisted();
function subscribe(fn:()=>void) {listeners.add(fn);return ()=>listeners.delete(fn);}
export const onLanguageChange = subscribe;
export const getLanguage = () => language;
export function setLanguage(next:Language) {
  if (next===language) return;
  language=next;
  try {localStorage.setItem(KEY,next);} catch { /* The preference still works in this session. */ }
  for(const emit of listeners) emit();
}
export const useLanguage = () => useSyncExternalStore(subscribe,getLanguage,getLanguage);
export const locale = () => language==="ru"?"ru-RU":"en-US";
// Source IDs and historical preset names remain stable; show the same precise
// analytical term wherever a raw ID or a legacy display label reaches the UI.
const statDisplayAliases:Readonly<Record<string,string>>={
  "Call vs open":"Call vs first raise","Call Open Raise":"Call vs first raise",
  "Fold vs open":"Fold vs first raise","Cold Call":"Non-closing cold call","Cold call":"Non-closing cold call",
};
export function t(english:string) {
  const name=Object.prototype.hasOwnProperty.call(statDisplayAliases,english)?statDisplayAliases[english]:english;
  return language==="ru"?(dictionaries[name]??name):name;
}
export function formatMessage(english:string, values:Record<string,unknown>) {
  return t(english).replace(/\{([a-z]+)\}/g,(tag,k)=>String(values[k]??tag));
}
export function localError(error:unknown) {
  const technical=String(error).replace(/^Error: /,"");
  const actionable = /UNIQUE constraint failed: files\.name/i.test(technical) ? "That database name is already in use. Choose another."
    : /unable to open database file|no such file or directory|winerror (2|3)\b/i.test(technical) ? "Database file unavailable. Check its location or reconnect the drive."
    : /database or disk is full/i.test(technical) ? "Not enough disk space. Free some space before retrying."
    : null;
  if (actionable) return t(actionable)+" ("+technical+")";
  if (getLanguage()==="en") return technical;
  if (dictionaries[technical]) return t(technical);
  if (/busy|locked|in use/i.test(technical)) return t("Database busy");
  if (/cancelled/i.test(technical)) return t("Operation cancelled");
  return t("Operation failed")+" "+technical;
}
