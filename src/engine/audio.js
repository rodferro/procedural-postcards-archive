// ---------- engine: procedural nature audio (Web Audio, no samples) ----------
// All audio randomness goes through a rand(): Math.random live, a seeded PRNG for the offline export render. Streams
// are independent: this one is the engine's (noise buffers, wind, rain, reverb, thunder), and each biome keeps its
// own rand inside its closure (descriptor setRandom), so what one adds or changes never shifts the other's sounds.
let rand=Math.random;
// the seed of the named stream (engine or a biome id) for the world seed s
const streamSeed=(s,name)=>{let h=0x6A09E667^Math.imul(s,0x85EBCA6B);for(const ch of name)h=Math.imul(h^ch.charCodeAt(0),0x01000193);return h;};
let AC=null,soundOn=false,M={};
// Mixer buses: the engine's weather buses and the current biome's, merged in mixer order by the third field.
const ENGINE_BUSES=[['wind','Wind',0],['rain','Rain',20],['thunder','Thunder',30]];
const mixBuses=()=>[...ENGINE_BUSES,...B.buses].sort((a,b)=>a[2]-b[2]);
let mix={};try{mix=JSON.parse(localStorage.getItem('pp-mix')||'{}');}catch(e){}
if(!mix||typeof mix!=='object')mix={};
const mixV=k=>typeof mix[k]==='number'&&isFinite(mix[k])?Math.min(200,Math.max(0,mix[k])):100; // ignore bad saved values
// builds the Sound mixer sliders for the current biome's buses
function buildMixer(){
  // no Thunder slider in a biome whose seasons have no lightning
  const MIXK=mixBuses().filter(([k])=>k!=='thunder'||Object.values(B.seasons).some(s=>s.lightning));
  $('mixer').innerHTML=MIXK.map(([k,l])=>`<div class="row"><label for="mx-${k}">${l}</label><input id="mx-${k}" type="range" min="0" max="200" step="5" value="${mixV(k)}"><output id="mo-${k}">${mixV(k)}%</output></div>`).join('')+'<button id="mixReset" type="button">Reset mix</button>';
  for(const[k]of MIXK)$('mx-'+k).addEventListener('input',e=>setMix(k,+e.target.value));
  $('mixReset').addEventListener('click',()=>{for(const[k]of MIXK)setMix(k,100);});
}
const setMix=(k,v)=>{mix[k]=v;$('mx-'+k).value=v;$('mo-'+k).textContent=v+'%';if(M.bus)M.bus[k].gain.setTargetAtTime(v/100,AC.currentTime,.05);
  try{localStorage.setItem('pp-mix',JSON.stringify(mix));}catch(e){}};
const volIn=$('vol'),volOut=$('volOut'),sndBtn=$('sndBtn');
let OFF=false; // true while rendering offline for the video export
const filt=(type,f,Q)=>{const b=AC.createBiquadFilter();b.type=type;b.frequency.value=f;if(Q)b.Q.value=Q;return b;};
const gain=v=>{const g=AC.createGain();g.gain.value=v;return g;};
// loop and burst draw from the engine's stream unless the caller passes its own (r)
const loop=(buf,pan,r=rand)=>{const s=AC.createBufferSource();s.buffer=buf;s.loop=true;s.start(0,r()*3.5);
  const p=AC.createStereoPanner();p.pan.value=pan;s.connect(p);return p;};
const chain=(...n)=>{for(let i=0;i<n.length-1;i++)n[i].connect(n[i+1]);return n[n.length-1];};
let sceneT=0; // the scene time audio sees: live seconds since load, or the export's time

// The audio graph is built, and each 0.1 s tick is run, as ordered steps: [order, fn] from the engine and from the
// biome, merged by order (which decides what can use what an earlier step built or computed).
const AUDIO_INIT=[
  [0,()=>{ // noise buffers, master, compressor, buses
    const sr=AC.sampleRate,len=sr*4;
    const mkBuf=fn=>{const b=AC.createBuffer(1,len,sr),d=b.getChannelData(0);fn(d);return b;};
    const white=mkBuf(d=>{for(let i=0;i<d.length;i++)d[i]=rand()*2-1;});
    const brown=mkBuf(d=>{let l=0;for(let i=0;i<d.length;i++){l=(l+.02*(rand()*2-1))/1.02;d[i]=l*3.5;}
      const drift=d[d.length-1]-d[0];for(let i=0;i<d.length;i++)d[i]-=drift*i/d.length;});
    M.white=white;M.brown=brown;
    const master=AC.createGain();master.gain.value=0;
    const comp=AC.createDynamicsCompressor();comp.threshold.value=-14;
    master.connect(comp).connect(AC.destination);M.master=master;
    M.bus={};for(const[k]of mixBuses()){const g=AC.createGain();g.gain.value=mixV(k)/100;g.connect(master);M.bus[k]=g;}
    const an=AC.createAnalyser();an.fftSize=1024;comp.connect(an);M.an=an;
  }],
  [10,()=>{
    // wind: two decorrelated brown-noise bands
    M.wind=[-.6,.6].map(pan=>{const bp=filt('bandpass',400,.6),g=gain(0);chain(loop(M.brown,pan),bp,g,M.bus.wind);return{bp,g};});
  }],
  [12,()=>{
    // winter blizzard gusts: a soft high band that only opens in a storm. Fixed loop offsets instead of rand(),
    // so adding it leaves the seeded random stream (and every calm section of an export) unchanged.
    M.gust=[[-.4,.7],[.4,2.1]].map(([pan,off])=>{const s=AC.createBufferSource();s.buffer=M.white;s.loop=true;s.start(0,off);
      const p=AC.createStereoPanner();p.pan.value=pan;const bp=filt('bandpass',1600,.7),g=gain(0);
      chain(s,p,bp,filt('lowpass',4000),g,M.bus.wind);return{bp,g};});
  }],
  [15,()=>{
    // rain: hiss in two channels
    M.rain=[-.7,.7].map(pan=>{const g=gain(0);chain(loop(M.white,pan),filt('highpass',900),filt('lowpass',6500),g,M.bus.rain);return g;});
  }],
  [30,()=>{
    // shared bus for birds / insects, slightly softened
    M.life=gain(1);chain(M.life,filt('lowpass',7000),M.master);
    for(const k of B.lifeBuses){M.bus[k].disconnect();M.bus[k].connect(M.life);}
    // night-air space for birds and insects
    const ir=AC.createBuffer(2,Math.floor(AC.sampleRate*1.2),AC.sampleRate);
    for(let ch=0;ch<2;ch++){const d=ir.getChannelData(ch);for(let i=0;i<d.length;i++)d[i]=(rand()*2-1)*Math.pow(1-i/d.length,3);}
    const conv=AC.createConvolver();conv.buffer=ir;M.life.connect(conv);chain(conv,gain(.22),M.master);
  }]];
function initAudio(ctx){
  // live: 'playback' trades latency (nothing here needs it low) for larger audio buffers, which ride out load spikes
  AC=ctx||new (window.AudioContext||window.webkitAudioContext)({latencyHint:'playback'});
  // the audio thread renders a whole device buffer at once, so the tick's lookahead must cover one (two, for margin)
  if(!ctx)LOOK=Math.max(.08,2*(AC.baseLatency||0));
  for(const[,f]of[...AUDIO_INIT,...B.audioInit].sort((a,b)=>a[0]-b[0]))f();
}
// Live, one-shot sounds come from pools of persistent voices retriggered by automation, not a new chain of nodes
// each: the garden in heavy rain created ~200 nodes a second, which loaded the audio thread enough to crackle on
// phones. The export (OFF) keeps creating nodes, so episode soundtracks stay identical. Pools live in M (rebuilt
// with the graph); a pool holds at most POOLN voices, and an event that finds them all busy is dropped.
const POOLN=12;
let poolId=0;
// a free voice for key at t0 (one with nothing scheduled after t0), made by mk if the pool isn't full; or null
function poolVoice(key,t0,mk){
  const P=(M.pools||(M.pools={}))[key]||(M.pools[key]=[]);
  let v=P.find(v=>v.until<=t0);
  if(!v&&P.length<POOLN){v=mk();v.until=0;P.push(v);}
  return v||null;
}
// one looping noise source per buffer, shared by the burst voices
const poolSrc=buf=>{const k=buf===M.white?'white':'brown';
  return (M.poolSrc||(M.poolSrc={}))[k]||(M.poolSrc[k]=(()=>{const s=AC.createBufferSource();s.buffer=buf;s.loop=true;s.start();return s;})());};
function poolBurst(t0,buf,type,f,Q,amp,dur,pan,dest){
  dest.__pid=dest.__pid||++poolId;
  const v=poolVoice((buf===M.white?'w':'b')+type+dest.__pid,t0,()=>{
    const b=filt(type,f,Q),g=gain(0),p=AC.createStereoPanner();
    chain(poolSrc(buf),b,g,p,dest);return{b,g,p};});
  if(!v)return;
  const ts=Math.max(v.until,t0-.01); // retune while the voice is silent
  v.b.frequency.setValueAtTime(f,ts);v.b.Q.setValueAtTime(Q||1,ts);v.p.pan.setValueAtTime(pan,ts);
  v.g.gain.setValueAtTime(amp,t0);v.g.gain.exponentialRampToValueAtTime(.0001,t0+dur);v.g.gain.setValueAtTime(0,t0+dur+.005);
  v.until=t0+dur+.01;
}
function burst(t0,buf,type,f,Q,amp,dur,pan,dest,r=rand){if(!OFF)return poolBurst(t0,buf,type,f,Q,amp,dur,pan,dest);
  const s=AC.createBufferSource();s.buffer=buf;const b=filt(type,f,Q);
  const g=AC.createGain();g.gain.value=0;const p=AC.createStereoPanner();p.pan.value=pan;
  g.gain.setValueAtTime(amp,t0);g.gain.exponentialRampToValueAtTime(.0001,t0+dur);
  s.connect(b).connect(g).connect(p).connect(dest);s.start(t0,r()*3);s.stop(t0+dur+.02);}
function onBolt(delay=0){ // delay: seconds from now until the flash
  if(!AC||!soundOn)return;
  const near=rand()<.35,t0=AC.currentTime+delay+(near?.25+rand()*.7:1.5+rand()*3),dur=near?5+rand()*2:4+rand()*3;
  if(near)burst(t0,M.white,'highpass',1400,0,.35,.25,rand()*.8-.4,M.bus.thunder);
  const s=AC.createBufferSource();s.buffer=M.brown;s.loop=true;
  const lp=filt('lowpass',near?900:380);lp.frequency.setValueAtTime(near?900:380,t0);lp.frequency.exponentialRampToValueAtTime(80,t0+dur);
  const g=AC.createGain();g.gain.value=0;const N=96,c=new Float32Array(N);
  for(let i=0;i<N;i++){const x=i/(N-1);c[i]=(x<.03?x/.03:1)*Math.pow(1-x,1.5)*(.5+.5*rand())*(near?1.1:.6);}c[N-1]=0;
  g.gain.setValueCurveAtTime(c,t0,dur);s.connect(lp).connect(g).connect(M.bus.thunder);s.start(t0,rand()*2);s.stop(t0+dur+.1);
}
let aAcc=0;
let LOOK=.08; // live: ticks schedule from this far ahead of the audio clock, so events never land in its past
// x: the tick context shared by the steps (t, step, wind, w, and what step 0 adds)
const AUDIO_TICK=[
  [0,x=>{const t=x.t;
    M.master.gain.setTargetAtTime(soundOn?(volIn.value/100)*1.5:0,t,.4);
    x.w=Math.max(0,x.wind);
    x.wf=S.windBoost?1+cur.rain*S.windBoost:1;
    // storm: 0 up to steady snow, 1 in a full blizzard; gs: deterministic gusts every few seconds (no rand())
    x.storm=S.snow?sstep(.65,1,cur.rain):0;
    x.gs=x.storm?sstep(.4,.95,.5+.32*Math.sin(t*.83)+.18*Math.sin(t*2.17+1.3)):0;
    x.sw=1+x.storm*(.45+.55*x.gs);
    x.calm=(1-cur.rain)*(1-cur.dark*.8); // how much wildlife sings: less in rain and under dark skies
    x.day=sstep(.25,.3,tod)*(1-sstep(.74,.79,tod));}],
  [10,({t,w,wf,sw,storm,gs})=>{
    for(const v of M.wind){v.g.gain.setTargetAtTime((.04+.14*w*w)*wf*sw*(S.windLevel??1),t,.7);
      v.bp.frequency.setTargetAtTime((200+380*w+rand()*40)*S.windPitch*(1+storm*.25*gs),t,.9);}}],
  [12,({t,storm,gs})=>{for(const v of M.gust){v.g.gain.setTargetAtTime(storm*(.008+.024*gs),t,.3);v.bp.frequency.setTargetAtTime(1300+1200*gs,t,.5);}}],
  [15,({t})=>{for(const g of M.rain)g.gain.setTargetAtTime(S.snow?0:.3*Math.pow(cur.rain,1.3)*(S.rainLevel??1),t,.8);}],
  [50,({t,step})=>{ // rainLevel: a season's softer (or louder) rain
    let k=(S.snow?0:cur.rain)*14*step*(S.rainLevel??1);while(k>0){if(rand()<k)burst(t+rand()*step,M.white,'bandpass',2500+rand()*2500,2,.04+rand()*.05,.03,rand()*1.8-.9,M.bus.rain);k-=1;}}]];
function audioTick(dt,wind){
  if(!AC||!soundOn||(AC.state!=='running'&&!OFF))return;aAcc+=dt;if(aAcc<.1)return;const step=aAcc;aAcc=0;const t=AC.currentTime+(OFF?0:LOOK);
  const x={t,step,wind};
  for(const[,f]of[...AUDIO_TICK,...B.audioTick].sort((a,b)=>a[0]-b[0]))f(x);
}
// a new biome needs its own graph: close the old context and, if Sound is on, start a new one
function restartAudio(){
  if(!AC||OFF)return;
  const old=AC;AC=null;M={};aAcc=0;old.close();
  if(soundOn){initAudio();AC.resume();}
}
let offT;
function setSound(v){
  soundOn=v;sndBtn.setAttribute('aria-pressed',v);sndBtn.textContent=v?'Sound on':'Sound';
  clearTimeout(offT);
  if(v){if(!AC)initAudio();AC.resume();}
  if(!AC)return;
  M.master.gain.setTargetAtTime(v?(volIn.value/100)*1.5:0,AC.currentTime,.3);
  // once the fade is done, stop the whole graph (looping noise, oscillators) instead of running it silently
  if(!v)offT=setTimeout(()=>{if(!soundOn&&!OFF)AC.suspend();},1800);
}
sndBtn.addEventListener('click',()=>setSound(!soundOn));
volIn.addEventListener('input',()=>{volOut.textContent=volIn.value+'%';});
document.addEventListener('visibilitychange',()=>{if(!AC)return;if(document.hidden)AC.suspend();else if(soundOn)AC.resume();});
window.__rms=()=>{if(!M.an)return -1;const a=new Float32Array(M.an.fftSize);M.an.getFloatTimeDomainData(a);let s=0;for(const x of a)s+=x*x;return Math.sqrt(s/a.length);};
window.__bolt=()=>onBolt();
window.__audioState=()=>AC?AC.state:'none';
