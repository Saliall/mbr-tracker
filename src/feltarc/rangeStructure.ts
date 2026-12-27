// The distribution service has already accounted for blockers and suit weights.
export function rangeStructure(cells: Record<string,{original:number;available:number}>, after:boolean) {
  const ranks="AKQJT98765432";
  const byRank=Array.from(ranks,rank=>({rank,n:0}));
  const families=[0,0,0];
  let source=0,available=0;
  for(const [key,cell] of Object.entries(cells)){
    const index=Math.min(ranks.indexOf(key[0]),ranks.indexOf(key[1]));
    if(index<0)continue;
    const n=after?cell.available:cell.original;
    families[key.length===2?0:key.endsWith("s")?1:2]+=n;
    byRank[index].n+=n;
    source+=cell.original;
    available+=cell.available;
  }
  return {byRank,families,source,available};
}
