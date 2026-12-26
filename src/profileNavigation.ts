/** UI-only helpers: navigation/search never change an analytics query. */
const normalized = (s:string) => s.normalize('NFKC').toLowerCase().replace(/[-‐‑–—]/g,'').trim();
export function matchesStat(search:string,...labels:string[]) {
 const words=normalized(search).split(/\s+/).filter(Boolean), haystack=normalized(labels.join(' '));
 return words.every(w=>haystack.includes(w));
}
export function matrixTarget(key:string,at:number,whole=false):number|undefined {
 const row=Math.floor(at/13),col=at%13;
 switch(key){
  case 'ArrowLeft':return col>0?at-1:at;
  case 'ArrowRight':return col<12?at+1:at;
  case 'ArrowUp':return row>0?at-13:at;
  case 'ArrowDown':return row<12?at+13:at;
  case 'Home':return whole?0:row*13;
  case 'End':return whole?168:row*13+12;
 }
}
export function workspaceScope(page:string,filters:Record<string,string>,research:number) {
 const own=['Leak Tracker','Sessions','Settings','Decision Analysis','Range Lab'].includes(page);
 const tournament=page==='Tournaments'||page==='Rush → Final';
 const fields=Object.entries(filters).filter(([id,value])=>!own&&value!==''&&(!tournament||['date_from','date_to','buyin'].includes(id)));
 const handFilters=own||tournament?0:research;
 return {fields,handFilters,count:fields.length+handFilters};
}

/** Anchor the matrix next to its source. Reserving space for a hand list that
 * isn't open yet used to put the preview on top of the original click target. */
export function previewAnchor(r:{left:number;right:number;top:number;bottom:number},viewportWidth:number,viewportHeight:number,pinned?:{left:number;top:number}){
 // Transient drilldowns cannot intercept clicks inside the pinned study area.
 const width=pinned&&r.right<=pinned.left?Math.min(viewportWidth,pinned.left):viewportWidth;
 const height=pinned&&r.bottom<=pinned.top?Math.min(viewportHeight,pinned.top):viewportHeight;
 const edge=6,gap=5,panel=Math.min(335,Math.max(280,width*.34))+16,full=panel+346;
 const left=r.left-gap-edge,right=width-r.right-gap-edge;
 const side=right>=full?'right':left>=full?'left':right>=panel?'right':left>=panel?'left':'vertical';
 const maxWidth=side==='right'?right:side==='left'?left:Math.max(1,width-2*edge);
 const top=Math.max(edge,Math.min(height-435-edge,r.top-14));
 if(side==='vertical'){
  const below=height-r.bottom,above=r.top;
  return {side,stack:true,style:{left:edge,maxWidth,...(below>=above?{top:r.bottom+gap}:{bottom:viewportHeight-r.top+gap}),maxHeight:Math.max(1,Math.max(below,above)-gap-edge)}};
 }
 return {side,stack:maxWidth<full,style:{...(side==='left'?{right:viewportWidth-r.left+gap}:{left:r.right+gap}),top,maxWidth,maxHeight:Math.max(1,height-top-edge)}};
}

/** Neighbor cursors describe an exact list row, never an arbitrary hand
 * entered in the floating replayer's archive-ID field. */
export function replaySelectionAt<T>(source:{id:string;selection?:T},id:string):T|undefined{
 return source.id===id?source.selection:undefined;
}
