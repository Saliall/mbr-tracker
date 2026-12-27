export function pollUpdateStatus(result:{channel:string;enabled:boolean;state:string}, busy:boolean):boolean {
  const running=["checking","downloading","installing"].includes(result.state);
  // A Test build has a scheduled automatic backend check. An initially
  // idle snapshot must not hide that transition while Settings remains open.
  if(result.enabled&&result.channel==="Test") return result.state==="idle"||running;
  return busy&&running;
}
