/** Only the visible frame and the *prior* timeline events enter Range Lab.
 * Do not pass full/raw/showdown data, opponent hole cards, result or EV. */
export function labSnapshot(data:{seats:{name:string;position:string|null}[];frames:{street:string;action_count:number;pot:number;board:string[];hero_cards:string[];players:Record<string,{stack:number;bet:number;folded:boolean;all_in:boolean}>;event:{kind:string;player:string|null;amount:number|null}}[]},index:number) {
 const f=data.frames[index];
 if(!f)throw Error("Invalid replay frame");
 return {street:f.street,action:f.action_count,pot:f.pot,board:[...f.board],hero:[...f.hero_cards],
 seats:data.seats.map(s=>({name:s.name,position:s.position,...f.players[s.name]})),
 actions:data.frames.slice(0,index+1).map(x=>({...x.event,street:x.street})).filter(x=>!["show","collect","rake"].includes(x.kind))};
}
export type LabSnapshot=ReturnType<typeof labSnapshot>;
