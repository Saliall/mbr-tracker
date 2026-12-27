// Fractions always refer to the caller's full denominator. Never rescale a
// partially defined strategy, or redistribute blocked weight over legal suits.
type Segment = {fraction:number; color?:string; blocked?:boolean};
export function MatrixFill({parts}:{parts:Segment[]}) {
  return <span className="mx-fill" aria-hidden="true">
    {parts.map(({fraction,color,blocked},i)=>fraction>0 &&
      <span key={i} data-blocked={blocked} style={{width:Math.min(1,fraction)*100+"%",backgroundColor:color}}/>)}
  </span>;
}
