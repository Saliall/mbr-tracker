import {rangePercent} from "./rangeLabUI.ts";

type Combo={combo:string;weight:number;available:boolean;made:string|null;structure:string|null;
 tags:string[];kicker_type:string|null;contribution:string|null};
export type Stage={board:string[];range:string;categories:string[];all:boolean;mass:number;base:number};
export type Line={player:number;context:string;enabled:boolean;steps:Stage[]};

export function matches(c:Combo,keys:string[],all:boolean){
 const test=(key:string)=>{
  const [kind,name]=key.split(":");
  switch(kind){
   case "draw":return c.tags.includes(name);
   case "structure":return c.structure===name;
   case "made":return c.made===name;
   case "kicker":return c.kicker_type===name;
   case "contribution":return c.contribution===name;
   default:return false;
  }
 };
 return keys.length>0&&(all?keys.every(test):keys.some(test));
}

// The distribution contains one record per physical combo, even for
// overlapping tags. Never add category totals or expand a class back to 100%.
export function passing<T extends Combo>(rows:T[],keys:string[],all:boolean){
 return rows.filter(c=>c.available&&c.weight>0&&matches(c,keys,all));
}
export function freeze(rows:Combo[],board:string[],categories:string[],all:boolean,base:number):Stage{
 if(board.length<3||board.length>5||!rows.length)throw Error("Empty continuation or invalid street");
 return {board:[...board],categories:[...categories],all,base,mass:rows.reduce((s,c)=>s+c.weight,0),
  range:rows.map(c=>c.combo+(c.weight===1?"":":"+rangePercent(c.weight))).join(",")};
}
export function compatible(line:Line,board:string[],context:string){
 return context===line.context&&line.steps.every(s=>s.board.every((c,i)=>board[i]===c));
}
export function filtered(ranges:string[],board:string[],context:string,line?:Line){
 if(!line?.enabled||!compatible(line,board,context))return ranges;
 const last=line.steps.at(-1);
 return ranges.map((r,i)=>i===line.player&&last?last.range:r);
}
