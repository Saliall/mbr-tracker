export function pollUpdateStatus(result:{channel:string;enabled:boolean;state:string}, busy:boolean):boolean {
  const running=["checking","downloading","installing"].includes(result.state);
  // Test channel stays synchronized with the authoritative local controller
  // whenever Settings is mounted. A status read begun before the user clicks
  // Download may return "available" after the action starts; stopping there
  // would hide a completed download. No extra network checks are triggered.
  if(result.enabled&&result.channel==="Test") return true;
  return busy&&running;
}
