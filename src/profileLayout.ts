/** Built-in editable-in-code profile template; IDs are existing ledger keys. */
export type ProfileGroup={title:string;stats:string[];positions?:boolean};
export const profilePositionOrder=["UTG","UTG+1","MP","MP+1","HJ","CO","BTN","BTN/SB","SB","BB"];
export const profileGroups:ProfileGroup[]=[
 {title:"General",stats:["VPIP","PFR","PFR legal"],positions:true},
 {title:"Preflop by position",stats:["RFI"],positions:true},
 {title:"Limp & isolation",stats:["Limp","Iso"],positions:true},
 {title:"Steal & Blind Defense",stats:["Steal","Fold vs Steal","Call vs Steal","3Bet vs Steal"],positions:true},
 {title:"Cold calls and responses",stats:["Cold call","Call vs open","Fold vs open"],positions:true},
 {title:"Responses and re-raises",stats:["3bet","4bet","Squeeze","Fold vs 3bet","Call vs 3bet","Fold vs 4bet","Call vs 4bet","Raise"],positions:true},
 {title:"Push / fold",stats:["Push","Open push","Rejam","Call push"],positions:true},
 {title:"Direct shove · two live players",stats:["Call direct push","Fold direct push","Call direct push · Cover","Call direct push · Covered","Call direct push · Equal"],positions:true},
 {title:"Flop",stats:["Flop cbet","Fold vs flop cbet","Flop donk","Flop bet","Flop raise","Flop fold facing wager","Flop check-raise"]},
 {title:"Turn",stats:["Turn cbet","Fold vs Turn cbet","Turn bet","Turn raise","Turn fold facing wager","Turn check-raise"]},
 {title:"River",stats:["River cbet","Fold vs River cbet","River bet","River raise","River fold facing wager","River check-raise","Check raise"]},
 {title:"Missed continuation bets",stats:["Missed Flop cbet","Delayed Turn cbet","Turn probe"]},
 {title:"Showdown",stats:["WTSD","WTSD postflop","W$SD","WWSF"]},
];

// final_facts.record is the only producer for these counters. Preserve any
// positive recorded denominator in older databases regardless of stage.
export const finalTableOnly = new Set(["PFR legal","Raise",
 ...["Flop","Turn","River"].flatMap(street=>["bet","raise","fold facing wager"].map(id=>street+" "+id)),
]);
