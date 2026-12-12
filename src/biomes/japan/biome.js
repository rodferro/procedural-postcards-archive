// ---------- biome: Japanese garden (spring, summer, autumn, winter) ----------
// Everything Japan-specific lives inside this function; the engine only sees the descriptor it returns.
BIOMES.japan=(()=>{
// engine traits as in the lake (see src/biomes/lake/biome.js); wx: gentler showers, and heavy rain without lightning
// in place of a storm; rainLevel: the rain's hiss and patter at half the lake's level. The garden's own: frogs,
// warbler (the uguisu's spring song), autumnLife
// summer weather: clear mornings and evenings with a rare shower; in the late afternoon clouds build and break as a
// thunderstorm, which passes back through rain
const SUMMER_DAY={clear:[['clear',.6],['cloudy',.4]],cloudy:[['clear',.6],['cloudy',.3],['rain',.1]],rain:[['cloudy',.8],['rain',.2]],storm:[['rain',1]]};
const YUDACHI={clear:[['cloudy',1]],cloudy:[['cloudy',.2],['rain',.8]],rain:[['storm',.75],['rain',.25]],storm:[['storm',.3],['rain',.7]]};
const seasons={
  spring:{id:0,menu:'Spring',label:'Cherry blossom pond',names:{rain:'Showers',storm:'Heavy rain',flurries:'Drizzle'},
    snow:false,lightning:false,windPitch:1.05,windBoost:0,rainLevel:.5,
    wx:{rain:{cov:.9,rain:.42,dark:.26},storm:{cov:1,rain:.8,dark:.44},flurries:{cov:.7,rain:.18,dark:.1}},
    frogs:true,warbler:true},
  // summer: real thunderstorms (yūdachi) that build in the late afternoon (next: the weather odds by time of day), the
  // garden's only lightning; the garden's own: summerLife (cicadas by day, higurashi at dawn and dusk, the fūrin)
  summer:{id:2,menu:'Summer',label:'Summer pond',names:{rain:'Showers',storm:'Thunderstorm',flurries:'Drizzle'},
    snow:false,lightning:true,windPitch:1.05,windBoost:0,rainLevel:.7,
    wx:{rain:{cov:.9,rain:.5,dark:.3},storm:{cov:1,rain:.95,dark:.58},flurries:{cov:.7,rain:.18,dark:.1}},
    next:t=>t>.55&&t<.74?YUDACHI:SUMMER_DAY,
    frogs:true,warbler:false,summerLife:true},
  // autumn (momiji): the garden's own traits: no frogs and no warbler song; bell crickets at night, a distant deer at
  // dusk, dry leaves rustling in the gusts (autumnLife)
  autumn:{id:1,menu:'Autumn',label:'Maple pond',names:{rain:'Showers',storm:'Heavy rain',flurries:'Drizzle'},
    snow:false,lightning:false,windPitch:1.05,windBoost:0,rainLevel:.5,
    wx:{rain:{cov:.9,rain:.42,dark:.26},storm:{cov:1,rain:.8,dark:.44},flurries:{cov:.7,rain:.18,dark:.1}},
    frogs:false,warbler:false,autumnLife:true},
  // winter: snow instead of rain, and heavier snow (never a blizzard: rain stays under the engine's storm threshold)
  // in place of a storm; windLevel: a hushed wind. The garden's own: stream (a half-frozen stream's level), birds
  // (fewer), bellTail (the temple bell rings longer), winterLife (crows by day, the soft hiss of falling snow)
  winter:{id:3,menu:'Winter',label:'Snow garden',names:{rain:'Snow',storm:'Heavy snow',flurries:'Flurries'},
    snow:true,lightning:false,windPitch:1.1,windBoost:.2,windLevel:.6,
    wx:{rain:{cov:.85,rain:.45,dark:.22},storm:{cov:1,rain:.7,dark:.36},flurries:{cov:.7,rain:.2,dark:.1}},
    frogs:false,warbler:false,stream:.45,birds:.5,bellTail:1.6,winterLife:true}};

// ---- audio. rand is the garden's own random stream (it shadows the engine's): pass it to loop() and burst().
// Its nodes live in N (also M.japan), rebuilt with the rest of the graph.
let N={},rand=Math.random;
// a sine voice with a little second harmonic, panned, into dest
function tone(pan,dest,h2=.08){
  const o=AC.createOscillator(),o2=AC.createOscillator(),g=AC.createGain(),hg=gain(h2),p=AC.createStereoPanner();
  g.gain.value=0;p.pan.value=pan;o.connect(g);o2.connect(hg).connect(g);g.connect(p).connect(dest);
  return{o,o2,g,f(v,t,ramp){for(const[x,m]of[[o,1],[o2,2]]){if(ramp)x.frequency.linearRampToValueAtTime(v*m,t);else x.frequency.setValueAtTime(v*m,t);}},
    start(t0,t1){o.start(t0);o2.start(t0);o.stop(t1);o2.stop(t1);}};
}
// a note: frequency path fs (start, [middle], end) over d seconds from t, with a soft attack and release
function note(v,t,d,fs,amp,att=.012){
  v.f(fs[0],t);for(let i=1;i<fs.length;i++)v.f(fs[i],t+d*i/(fs.length-1),true);
  v.g.gain.setValueAtTime(0,t);v.g.gain.linearRampToValueAtTime(amp,t+Math.min(att,d*.3));
  v.g.gain.setValueAtTime(amp,t+d*.75);v.g.gain.linearRampToValueAtTime(0,t+d);
}
// uguisu (bush warbler): a long low whistle, then the quick ho-ke-kyo flourish; sometimes the "valley" trill
function uguisu(t0,pan,amp){
  const v=tone(pan,M.bus.birds),k=.92+rand()*.16;let t=t0;
  if(rand()<.8){
    const d=.7+rand()*.5;note(v,t,d,[1150*k,1220*k,1260*k],amp,.18);t+=d+.1+rand()*.06;
    note(v,t,.09,[2450*k,2250*k],amp*.9);t+=.11;
    note(v,t,.06,[3250*k,3800*k],amp*.8);t+=.08;
    note(v,t,.3,[2700*k,3350*k,3150*k,2650*k],amp,.02);t+=.32;
  }else{
    const n=6+Math.floor(rand()*7);
    for(let i=0;i<n;i++){note(v,t,.05,[3300*k,3600*k],amp*.7);t+=.06;note(v,t,.13,[2850*k,3250*k,2800*k],amp*.85);t+=.13+.07;}
  }
  v.start(t0,t+.05);
}
// mejiro (white-eye): a rapid high twittering warble
function mejiro(t0,pan,amp){
  const v=tone(pan,M.bus.birds,.03);let t=t0;const n=8+Math.floor(rand()*10);
  for(let i=0;i<n;i++){const f=3600+rand()*2400,d=.03+rand()*.035;note(v,t,d,[f,f*(.9+rand()*.25)],amp*(.6+.4*rand()),.005);t+=d+.008+rand()*.02;}
  v.start(t0,t+.05);
}
// hiyodori (bulbul): a loud, squeaky two-note "pii-yo"
function hiyodori(t0,pan,amp){
  const v=tone(pan,M.bus.birds,.25);let t=t0;
  note(v,t,.22,[2900,2950,2500],amp,.02);t+=.27;
  note(v,t,.28,[2400,2200,1850],amp*.85,.02);t+=.3;
  v.start(t0,t+.05);
}
// a bubble or drip from the stream: a short sine rising in pitch. Live it only plays where pre-rendered loops can't
// (no OfflineAudioContext, see preLoop)
function bubble(t0,pan,f,amp,dest){
  if(!OFF){ // live: a pooled sine voice (see poolVoice), so the stream and the rain on the pond create no nodes
    dest.__pid=dest.__pid||++poolId;
    const p=poolVoice('bubble'+dest.__pid,t0,()=>{const o=AC.createOscillator(),g=gain(0),pn=AC.createStereoPanner();
      chain(o,g,pn,dest);o.start();return{o,g,pn};});
    if(!p)return;
    const ts=Math.max(p.until,t0-.01);
    p.pn.pan.setValueAtTime(pan,ts);p.o.frequency.setValueAtTime(f,t0);p.o.frequency.linearRampToValueAtTime(f*(1.4+rand()*.5),t0+.03);
    p.g.gain.setValueAtTime(0,t0);p.g.gain.linearRampToValueAtTime(amp,t0+.004);p.g.gain.exponentialRampToValueAtTime(.0001,t0+.05);
    p.g.gain.setValueAtTime(0,t0+.055);p.until=t0+.06;
    return;
  }
  const v=tone(pan,dest,0);v.f(f,t0);v.f(f*(1.4+rand()*.5),t0+.03,true);
  v.g.gain.setValueAtTime(0,t0);v.g.gain.linearRampToValueAtTime(amp,t0+.004);v.g.gain.exponentialRampToValueAtTime(.0001,t0+.05);
  v.start(t0,t0+.06);
}
// the stream's two babbling noise bands: [center, Q, pan]
const STREAM=[[1700,.9,.35],[3600,1.3,.6]];
const mkStream=()=>STREAM.map(([f,Q,pan])=>{const g=gain(0),bp=filt('bandpass',f,Q);
  chain(loop(M.white,pan,rand),bp,g,M.bus.water);return{g,bp,f};});
// Live, the stream and the rain on the pond play pre-rendered loops: re-automating the stream's filters every tick
// and running the bubble voices cost a third of the garden's audio thread (and the stream glitched on an Android
// phone). Each loop is rendered once per page and sample rate with an OfflineAudioContext, from the same nodes and
// envelopes as the export (which keeps synthesizing live, so episode soundtracks are unchanged), and plays from one
// looping buffer source into a gain on the water bus, which follows the season (S.stream) and the rain.
const OAC=window.OfflineAudioContext||window.webkitOfflineAudioContext;
const LOOPS={}; // name+sample rate -> Promise of the loop's AudioBuffer, kept across graph rebuilds
// renders build(oc, T) and keeps len s of it, after 1 s of settling, as a buffer that loops seamlessly: the XF s
// after the loop are crossfaded into its start (equal power: the two ends are uncorrelated noise)
function preLoop(name,len,build){
  const sr=AC.sampleRate,key=name+sr,white=M.white;
  return LOOPS[key]||(LOOPS[key]=new Promise(res=>setTimeout(res,30)).then(()=>{ // off the Sound click's task
    const PRE=1,XF=2,n=Math.round(len*sr),f=Math.round(XF*sr),p=Math.round(PRE*sr);
    const oc=new OAC(2,p+n+f,sr);build(oc,PRE+len+XF,white);
    return new Promise((res,rej)=>{oc.oncomplete=e=>res(e.renderedBuffer);const r=oc.startRendering();if(r&&r.then)r.then(res,rej);})
      .then(b=>{const out=oc.createBuffer(2,n,sr);
        for(let ch=0;ch<2;ch++){const x=b.getChannelData(ch).subarray(p),y=new Float32Array(n);y.set(x.subarray(0,n));
          for(let i=0;i<f;i++){const a=Math.PI/2*i/f;y[i]=x[i]*Math.sin(a)+x[n+i]*Math.cos(a);}
          out.getChannelData(ch).set(y);}
        return out;});
  }));
}
// a loop on the water bus: its gain (o.g) stays 0 until the buffer is ready (o.ready), then the tick fades it in
function playLoop(name,len,build,fail){
  const ctx=AC,o={g:gain(0),v:0,ready:false};o.g.connect(M.bus.water);
  preLoop(name,len,build).then(buf=>{if(AC!==ctx)return; // the graph was rebuilt meanwhile
    const s=ctx.createBufferSource();s.buffer=buf;s.loop=true;s.connect(o.g);s.start(ctx.currentTime,Math.random()*len);o.ready=true;},
    e=>{delete LOOPS[name+ctx.sampleRate];if(AC===ctx)fail(e);});
  return o;
}
// the offline twins of the live sounds, into oc's destination: a bubble (as bubble() draws it in the export)
function oBubble(oc,t0,pan,f,amp){
  const o=oc.createOscillator(),g=oc.createGain(),pn=oc.createStereoPanner();
  g.gain.value=0;pn.pan.value=pan;o.connect(g).connect(pn).connect(oc.destination);
  o.frequency.setValueAtTime(f,t0);o.frequency.linearRampToValueAtTime(f*(1.4+Math.random()*.5),t0+.03);
  g.gain.setValueAtTime(0,t0);g.gain.linearRampToValueAtTime(amp,t0+.004);g.gain.exponentialRampToValueAtTime(.0001,t0+.05);
  o.start(t0);o.stop(t0+.06);
}
// the stream at level 1: the noise bands re-aimed every 0.1 s and 16 bubbles a second, as the tick does it
function streamBuild(oc,T,white){
  const r=Math.random;
  for(const[f,Q,pan]of STREAM){
    const s=oc.createBufferSource();s.buffer=white;s.loop=true;s.start(0,r()*3.5);
    const pn=oc.createStereoPanner(),bp=oc.createBiquadFilter(),g=oc.createGain();
    pn.pan.value=pan;bp.type='bandpass';bp.frequency.value=f;bp.Q.value=Q;g.gain.value=0;
    s.connect(pn).connect(bp).connect(g).connect(oc.destination);
    for(let i=0;i<T*10;i++){const t=i/10;g.gain.setTargetAtTime(.045*(.55+.9*r()),t,.04+.08*r());bp.frequency.setTargetAtTime(f*(.85+.3*r()),t,.1);}
  }
  for(let i=0;i<T*10;i++){let k=1.6;while(k>0){if(r()<k)oBubble(oc,i/10+r()*.1,.2+r()*.5,500+r()*1100,.004+r()*.012);k-=1;}}
}
// rain on the pond at full rain: 24 plinks a second
function plinkBuild(oc,T){
  const r=Math.random;
  for(let i=0;i<T*10;i++){let k=2.4;while(k>0){if(r()<k)oBubble(oc,i/10+r()*.1,r()*1.6-.8,1600+r()*1800,.003+r()*.006);k-=1;}}
}
const HANN8=Array.from({length:8},(_,i)=>Math.sin(Math.PI*i/7)**2);
// tree frog (amagaeru): a burst of rapid pulses on a nasal tone
const HANN=Array.from({length:12},(_,i)=>Math.sin(Math.PI*i/11)**2);
function frog(c,t0){
  const n=c.pulses+Math.floor(rand()*4),pd=1/c.rate,curve=new Float32Array(n*12);
  for(let i=0;i<n;i++)for(let j=0;j<12;j++)curve[i*12+j]=HANN[j]*c.amp*(i===0?.6:1);
  const o=AC.createOscillator(),g=AC.createGain(),bp=filt('bandpass',c.f*1.1,3),p=AC.createStereoPanner();
  o.type='sawtooth';o.frequency.setValueAtTime(c.f,t0);o.frequency.linearRampToValueAtTime(c.f*.96,t0+n*pd);
  g.gain.value=0;p.pan.value=c.pan;o.connect(bp).connect(g).connect(p).connect(M.bus.frogs);
  g.gain.setValueCurveAtTime(curve,t0,n*pd);o.start(t0);o.stop(t0+n*pd+.02);
  return n*pd;
}
// summer cicadas. Aburazemi: a sizzling high hiss (the bed, N.semi). Minminzemi: a buzzy "miiin-min-min-min" phrase, a
// pulse train (sawtooth) heard through a narrow band that glides up on each "min"
function minmin(t0,pan,amp){
  const o=AC.createOscillator(),bp=filt('bandpass',3600,6),g=AC.createGain(),p=AC.createStereoPanner();
  o.type='sawtooth';g.gain.value=0;p.pan.value=pan;o.connect(bp).connect(g).connect(p).connect(M.bus.insects);
  const k=.94+rand()*.12,n=5+Math.floor(rand()*6);let t=t0;
  o.frequency.setValueAtTime(260*k,t);bp.frequency.setValueAtTime(3300*k,t);
  g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(amp,t+1.1);bp.frequency.linearRampToValueAtTime(3900*k,t+1.2);t+=1.3; // "miiin"
  for(let i=0;i<n;i++){const d=.26+rand()*.06;
    bp.frequency.setValueAtTime(3300*k,t);bp.frequency.linearRampToValueAtTime(4000*k,t+d*.5);bp.frequency.linearRampToValueAtTime(3700*k,t+d);
    g.gain.setValueAtTime(amp*.25,t);g.gain.linearRampToValueAtTime(amp,t+d*.35);g.gain.linearRampToValueAtTime(amp*.3,t+d);t+=d+.05;}
  bp.frequency.linearRampToValueAtTime(3200*k,t+1.4);g.gain.linearRampToValueAtTime(0,t+1.5); // "miii..." dying away
  o.start(t0);o.stop(t+1.6);
}
// higurashi (evening cicada), at dawn and dusk: a clear, fast "kana-kana-kana", pulses near 4.5 kHz that sink a little
// and fade over a few seconds
function higurashi(c,t0){
  const d=3+rand()*2.5,n=Math.round(d*c.rate),curve=new Float32Array(n*8);
  for(let i=0;i<n;i++){const x=i/(n-1),env=Math.min(1,x/.06)*Math.pow(1-x,1.4);for(let j=0;j<8;j++)curve[i*8+j]=HANN8[j]*c.amp*env*(i%2?.75:1);}
  const o=AC.createOscillator(),o2=AC.createOscillator(),hg=gain(.1),g=AC.createGain(),p=AC.createStereoPanner();
  o.frequency.setValueAtTime(c.f,t0);o.frequency.linearRampToValueAtTime(c.f*.9,t0+d);
  o2.frequency.setValueAtTime(c.f*2,t0);o2.frequency.linearRampToValueAtTime(c.f*1.8,t0+d);
  g.gain.value=0;p.pan.value=c.pan;o.connect(g);o2.connect(hg).connect(g);g.connect(p).connect(M.bus.insects);
  g.gain.setValueCurveAtTime(curve,t0,d);o.start(t0);o2.start(t0);o.stop(t0+d+.02);o2.stop(t0+d+.02);
  return d;
}
// fūrin, a glass wind bell hung by the path: three ringing partials on permanent oscillators, struck by gain
// automation (no new nodes per strike), with a slight beat on the fundamental
const FURIN=[[1,1,1.6],[1.003,.5,1.6],[2.71,.35,.7],[5.12,.16,.35]];
function furin(t0,amp){
  for(const v of N.furin){const a=amp*v.a;
    v.g.gain.cancelScheduledValues(t0);v.g.gain.setTargetAtTime(a,t0,.0015);v.g.gain.setTargetAtTime(0,t0+.008,v.dec/4);}
}
// crow (hashibuto-garasu): a hoarse "kaa", two to four times, a sawtooth falling in pitch through nasal formants,
// roughened by a fast tremolo
function crow(t0,pan,amp){
  const p=AC.createStereoPanner();p.pan.value=pan;const out=gain(1);out.connect(p).connect(M.bus.birds);
  const f1=filt('bandpass',1100,3),f2=filt('bandpass',2300,4),lp=filt('lowpass',3800);f1.connect(lp);f2.connect(lp);lp.connect(out);
  const g=AC.createGain(),am=gain(1);g.gain.value=0;g.connect(am);am.connect(f1);am.connect(f2); // envelope, then tremolo
  const o=AC.createOscillator();o.type='sawtooth';o.connect(g);
  const rough=AC.createOscillator(),rg=gain(.35);rough.frequency.value=38+rand()*10;rough.connect(rg).connect(am.gain);
  const n=2+Math.floor(rand()*3),f=520+rand()*120;let t=t0;
  for(let i=0;i<n;i++){const d=.26+rand()*.1;
    o.frequency.setValueAtTime(f*1.08,t);o.frequency.linearRampToValueAtTime(f*.86,t+d);
    g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(amp,t+.03);g.gain.setValueAtTime(amp*.8,t+d*.6);g.gain.linearRampToValueAtTime(0,t+d);
    t+=d+.18+rand()*.15;}
  o.start(t0);rough.start(t0);o.stop(t+.05);rough.stop(t+.05);
}
// suzumushi (bell cricket), autumn nights: a clear "riiin" near 4.5 kHz, a fast train of pulses under a swell that
// fades, with a slight pitch drop; each singer repeats it in bouts
function suzu(c,t0){
  const d=c.len*(.85+.3*rand()),n=Math.max(4,Math.round(d*c.rate)),curve=new Float32Array(n*8);
  for(let i=0;i<n;i++){const x=i/(n-1),env=Math.min(1,x/.12)*(1-.55*x);for(let j=0;j<8;j++)curve[i*8+j]=HANN8[j]*c.amp*env;}
  const o=AC.createOscillator(),g=AC.createGain(),p=AC.createStereoPanner();
  o.frequency.setValueAtTime(c.f*1.01,t0);o.frequency.linearRampToValueAtTime(c.f*.985,t0+d);
  g.gain.value=0;p.pan.value=c.pan;o.connect(g).connect(p).connect(M.bus.insects);
  g.gain.setValueCurveAtTime(curve,t0,d);o.start(t0);o.stop(t0+d+.02);
  return d;
}
// a sika stag far across the valley at dusk: a long thin whistle that rises, holds and falls,
// two or three times, with a breath of noise at each start; into the distant chain (N.deerIn: darkened, mostly reverb)
function deer(t0,pan,amp){
  const v=tone(pan,N.deerIn,.18),k=.9+rand()*.2,n=2+Math.floor(rand()*2);let t=t0;
  for(let i=0;i<n;i++){
    const d=1.3+rand()*.6,a=amp*(1-i*.15);
    v.f(780*k,t);v.f(1650*k,t+.32,true);v.f(1560*k,t+d*.65,true);v.f(980*k,t+d,true);
    v.g.gain.setValueAtTime(0,t);v.g.gain.linearRampToValueAtTime(a,t+.18);v.g.gain.setValueAtTime(a*.9,t+d*.6);v.g.gain.linearRampToValueAtTime(0,t+d);
    burst(t,M.white,'bandpass',1600*k,2,a*.25,.5,pan,N.deerIn,rand);
    t+=d+1.4+rand()*1.2;
  }
  v.start(t0,t);
}
// temple bell (bonsho), far away: inharmonic partials, some in beating pairs, each with its own long decay, after the
// dull thud of the wooden striker
const BELL=[[.5,.45,16,0],[1,1,12,.55],[1.19,.4,8,.35],[1.51,.28,6,0],[2,.38,5,.8],[2.52,.22,4,0],[2.74,.18,3.5,.3],[3.33,.1,2.4,0],[4.17,.07,1.8,0]];
function bell(t0){
  const f0=124,bt=S.bellTail??1,end=t0+17*bt;
  for(const[r,a,dec,beat]of BELL){
    for(const db of beat?[-beat/2,beat/2]:[0]){
      const o=AC.createOscillator(),g=AC.createGain();o.frequency.value=f0*r+db;
      g.gain.setValueAtTime(0,t0);g.gain.linearRampToValueAtTime(.06*a/(beat?2:1),t0+.01);g.gain.setTargetAtTime(0,t0+.01,dec*bt/4);
      o.connect(g).connect(N.bellIn);o.start(t0);o.stop(end);
    }
  }
  burst(t0,M.brown,'lowpass',260,0,.25,.18,0,N.bellIn,rand);
}

return {
  id:'japan',name:'Japanese garden',
  seasons,defaultSeason:'spring',
  uniformNames:[],
  setUniforms(){},
  setRandom(r){rand=r;}, // export: the garden's seeded stream
  buses:[['water','Stream',10],['blossoms','Blossoms, leaves',35],['birds','Birds',40],['frogs','Frogs',50],['insects','Insects',52],
    ['deer','Deer',55],['chime','Wind chime',58],['bell','Temple bell',60]],
  lifeBuses:['birds','frogs','insects'], // through the engine's softened, reverberant life bus
  audioInit:[
    [20,()=>{N=M.japan={};
      // the stream: two bands of babbling noise to the right of the pond. Live, a pre-rendered loop (N.wl.stream; the
      // rain's plinks, N.wl.plink, start on the first rain), falling back to synthesis if the render fails
      if(OFF||!OAC)N.stream=mkStream();
      else N.wl={stream:playLoop('stream',30,streamBuild,()=>{N.wl=null;N.stream=mkStream();})};
    }],
    [40,()=>{
      N.frogs=Array.from({length:6},(_,i)=>{const dist=.3+rand()*.7;return{pan:rand()*1.6-.8,f:1500+rand()*800,rate:14+rand()*9,
        pulses:4+Math.floor(rand()*7),next:0,th:i/6,amp:.012+.05*dist*dist};});
    }],
    [50,()=>{
      // wind in the blossoms: a soft high rustle that follows the gusts
      N.blossom=[-.5,.5].map(pan=>{const g=gain(0);chain(loop(M.white,pan,rand),filt('highpass',2500),filt('bandpass',5000,.6),g,M.bus.blossoms);return g;});
    }],
    [60,()=>{
      // the bell is far away: darkened, and mostly heard through a long generated reverb
      N.bellIn=gain(1);const lp=filt('lowpass',1800);N.bellIn.connect(lp);lp.connect(gain(.35)).connect(M.bus.bell);
      const sr=AC.sampleRate,ir=AC.createBuffer(2,sr*5,sr);
      for(let ch=0;ch<2;ch++){const d=ir.getChannelData(ch);for(let i=0;i<d.length;i++)d[i]=(rand()*2-1)*Math.pow(1-i/d.length,2.5);}
      const cv=AC.createConvolver();cv.buffer=ir;lp.connect(cv);chain(cv,gain(.5),M.bus.bell);
      N.bellNext=0;N.bellCount=0;
    }]],
  audioTick:[
    [20,({t,step})=>{
      const sl=S.stream??1;
      if(N.wl){ // live loops: only their levels change, retargeted when they move
        const lv=(o,v)=>{if(o.ready&&v!==o.v&&(Math.abs(v-o.v)>.005||!v)){o.g.gain.setTargetAtTime(v,t,.6);o.v=v;}};
        lv(N.wl.stream,sl);
        // rain on the pond (snow falls silently): the plinks' level instead of their number follows the rain
        const pr=S.snow?0:cur.rain;
        if(pr>0&&!N.wl.plink)N.wl.plink=playLoop('plink',20,plinkBuild,()=>{N.wl.plink={g:gain(0),v:0,ready:false};});
        if(N.wl.plink)lv(N.wl.plink,Math.pow(pr,.75));
        return;
      }
      for(const v of N.stream){v.g.gain.setTargetAtTime(.045*(.55+.9*rand())*sl,t,.04+.08*rand());v.bp.frequency.setTargetAtTime(v.f*(.85+.3*rand()),t,.1);}
      let k=16*step;while(k>0){if(rand()<k)bubble(t+rand()*step,.2+rand()*.5,500+rand()*1100,(.004+rand()*.012)*sl,M.bus.water);k-=1;}
      // rain on the pond: soft plinks (snow falls silently)
      k=(S.snow?0:cur.rain)*24*step;while(k>0){if(rand()<k)bubble(t+rand()*step,rand()*1.6-.8,1600+rand()*1800,.003+rand()*.006,M.bus.water);k-=1;}
    }],
    [30,({t,step,calm,day})=>{
      const dawn=Math.exp(-(((tod-.28)/.05)**2));
      const r=(dawn*.75+day*.18)*calm*(S.birds??1);
      if(rand()<r*step){const s=rand(),pan=rand()*1.6-.8,a=.35+rand()*.65;
        if(s<.45&&S.warbler)uguisu(t+rand()*.1,pan,.05*a);else if(s<.75)mejiro(t+rand()*.1,pan,.025*a);else hiyodori(t+rand()*.1,pan,.03*a);}
    }],
    [40,({t})=>{
      // frogs from dusk to dawn, a chorus answering itself; heavy rain quiets them a little
      if(!S.frogs)return;
      const nightAmt=(1-sstep(.2,.26,tod)+sstep(.77,.83,tod))*(1-.4*cur.rain);
      for(const c of N.frogs){
        if(c.next<t)c.next=t+rand()*2;
        if(c.next<t+.25){if(c.th<nightAmt*.999)c.next+=frog(c,c.next)+.25+rand()*1.4;else c.next+=1+rand()*2;}
      }
    }],
    [50,({t,w})=>{
      const gst=sstep(.5,1.3,w);
      for(const g of N.blossom)g.gain.setTargetAtTime((.003+.03*gst*gst)*(1-cur.rain*.6)*(.7+.6*rand()),t,.15);
    }],
    // autumn (S.autumnLife). Everything here is built on first use, so it draws from the garden's random stream only
    // in autumn and spring's exports keep their sounds
    [45,({t})=>{
      // bell crickets from dusk to dawn, quieter in rain
      if(!S.autumnLife)return;
      if(!N.suzu)N.suzu=Array.from({length:7},(_,i)=>{const dist=.3+rand()*.7;return{pan:rand()*1.6-.8,f:4300+rand()*700,
        rate:40+rand()*20,len:.35+rand()*.25,gap:.45+rand()*.7,next:0,th:i/7,amp:.004+.022*dist*dist};});
      const nightAmt=(1-sstep(.21,.25,tod)+sstep(.74,.8,tod))*(1-.6*cur.rain);
      for(const c of N.suzu){
        if(c.next<t)c.next=t+rand()*2;
        if(c.next<t+.25){
          if(c.th<nightAmt*.999){const n=2+Math.floor(rand()*4);for(let i=0;i<n;i++)c.next+=suzu(c,c.next)+c.gap*(.8+.4*rand());c.next+=1+rand()*3;}
          else c.next+=1+rand()*2;
        }
      }
    }],
    [55,({t,step,w})=>{
      // dry leaves: a rustle bed (fixed loop offsets) and skitter grains, both following the gusts, quiet when wet
      if(!S.autumnLife){if(N.leafBed)for(const g of N.leafBed)g.gain.setTargetAtTime(0,t,.3);return;}
      if(!N.leafBed)N.leafBed=[[-.5,1.3],[.5,2.9]].map(([pan,off])=>{const s=AC.createBufferSource();s.buffer=M.white;s.loop=true;s.start(0,off);
        const p=AC.createStereoPanner();p.pan.value=pan;const g=gain(0);
        chain(s,p,filt('highpass',1600),filt('bandpass',3400,.8),g,M.bus.blossoms);return g;});
      const gst=sstep(.5,1.3,w),wet=1-cur.rain*.8;
      for(const g of N.leafBed)g.gain.setTargetAtTime((.002+.028*gst*gst)*wet*(.7+.6*rand()),t,.12);
      let k=(.6+24*gst*gst)*wet*step;
      while(k>0){if(rand()<k){const tt=t+rand()*step,a=(.01+.025*rand())*wet,n=1+Math.floor(rand()*4);
        for(let i=0;i<n;i++)burst(tt+i*(.012+rand()*.03),M.white,'bandpass',2200+rand()*4000,1.4,a*(1-i*.15),.008+rand()*.03,rand()*1.6-.8,M.bus.blossoms,rand);}
        k-=1;}
    }],
    // summer (S.summerLife), built on first use like autumn's sounds, so the other seasons' exports keep theirs
    [46,({t,step,day,calm})=>{
      if(!S.summerLife){if(N.semi)for(const g of N.semi)g.gain.setTargetAtTime(0,t,.5);return;}
      if(!N.semi){
        // aburazemi chorus: high bands of noise (fixed loop offsets), sizzling a little in level
        N.semi=[[-.55,.7,4300],[.45,3.1,5600]].map(([pan,off,f])=>{const s=AC.createBufferSource();s.buffer=M.white;s.loop=true;s.start(0,off);
          const p=AC.createStereoPanner();p.pan.value=pan;const g=gain(0);
          chain(s,p,filt('bandpass',f,2.2),filt('highpass',3000),g,M.bus.insects);return g;});
        N.minNext=0;
        N.higu=Array.from({length:4},(_,i)=>({pan:rand()*1.6-.8,f:4300+rand()*600,rate:9+rand()*3,next:0,th:i/4,amp:.012+.03*rand()}));
      }
      // the cicadas sing in the heat: from mid morning, loudest early afternoon, hushed by cloud and silent in rain
      const heat=sstep(.3,.4,tod)*(1-sstep(.7,.75,tod))*(1-cur.rain)*(1-cur.dark*.8);
      for(const g of N.semi)g.gain.setTargetAtTime(.07*heat*(.75+.5*rand()),t,.2);
      if(t>N.minNext){N.minNext=t+4+rand()*10;if(rand()<heat)minmin(t+.05,rand()*1.4-.7,.04+.06*rand());}
      // higurashi at dusk and before dawn, answering one another
      const dim=(Math.exp(-(((tod-.765)/.025)**2))+.7*Math.exp(-(((tod-.235)/.02)**2)))*(1-cur.rain);
      for(const c of N.higu){
        if(c.next<t)c.next=t+rand()*3;
        if(c.next<t+.25){if(c.th<dim*.999)c.next+=higurashi(c,c.next)+4+rand()*8;else c.next+=1+rand()*2;}
      }
    }],
    // winter (S.winterLife), built on first use
    [47,({t,step,day,calm})=>{
      if(!S.winterLife){if(N.snowBed)for(const g of N.snowBed)g.gain.setTargetAtTime(0,t,.5);return;}
      if(!N.snowBed){
        // the soft hiss of falling snow: a faint, very high, wide band of noise (fixed loop offsets)
        N.snowBed=[[-.6,1.7],[.6,3.3]].map(([pan,off])=>{const s=AC.createBufferSource();s.buffer=M.white;s.loop=true;s.start(0,off);
          const p=AC.createStereoPanner();p.pan.value=pan;const g=gain(0);
          chain(s,p,filt('highpass',4500),filt('lowpass',9000),g,M.bus.rain);return g;});
        N.crowNext=0;
      }
      for(const g of N.snowBed)g.gain.setTargetAtTime(.012*Math.pow(cur.rain,1.2),t,1);
      // crows by day, now and then, sometimes answered from far off; quiet in heavy snow
      if(t>N.crowNext){N.crowNext=t+15+rand()*35;
        if(rand()<day*(1-cur.rain*.7)){const pan=rand()*1.4-.7;crow(t+.05,pan,.05*(.6+.4*rand()));
          if(rand()<.5)crow(t+2+rand()*3,-pan*.8,.02);}}
    }],
    [58,({t,step,w})=>{
      // the fūrin rings in the breeze: struck more often as the wind rises, a few quick strikes as the clapper swings
      if(!S.summerLife)return;
      if(!N.furin){
        const out=gain(1),p=AC.createStereoPanner();p.pan.value=.3;out.connect(p).connect(M.bus.chime);
        N.furin=FURIN.map(([r,a,dec])=>{const o=AC.createOscillator();o.frequency.value=2350*r;const g=gain(0);o.connect(g).connect(out);o.start();return{g,a,dec};});
        N.furinNext=0;
      }
      const br=sstep(.35,1.1,w);
      if(t>N.furinNext&&rand()<(.08+.9*br)*step*4){
        const n=1+Math.floor(rand()*3*br+rand());let tt=t+rand()*.1;
        for(let i=0;i<n;i++){furin(tt,.03*(.5+.5*rand())*(1-i*.25)*(1-.5*cur.rain));tt+=.12+rand()*.3;}
        N.furinNext=tt+.2;
      }
    }],
    [60,({t})=>{
      // the temple bell at dusk: a slow series of strikes while the lanterns are being lit
      if(tod<.7)N.bellCount=0;
      if(tod>.762&&tod<.81&&N.bellCount<7&&t>N.bellNext){bell(t+.05);N.bellCount++;N.bellNext=t+16+rand()*10;}
    }],
    [70,({t,step})=>{
      // autumn dusk: a deer calls once or twice from far across the valley (at least once each dusk), sometimes answered
      if(!S.autumnLife)return;
      if(!N.deerIn){
        N.deerIn=gain(1);const lp=filt('lowpass',2200);N.deerIn.connect(lp);lp.connect(gain(.3)).connect(M.bus.deer);
        const sr=AC.sampleRate,ir=AC.createBuffer(2,sr*3.5,sr);
        for(let ch=0;ch<2;ch++){const d=ir.getChannelData(ch);for(let i=0;i<d.length;i++)d[i]=(rand()*2-1)*Math.pow(1-i/d.length,3);}
        const cv=AC.createConvolver();cv.buffer=ir;lp.connect(cv);chain(cv,gain(.6),M.bus.deer);
        N.deerNext=0;N.deerCount=0;
      }
      if(tod<.7){N.deerCount=0;return;}
      if(tod>.735&&tod<.83&&cur.rain<.3&&N.deerCount<2&&t>N.deerNext&&(rand()<.03*step||(tod>.8&&!N.deerCount))){
        const pan=rand()*1.2-.6;deer(t+.05,pan,.055);N.deerCount++;N.deerNext=t+25+rand()*20;
        if(rand()<.35)deer(t+8+rand()*4,-pan*.8,.028);
      }
    }]]
};
})();
