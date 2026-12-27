import {useState,type KeyboardEvent} from "react";
import {matrixTarget} from "../profileNavigation";

// Enter/Space stay native. Arrows move the cursor without painting the range.
export function useHandGrid(){
  const [cursor,setCursor]=useState(0);
  return (index:number)=>({
    tabIndex:index===cursor?0:-1,
    onFocus:()=>setCursor(index),
    onKeyDown:(event:KeyboardEvent<HTMLButtonElement>)=>{
      const next=matrixTarget(event.key,index,event.ctrlKey||event.metaKey);
      if(next===undefined)return;
      event.preventDefault();
      event.stopPropagation();
      const cell=event.currentTarget.parentElement?.children[next] as HTMLButtonElement|undefined;
      cell?.focus();
    }
  });
}
