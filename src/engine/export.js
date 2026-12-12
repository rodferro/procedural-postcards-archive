// ---------- deterministic video export: one scripted day ----------
// One-way: stops the live loop and, once audio() runs, replaces the live audio graph. Reload to get the page back.
window.__video=(DUR=600,opts={})=>{
  setBiome(opts.biome||DEFAULT_BIOME);
  setSeason(opts.season||(opts.winter?'winter':B.defaultSeason)); // opts.winter: the old call string for the lake
  VIDEO=true;
  const STEP=.1,N=Math.round(DUR/STEP)+2;
  // time of day: starts at todStart and covers todSpan of a day over the whole video (default: one day from .19)
  const T0=opts.todStart??.19,TS=opts.todSpan??1;
  const rnd=prng(0x2545F491^Math.imul(seed,0x9E3779B1)); // lightning schedule, different for every seed
  const plan=opts.plan||[[0,'clear'],[.18,'cloudy'],[.27,'rain'],[.33,'storm'],[.39,'rain'],[.45,'cloudy'],[.5,'clear']];
  const nameAt=f=>{let s='clear';for(const[a,n]of plan)if(f>=a)s=n;return s;};
  // planned gusts (opts.gusts, start times in seconds): the wind swells for ~2.5 s, holds ~7.5 s and dies down over ~8 s;
  // in the garden that is a hanafubuki. No gusts leaves the wind exactly as before.
  const GUSTS=opts.gusts||[];
  const smooth=(a,b,x)=>{x=Math.min(1,Math.max(0,(x-a)/(b-a)));return x*x*(3-2*x);};
  const gustAt=t=>{let g=0;for(const s of GUSTS){const d=t-s;if(d>0&&d<18)g=Math.max(g,smooth(0,2.5,d)*(1-smooth(10,18,d)));}return 1.1*g;};
  lightOn=opts.lighting===false?0:1; // the lighting pass, on unless lighting is false
  const extra=B.exportSetup?.(opts)||{}; // the biome's scripted events (lake: geese), merged into the result
  const A={tod:[],cov:[],rain:[],dark:[],wind:[],drift:[]},bolts=[],c={};
  for(const key of WK)c[key]=wxT(nameAt(0))[key]; // start settled in the plan's first state
  for(let i=0;i<N;i++){const t=i*STEP,f=t/DUR,nm=nameAt(f);
    if(i>0)easeTo(c,wxT(nm),STEP);
    A.tod.push(T0+f*TS);A.cov.push(c.cov);A.rain.push(c.rain);A.dark.push(c.dark);
    A.wind.push(windAt(t,c.dark)+gustAt(t));
    A.drift.push(i?A.drift[i-1]+A.wind[i-1]*STEP:0);
    if(S.lightning&&nm==='storm'&&c.rain>.8&&rnd()<STEP*.12)bolts.push(t);}
  const at=(a,t)=>{const x=t/STEP,i=Math.min(N-2,Math.floor(x)),u=x-i;return a[i]*(1-u)+a[i+1]*u;};
  B.exportReady?.(A,STEP); // the biome may read the scripted weather (lake spring: the rainbow after a shower)
  const flashAt=t=>{let f=0;for(const b of bolts){if(t>=b)f=Math.max(f,Math.exp(-(t-b)*9));if(t>=b+.15)f=Math.max(f,.8*Math.exp(-(t-b-.15)*9));}return Math.min(1,f);};
  const b64=u8=>{let s='';for(let i=0;i<u8.length;i+=32768)s+=String.fromCharCode.apply(null,u8.subarray(i,i+32768));return btoa(s);};
  let px=null;
  function render(t,w,h){
    if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h;}
    gl.viewport(0,0,w,h);
    gl.uniform2f(U.uRes,w,h);gl.uniform1f(U.uTime,t%TP);gl.uniform1f(U.uTod,at(A.tod,t)%1);
    gl.uniform1f(U.uSeed,seedU());gl.uniform1f(U.uWind,at(A.wind,t));gl.uniform1f(U.uMoon,.03);
    gl.uniform1f(U.uPan,opts.pan||0);gl.uniform1f(U.uSpan,opts.worldAspect||0);
    B.setUniforms(t);
    gl.uniform1f(U.uSeason,S.id);gl.uniform1f(U.uDrift,at(A.drift,t)%DP);gl.uniform1fv(U.uCO,cloudOff(at(A.drift,t)));
    gl.uniform1f(U.uCov,at(A.cov,t));gl.uniform1f(U.uRain,at(A.rain,t));gl.uniform1f(U.uDark,at(A.dark,t));gl.uniform1f(U.uFlash,flashAt(t));gl.uniform1f(U.uLight,lightOn);
    gl.drawArrays(gl.TRIANGLES,0,3);
  }
  return {
    bolts,A,...extra,
    still(t,w,h){render(t,w,h);},
    frames(a,b,fps,w,h){
      const n=w*h;if(!px||px.length!==n*4){px=new Uint8Array(n*4);}
      const out=new Uint8Array(n*3*(b-a));let o=0;
      for(let k=a;k<b;k++){render(k/fps,w,h);gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,px);
        for(let y=h-1;y>=0;y--){let q=y*w*4;for(let x=0;x<w;x++,q+=4){out[o++]=px[q];out[o++]=px[q+1];out[o++]=px[q+2];}}}
      return b64(out);
    },
    async audio(sr=44100){
      const oc=new OfflineAudioContext(2,Math.ceil(sr*DUR),sr);
      OFF=true;rand=prng(streamSeed(seed,'engine'));B.setRandom(prng(streamSeed(seed,B.id)));M={};initAudio(oc);soundOn=true;aAcc=0;
      let bi=0;
      const tick=t=>{
        tod=at(A.tod,t)%1;cur.cov=at(A.cov,t);cur.rain=at(A.rain,t);cur.dark=at(A.dark,t);sceneT=t;
        audioTick(STEP,at(A.wind,t));
        while(bi<bolts.length&&bolts[bi]<t+STEP){onBolt(Math.max(0,bolts[bi]-oc.currentTime));bi++;}
      };
      const sched=t=>{oc.suspend(t).then(()=>{tick(t);if(t+STEP<DUR-.2)sched(+(t+STEP).toFixed(3));oc.resume();});};
      sched(0);
      const buf=await oc.startRendering();
      const L=buf.getChannelData(0),R=buf.getChannelData(1);let peak=0;
      for(let i=0;i<L.length;i++)peak=Math.max(peak,Math.abs(L[i]),Math.abs(R[i]));
      const g=peak>.89?.89/peak:1;
      const pcm=new Int16Array(L.length*2);
      for(let i=0;i<L.length;i++){pcm[2*i]=Math.max(-1,Math.min(1,L[i]*g))*32767;pcm[2*i+1]=Math.max(-1,Math.min(1,R[i]*g))*32767;}
      window.__pcm=new Uint8Array(pcm.buffer);
      return {bytes:window.__pcm.length,peak,bolts:bolts.length};
    },
    pcmChunk(i,size){return b64(window.__pcm.subarray(i*size,(i+1)*size));}
  };
};
