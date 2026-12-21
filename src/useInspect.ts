import {createContext,useContext} from "react";
export type Inspect=(stat:string,query:object,position?:string,caption?:string)=>void;
export const Study=createContext<Inspect|undefined>(undefined);
export const useInspect=()=>useContext(Study);

