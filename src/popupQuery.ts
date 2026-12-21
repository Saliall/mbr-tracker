import {useEffect,useState} from "react";
import {call} from "./data";
import {localError} from "./i18n";
export function usePopupQuery<T>(command:string,request:object|null,cache:Map<string,unknown>,delay=85) {
  const key=request?command+JSON.stringify(request):"";
  const [response,set]=useState<{key:string;value?:T;error?:string}>();
  useEffect(()=>{
    if(!key)return;
    const cached=cache.get(key);
    if(cached!==undefined){set({key,value:cached as T});return;}
    let active=true;
    const stop=new AbortController();
    const timer=setTimeout(()=>call<T>(command,JSON.parse(key.slice(command.length)),stop.signal).then(value=>{
      if(!active)return;
      if(cache.size>=20){const first=cache.keys().next().value;if(first)cache.delete(first);}
      cache.set(key,value);set({key,value});
    },error=>{if(active)set({key,error:localError(error)});}),delay);
    return ()=>{active=false;clearTimeout(timer);stop.abort();};
  },[key,command,cache,delay]);
  return key&&key===response?.key?response:undefined;
}

