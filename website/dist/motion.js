'use strict';
// An analytic curve in camera space is shared between the dust field and the glints.
(()=>{
  const root=$('#space'),hero=$('#home'),solid=$('.sculpt');
  const sky=$('#sky').getContext('2d'),front=$('#front').getContext('2d');
  const {sin,cos,PI}=Math;
  let sx,sy,size,w,h,small,raf=0,on=false,last=0,px=0,py=0,mx=0,my=0,scroll=0;
  let dust=[];
  const point=(a,t)=>{
    let x=cos(a)*(.73+t*.04),y=sin(a)*(.217+t*.023),tilt=-.34+t*.024;
    return [sx+size*(x*cos(tilt)-y*sin(tilt)),sy+size*(x*sin(tilt)+y*cos(tilt)+.03+t*.038)]
  };
  function spark(c,x,y,k){
    const glow=c.createRadialGradient(x,y,0,x,y,k*11);
    glow.addColorStop(0,'#eafff8');glow.addColorStop(.09,'#adffea');glow.addColorStop(.16,'#55ffd580');glow.addColorStop(.38,'#4dffc527');glow.addColorStop(1,'#58ffe300');
    c.fillStyle=glow;c.fillRect(x-k*11,y-k*11,k*22,k*22);
  }
  function background(){
    const rng=randomSeed(397);
    sky.clearRect(0,0,w,h);dust=[];
    for(let i=0;i<1950;i++){
      const a=rng()*PI*2,r=(.36+rng()*.58);
      let x=sx+size*cos(a)*r,y=sy+size*sin(a)*r*.74;
      let fade=Math.max(0,Math.min(1,(r-.39)*7,3.8-r*4,(y/size)*8,(h-y)/size*8,small?(y-h+size*1.01)/size*6:(x-w*.31)/size*2.7));
      if(!fade)continue;
      let d=.4+rng()**4*1.15;
      sky.fillStyle='rgba(155,230,216,'+fade*(.04+rng()**2*.46)+')';
      sky.fillRect(x,y,d,d);
      if(rng()<.08)dust.push([x,y,fade,rng()*8])
    }
    // A fan of arcs with a few bright filaments and distant points.
    for(let j=-10;j<=14;j++){
      const t=j/6,major=j===0||j===-8||j===12;
      sky.beginPath();
      for(let i=0;i<=200;i++){
        const a=PI+i/200*PI, [x,y]=point(a,t);
        sky.lineTo(x,y)
      }
      sky.lineWidth=major?.8:.55;
      const grad=sky.createLinearGradient(sx-size*.75,0,sx+size*.75,0);
      [[0,.5],[.09,1],[.3,.04],[.7,0],[.9,.65],[1,1]].forEach(([p,f])=>grad.addColorStop(p,'rgba(127,225,199,'+(major?.3:.085)*f+')'));
      sky.strokeStyle=grad;sky.stroke()
    }
    for(let n=0;n<680;n++){
      const a=PI*rng()*2,[x,y]=point(a,(rng()-.5)**3*32);
      if(Math.abs(x-sx)<size*.42)continue;
      sky.fillStyle='rgba(133,237,210,'+(.08+rng()*.4)+')';sky.fillRect(x,y,1,1)
    }
  }
  function paint(time){
    front.clearRect(0,0,w,h);
    const dur=time*.001,dx=px*9,dy=py*7;
    solid.style.translate=dx+'px '+(dy+sin(dur*.82)*4+scroll*.079)+'px';
    front.save();front.translate(-dx*.52,-dy*.5+scroll*.034);
    for(let [x,y,v,phase] of dust){
      front.fillStyle='rgba(221,255,247,'+v*(.35+.3*sin(phase+dur))+')';
      front.fillRect(x+dx*.5,y+4*cos(phase+dur*.6),1.6,1.6)
    }
    for(let j of [-8,0,12]){
      let t=j/6;
      const grad=front.createLinearGradient(sx-size*.74,0,sx+size*.74,0);
      [[0,.35],[.12,.84],[.28,.03],[.65,.03],[.82,.33],[1,.55]].forEach(([p,f])=>grad.addColorStop(p,'rgba(170,252,226,'+f*(j===0?.85:.45)+')'));
      front.beginPath();front.strokeStyle=grad;front.lineWidth=.85;
      for(let i=0;i<=96;i++)front.lineTo(...point(PI*i/96,t));
      front.stroke();
      let a=(dur*.092+(.89+j*.058)*PI)%(2*PI);
      let [x,y]=point(a,t);
      if(a<PI||Math.abs(x-sx)>size*.43)spark(front,x,y,j===0?1.52:1);
    }
    front.restore();
  }
  function layout(){
    const r=root.getBoundingClientRect();small=innerWidth<=760;w=r.width;h=r.height;
    size=solid.offsetWidth;sx=solid.offsetLeft-(small?0:0);sy=small?solid.offsetTop+size/2:solid.offsetTop;
    for(let ctx of [sky,front]){
      let d=Math.min(devicePixelRatio||1,1.65);
      ctx.canvas.width=w*d;ctx.canvas.height=h*d;ctx.setTransform(d,0,0,d,0,0)
    }
    background();paint(reduced.matches?0:performance.now())
  }
  function tick(t){
    if(!on||document.hidden||reduced.matches){raf=0;return}
    if(t-last>32){last=t;px+=(mx-px)*.092;py+=(my-py)*.092;paint(t)}
    raf=requestAnimationFrame(tick)
  }
  function resume(){if(!raf&&on&&!document.hidden&&!reduced.matches)raf=requestAnimationFrame(tick)}
  hero.addEventListener('pointermove',e=>{if(!small){mx=e.clientX/w*2-1;my=(e.clientY-root.getBoundingClientRect().top)/h*2-1}},{passive:true});
  hero.addEventListener('pointerleave',()=>{mx=my=0});
  window.addEventListener('scroll',()=>{scroll=Math.min(scrollY,h)},{passive:true});
  document.addEventListener('visibilitychange',resume);
  new IntersectionObserver(([entry])=>{on=entry.isIntersecting;resume()}).observe(root);
  new ResizeObserver(layout).observe(root);new ResizeObserver(layout).observe(solid);
  reduced.addEventListener('change',()=>{px=py=mx=my=scroll=0;layout();resume()});
  layout()
})();
