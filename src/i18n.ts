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
export const getLanguage = () => language;
export function setLanguage(next:Language) {
  if (next===language) return;
  language=next;
  try {localStorage.setItem(KEY,next);} catch { /* The preference still works in this session. */ }
  for(const emit of listeners) emit();
}
export const useLanguage = () => useSyncExternalStore(subscribe,getLanguage,getLanguage);
export const locale = () => language==="ru"?"ru-RU":"en-US";
export function t(english:string) {return language==="ru"?(dictionaries[english]??english):english;}
