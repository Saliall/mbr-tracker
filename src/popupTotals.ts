export type Result={hands:number;net:number|null;bb100:number|null;evbb100:number|null;showdown:number|null;non_showdown:number|null;unknown:number|null;showdown_hands:number;non_showdown_hands:number;unknown_hands:number};

export function mergeResults(rows:Result[]):Result {
  const count=(key:"hands"|"showdown_hands"|"non_showdown_hands"|"unknown_hands")=>rows.reduce((n,r)=>n+r[key],0);
  const hands=count("hands");
  const sum=(key:"showdown"|"non_showdown"|"unknown")=>{
    const countKey=({showdown:"showdown_hands",non_showdown:"non_showdown_hands",unknown:"unknown_hands"} as const)[key];
    const available=rows.filter(r=>r[countKey]>0);
    if(available.some(r=>r[key]===null))return null;
    return available.length?available.reduce((total,row)=>total+row[key]!,0):null;
  };
  const full=(key:"net"|"bb100"|"evbb100",weighted=false)=>rows.every(r=>r[key]!==null)?
    rows.reduce((total,row)=>total+row[key]!*(weighted?row.hands/hands:1),0):null;
  return {hands,net:full("net"),bb100:full("bb100",true),evbb100:full("evbb100",true),
    showdown:sum("showdown"),non_showdown:sum("non_showdown"),unknown:sum("unknown"),
    showdown_hands:count("showdown_hands"),non_showdown_hands:count("non_showdown_hands"),unknown_hands:count("unknown_hands")};
}
