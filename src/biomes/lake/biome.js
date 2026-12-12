// ---------- biome: mountain lake (spring, summer, autumn and winter) ----------
// Everything lake-specific lives inside this function; the engine only sees the descriptor it returns.
BIOMES.lake=(()=>{
// Everything that differs by season lives here instead of in scattered booleans. id is the shader's uSeason.
// Engine traits: id, menu (Season menu), label (title line), names (weather names that differ), snow, lightning, windPitch, windBoost. The rest are
// the lake's own.
// snow: precipitation falls as snow (no rain sound, no ripples, 30 fps); ice: frozen lake (no fish plops);
// windBoost: extra wind level per unit of precipitation; water: lapping level; birds: songbird rate;
// crickets: 0/1; cricketN: how many of the 7 crickets can sing; trills: tree-cricket level; cold: crickets slow
// down with the evening temperature (Dolbear's law); fire: [base, extra after dark] for the cabin fire, or 0.
// autumnLife: leaf rustle, geese honks and the owl. springLife: meltwater, a cuckoo, a woodpecker, peepers at night.
// spring weather: showers come and go all day (next: the odds by time of day), and a downpour has no lightning
const SHOWERS={clear:[['clear',.4],['cloudy',.6]],cloudy:[['clear',.3],['cloudy',.15],['rain',.55]],rain:[['cloudy',.75],['rain',.15],['storm',.1]],storm:[['rain',1]]};
const seasons={
  spring:{id:3,menu:'Spring',label:'Spring thaw',names:{rain:'Showers',storm:'Downpour'},snow:false,ice:false,lightning:false,windPitch:1,windBoost:0,
    wx:{rain:{cov:.9,rain:.5,dark:.3},storm:{cov:1,rain:.8,dark:.45}},next:()=>SHOWERS,
    water:1,birds:1.6,crickets:0,cricketN:7,trills:0,cold:false,fire:0,autumnLife:false,springLife:true},
  summer:{id:0,menu:'Summer',label:'Mountain lake',names:{},snow:false,ice:false,lightning:true,windPitch:1,windBoost:0,water:1,birds:1,
    crickets:1,cricketN:7,trills:1,cold:false,fire:0,autumnLife:false},
  autumn:{id:1,menu:'Autumn',label:'Autumn cabin',names:{},snow:false,ice:false,lightning:true,windPitch:1,windBoost:0,water:1,birds:.5,
    crickets:1,cricketN:3,trills:.5,cold:true,fire:[.25,.45],autumnLife:true},
  winter:{id:2,menu:'Winter',label:'Winter cabin',names:{rain:'Snow',storm:'Blizzard',flurries:'Flurries'},snow:true,ice:true,lightning:false,
    windPitch:1.15,windBoost:.5,water:.35,birds:.2,crickets:0,cricketN:7,trills:1,cold:false,fire:[.6,.4],autumnLife:false}};

// autumn geese: a V of 7-11 crossing in GDUR seconds. The live page schedules its own crossings (daylight, no
// rain, every few minutes); exports cross at opts.geese times (GF). Audio reads the same flock state.
const GDUR=36;
const flock=(t0,r)=>({t0,y:.30+.12*r(),dir:r()<.5?-1:1,n:7+2*Math.floor(r()*3)});
const geeseAt=(f,t)=>f&&t>=f.t0&&t<f.t0+GDUR?[(t-f.t0)/GDUR,f.y,f.dir,f.n]:[0,0,0,0];
let gLive=null,gNext=60+Math.random()*120,tNow=0,GF=null;
const crossing=t=>GF?GF.find(f=>t>=f.t0&&t<f.t0+GDUR):gLive; // the flock to draw at scene time t
// the flock within 6 s of its crossing at scene time t (audio)
const flockNear=t=>(GF||(gLive?[gLive]:[])).find(f=>t>=f.t0-6&&t<f.t0+GDUR+6)||null;
window.__geese=()=>{gLive=flock(tNow,Math.random);}; // a crossing starts now

// ---- audio: the lake's nodes live in N (also M.lake), rebuilt with the rest of the graph. rand is the lake's own
// random stream (it shadows the engine's): pass it to the engine's loop() and burst().
let N={},rand=Math.random;
const SPECIES=[
  {f:3200,n:[3,6],dur:.07,gap:.05,sw:[1,1.4,.9],step:.06,amp:.05},
  {f:2400,n:[2,3],dur:.24,gap:.12,sw:[1.2,1,.82],step:-.08,amp:.045},
  {f:4300,n:[6,10],dur:.03,gap:.022,sw:[.9,1.3,1],step:0,amp:.035},
  {f:1900,n:[1,2],dur:.4,gap:.3,sw:[.95,1.05,.9],step:.12,amp:.04}];
function voice(pan,dest){const o=AC.createOscillator(),g=AC.createGain(),p=AC.createStereoPanner();
  o.type='sine';g.gain.value=0;p.pan.value=pan;o.connect(g).connect(p).connect(dest||M.bus.birds);return{o,g};}
function chirp(t0,pan,sp,dist){
  const{o,g}=voice(pan);const n=sp.n[0]+Math.floor(rand()*(sp.n[1]-sp.n[0]+1));let t=t0;
  const base=sp.f*(.94+rand()*.12);
  for(let i=0;i<n;i++){const f0=base*(1+sp.step*i),d=sp.dur;
    o.frequency.setValueAtTime(f0*sp.sw[0],t);o.frequency.exponentialRampToValueAtTime(f0*sp.sw[1],t+d*.5);
    o.frequency.exponentialRampToValueAtTime(f0*sp.sw[2],t+d);
    g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(sp.amp*dist,t+d*.2);g.gain.linearRampToValueAtTime(0,t+d);t+=d+sp.gap;}
  o.start(t0);o.stop(t+.05);
}
const HANN=Array.from({length:32},(_,i)=>Math.sin(Math.PI*i/31)**2);
function cricket(c,t0){
  const o=AC.createOscillator(),o2=AC.createOscillator(),g=AC.createGain(),h=AC.createGain(),p=AC.createStereoPanner();
  g.gain.value=0;h.gain.value=.12;p.pan.value=c.pan;o.connect(g);o2.connect(h).connect(g);g.connect(p).connect(M.bus.insects);
  let t=t0;
  for(let i=0;i<c.syl;i++){
    const a=c.amp*(i===0?.7:i===c.syl-1?.85:1);
    g.gain.setValueCurveAtTime(new Float32Array(HANN.map(v=>v*a)),t,c.sylLen);
    for(const [osc,m] of [[o,1],[o2,2]]){osc.frequency.setValueAtTime(c.f*m*1.015,t);osc.frequency.linearRampToValueAtTime(c.f*m*.985,t+c.sylLen);}
    t+=c.sylLen+c.gap;
  }
  o.start(t0);o2.start(t0);o.stop(t+.01);o2.stop(t+.01);
}
function plop(t0){const{o,g}=voice(rand()*1.4-.7,M.bus.water);o.frequency.setValueAtTime(380,t0);o.frequency.exponentialRampToValueAtTime(1300,t0+.06);
  g.gain.setValueAtTime(0,t0);g.gain.linearRampToValueAtTime(.05,t0+.005);g.gain.exponentialRampToValueAtTime(.0001,t0+.14);o.start(t0);o.stop(t0+.16);}
// goose honk: two detuned saws through nasal formants, pitch flipping up then down; often a two-note "ha-honk"
function honk(t0,pan,amp){
  const p=AC.createStereoPanner();p.pan.value=pan;const out=gain(1);out.connect(p).connect(M.bus.birds);
  const f1=filt('bandpass',950,4),f2=filt('bandpass',2300,5),lp=filt('lowpass',4200);f1.connect(lp);f2.connect(lp);lp.connect(out);
  const g=AC.createGain();g.gain.value=0;g.connect(f1);g.connect(f2);
  const os=[1,1.015].map(d=>{const o=AC.createOscillator();o.type='sawtooth';o.connect(g);return [o,d];});
  let t=t0;const nSyl=rand()<.45?2:1;const base=330+rand()*110;
  for(let i=0;i<nSyl;i++){const d=.11+rand()*.09,f=base*(i?1.12:1);
    for(const[o,dt] of os){o.frequency.setValueAtTime(f*.92*dt,t);o.frequency.linearRampToValueAtTime(f*1.12*dt,t+d*.3);o.frequency.linearRampToValueAtTime(f*.9*dt,t+d);}
    g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(amp,t+.015);g.gain.setValueAtTime(amp*.8,t+d*.7);g.gain.linearRampToValueAtTime(0,t+d);
    t+=d+.05+rand()*.05;}
  for(const[o]of os){o.start(t0);o.stop(t+.05);}
}
// owl: a soft low hooting phrase (hoo, hoo-hoo, hooo, hoo) with a slight pitch drop on each note
function owl(t0,pan,f,amp){
  const p=AC.createStereoPanner();p.pan.value=pan;const lp=filt('lowpass',1000);lp.connect(p).connect(M.bus.birds);
  const g=AC.createGain();g.gain.value=0;g.connect(lp);
  const o=AC.createOscillator(),o2=AC.createOscillator(),h=gain(.12);o.connect(g);o2.connect(h).connect(g);
  let t=t0;
  for(const[d,gap] of [[.26,.3],[.12,.06],[.12,.24],[.5,.22],[.3,0]]){
    for(const[osc,m] of [[o,1],[o2,2]]){osc.frequency.setValueAtTime(f*m*1.03,t);osc.frequency.exponentialRampToValueAtTime(f*m*.95,t+d);}
    g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(amp,t+.05);g.gain.setValueAtTime(amp,t+d-.06);g.gain.linearRampToValueAtTime(0,t+d);
    t+=d+gap;}
  o.start(t0);o2.start(t0);o.stop(t+.05);o2.stop(t+.05);
}
// autumn: leaf rustle following the gusts (wet leaves in rain are quiet), geese honks while a flock passes (they
// start before it enters and trail after it leaves), and an owl at night, sometimes answered by a distant one.
function autumnTick({t,step,w,calm}){
  const gst=sstep(.5,1.3,w),wet=1-cur.rain*.8;
  for(const g of N.leafBed)g.gain.setTargetAtTime((.003+.035*gst*gst)*wet*(.7+.6*rand()),t,.12);
  let k=(1+30*gst*gst)*wet*step;
  while(k>0){if(rand()<k){const tt=t+rand()*step,a=(.012+.03*rand())*wet,n=1+Math.floor(rand()*4);
    for(let i=0;i<n;i++)burst(tt+i*(.012+rand()*.03),M.white,'bandpass',2800+rand()*4500,1.4,a*(1-i*.15),.008+rand()*.03,rand()*1.6-.8,M.bus.leaves,rand);}
    k-=1;}
  const f=flockNear(sceneT);
  if(f){const p=(sceneT-f.t0)/GDUR,x=f.dir>0?p:1-p;
    const near=sstep(-.17,.05,p)*(1-sstep(.95,1.17,p)); // fades in before the flock enters, out after it leaves
    if(t>N.honkNext){N.honkNext=t+(.25+rand()*.9)*8/f.n;
      honk(t+rand()*.1,Math.max(-.9,Math.min(.9,(x-.5)*2.2)),.03*near*(.6+.4*rand()));}}
  const owlTime=1-sstep(.2,.24,tod)+sstep(.82,.86,tod);
  if(owlTime>.5&&cur.rain<.2&&t>N.owl.next){
    if(N.owl.next)owl(t+.05,-.45,300+rand()*20,.05*calm);
    if(N.owl.next&&rand()<.4)owl(t+3+rand()*3,.6,280+rand()*15,.022*calm);
    N.owl.next=t+20+rand()*40;
  }
}

// spring sounds, built on first use (so the other seasons' seeded streams are unchanged): trickling meltwater from the
// falls on the right (two noise bands with a babbling level, and drips), a distant cuckoo and a woodpecker drumming
// by day, and spring peepers at night, each on its own persistent voice (retriggered, no nodes per peep)
function cuckoo(t0,pan,amp){
  const{o,g}=voice(pan);const f=640+rand()*80,n=4+Math.floor(rand()*7);let t=t0;
  for(let i=0;i<n;i++){
    for(const[ff,d]of[[f,.17],[f*.8,.24]]){o.frequency.setValueAtTime(ff*1.02,t);o.frequency.linearRampToValueAtTime(ff*.98,t+d);
      g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(amp,t+.03);g.gain.setValueAtTime(amp*.8,t+d-.04);g.gain.linearRampToValueAtTime(0,t+d);t+=d+.1;}
    t+=.35+rand()*.15;}
  o.start(t0);o.stop(t+.05);
}
function woodpecker(t0,pan){
  const n=14+Math.floor(rand()*8),rate=16+rand()*6,f=1200+rand()*600;let t=t0;
  for(let i=0;i<n;i++){burst(t,M.white,'bandpass',f,2.5,.45*(1-i/n*.5),.04,pan,M.bus.birds,rand);t+=1/rate*(1+i*.012);}
}
// spring rainbow: wet follows the rain up at once and decays over ~25 s, so the bow shows only while the rain has
// nearly stopped after a real shower (never as one starts). Live it is tracked frame by frame; an export (frames
// rendered in any order) recomputes it from the scripted rain.
const BOW_TAU=25;let wet=0,wetT=null,exA=null,exStep=.1;
const bowOf=(w,r)=>{const s=(a,b,x)=>{x=Math.min(1,Math.max(0,(x-a)/(b-a)));return x*x*(3-2*x);};return s(.08,.25,w)*(1-s(.03,.12,r));};
function bowAt(t){
  if(VIDEO&&exA){const R=exA.rain,i=Math.min(R.length-1,Math.floor(t/exStep));let w=0;
    for(let j=i;j>=0&&(i-j)*exStep<BOW_TAU*5;j--)w=Math.max(w,R[j]*Math.exp(-(t-j*exStep)/BOW_TAU));
    return bowOf(w,R[i]);}
  const dt=wetT===null?0:Math.min(1,Math.max(0,t-wetT));wetT=t;
  wet=Math.max(cur.rain,wet*Math.exp(-dt/BOW_TAU));return bowOf(wet,cur.rain);
}
function springTick({t,step,day,calm}){
  if(!S.springLife){if(N.melt)for(const v of N.melt)v.g.gain.setTargetAtTime(0,t,.5);return;}
  if(!N.melt){
    N.melt=[[2200,1,.45,.9],[4200,1.4,.6,2.3]].map(([f,Q,pan,off])=>{const s=AC.createBufferSource();s.buffer=M.white;s.loop=true;s.start(0,off);
      const p=AC.createStereoPanner();p.pan.value=pan;const bp=filt('bandpass',f,Q),g=gain(0);chain(s,p,bp,g,M.bus.water);return{g,bp,f};});
    N.peep=Array.from({length:8},(_,i)=>{const o=AC.createOscillator(),g=gain(0),p=AC.createStereoPanner(),dist=.3+rand()*.7;
      p.pan.value=rand()*1.6-.8;chain(o,g,p,M.bus.insects);o.start();
      return{o,g,f:2700+rand()*500,period:.8+rand()*.6,next:0,th:i/8,amp:.006+.03*dist*dist};});
    N.cuckooNext=0;N.woodNext=0;
  }
  for(const v of N.melt){v.g.gain.setTargetAtTime(.012*(.5+rand()),t,.05+.08*rand());v.bp.frequency.setTargetAtTime(v.f*(.85+.3*rand()),t,.1);}
  let k=5*step;while(k>0){if(rand()<k)burst(t+rand()*step,M.white,'bandpass',3000+rand()*3000,4,.006+rand()*.01,.01,.4+rand()*.3,M.bus.water,rand);k-=1;}
  // the cuckoo calls through the morning, the woodpecker now and then by day; both quiet in rain
  const morn=sstep(.24,.3,tod)*(1-sstep(.55,.65,tod));
  if(t>N.cuckooNext){N.cuckooNext=t+20+rand()*40;if(rand()<(.3+.7*morn)*day*calm)cuckoo(t+.05,rand()*1.2-.6,.03);}
  if(t>N.woodNext){N.woodNext=t+(day>.5?18+rand()*35:5);if(rand()<.85*day*calm)woodpecker(t+.05,rand()*1.4-.7);}
  // spring peepers from dusk to dawn, a ringing chorus of short rising whistles
  const nightAmt=(1-sstep(.2,.26,tod)+sstep(.77,.83,tod))*(1-cur.rain*.4);
  for(const c of N.peep){
    if(c.next<t)c.next=t+rand()*c.period;
    while(c.next<t+step){
      if(c.th<nightAmt*.999){const t0=c.next;
        c.o.frequency.setValueAtTime(c.f*.86,t0);c.o.frequency.linearRampToValueAtTime(c.f,t0+.05);
        c.g.gain.setValueAtTime(0,t0);c.g.gain.linearRampToValueAtTime(c.amp,t0+.012);c.g.gain.linearRampToValueAtTime(0,t0+.065);}
      c.next+=c.period*(.9+.2*rand());
    }
  }
}

return {
  id:'lake',name:'Mountain lake', // id: hash token, --biome and opts.biome; name: Biome menu
  seasons,defaultSeason:'summer',
  uniformNames:['uGeese','uBow'],
  setUniforms(t){gl.uniform4fv(U.uGeese,season==='autumn'&&(VIDEO||!reduce)?geeseAt(crossing(t),t):[0,0,0,0]);
    gl.uniform1f(U.uBow,season==='spring'?bowAt(t):0);},
  exportReady(A,step){exA=A;exStep=step;},
  // live page, every frame: schedule geese crossings
  frame(t){
    tNow=t;
    if(season==='autumn'&&!reduce&&!(gLive&&t<gLive.t0+GDUR)&&t>gNext){
      if(tod>.22&&tod<.8&&cur.rain<.1)gLive=flock(t,Math.random);
      gNext=t+150+Math.random()*240;
    }
  },
  // export: the planned geese crossings, with flock shapes seeded by the world seed; merged into __video's result
  exportSetup(opts){
    const gr=prng(0x1B873593^Math.imul(seed,0xCC9E2D51));
    GF=(opts.geese||[]).map(t0=>flock(+t0,gr)).sort((a,b)=>a.t0-b.t0);
    return {geese:GF};
  },
  setRandom(r){rand=r;}, // export: the lake's seeded stream
  buses:[['water','Water',10],['birds','Birds',40],['insects','Crickets',50],['fire','Fire',60],['leaves','Leaves',70]],
  lifeBuses:['birds','insects'], // through the engine's softened, reverberant life bus
  audioInit:[
    [20,()=>{N=M.lake={};
      // lake lapping: low brown noise + soft slosh band, swelled by slow LFOs
      N.water=gain(0);chain(loop(M.brown,0,rand),filt('lowpass',320),N.water,M.bus.water);
      N.slosh=gain(0);chain(loop(M.white,.2,rand),filt('bandpass',700,1.2),N.slosh,M.bus.water);
      for(const [f,d] of [[.13,.03],[.21,.018]]){const o=AC.createOscillator();o.frequency.value=f;const dg=gain(d);o.connect(dg);dg.connect(N.water.gain);
        const dg2=gain(d*.25);o.connect(dg2);dg2.connect(N.slosh.gain);o.start();}
    }],
    [40,()=>{
      // distant tree-cricket trills: tones pulsed by a shaped LFO
      const sc=new Float32Array(256);for(let i=0;i<256;i++)sc[i]=Math.pow(Math.max(0,i/127.5-1),2.5);
      N.trills=[[2950,38,-.55],[3350,44,.45],[4650,31,.1]].map(([f,r,pan])=>{
        const o=AC.createOscillator();o.frequency.value=f;const am=gain(0),lfo=AC.createOscillator();lfo.frequency.value=r;
        const sh=AC.createWaveShaper();sh.curve=sc;lfo.connect(sh).connect(am.gain);
        const lvl=gain(0),pn=AC.createStereoPanner();pn.pan.value=pan;
        chain(o,am,lvl,pn,filt('lowpass',5000),M.bus.insects);o.start();lfo.start();return{lvl,next:0};});
    }],
    [41,()=>{
      // field crickets at different distances
      N.crickets=Array.from({length:7},(_,i)=>{const dist=.25+rand()*.75;return{pan:rand()*1.6-.8,f:4300+rand()*900,
        period:.45+rand()*.5,syl:3+Math.floor(rand()*2),sylLen:.014+rand()*.006,gap:.016+rand()*.008,
        next:0,rest:0,th:i/7,amp:.004+.032*dist*dist};});
    }],
    [50,()=>{
      N.fire=gain(0);chain(loop(M.white,.3,rand),filt('highpass',350),filt('bandpass',900,.6),N.fire,M.bus.fire);
      N.fireHiss=gain(0);chain(loop(M.white,.3,rand),filt('highpass',3200),N.fireHiss,M.bus.fire);
    }],
    [60,()=>{
      // autumn leaf rustle: a dry high noise bed that follows the gusts (fixed loop offsets, no rand(), like M.gust)
      N.leafBed=[[-.5,1.1],[.5,2.7]].map(([pan,off])=>{const s=AC.createBufferSource();s.buffer=M.white;s.loop=true;s.start(0,off);
        const p=AC.createStereoPanner();p.pan.value=pan;const g=gain(0);
        chain(s,p,filt('highpass',2200),filt('bandpass',4500,.7),g,M.bus.leaves);return g;});
      N.owl={next:0};N.honkNext=0;
    }]],
  audioTick:[
    [20,({t})=>{N.water.gain.setTargetAtTime(.05*(1-cur.rain*.6)*S.water,t,1);N.slosh.gain.setTargetAtTime(.012*(1-cur.rain*.7),t,1);}],
    [30,({t,step,calm,day})=>{
      const dawn=Math.exp(-(((tod-.29)/.045)**2)),dusk=Math.exp(-(((tod-.76)/.03)**2));
      const birdRate=(dawn*2.4+dusk*.6+day*.25)*calm*S.birds;
      if(rand()<birdRate*step)chirp(t+rand()*.1,rand()*1.6-.8,SPECIES[Math.floor(rand()*SPECIES.length)],.35+rand()*.65);
    }],
    [40,({t})=>{
      const nightAmt=(1-sstep(.2,.26,tod)+sstep(.78,.84,tod))*(1-cur.rain)*S.crickets;
      // cold nights: evening ~13 °C cooling to ~8 °C by dawn; Dolbear's law (chirps/min = 7(T-10)+40) against a 22 °C
      // summer night gives the period stretch. Fewer crickets sing (cricketN) and the trills are quieter.
      let crk=1;
      if(S.cold){const T=tod>.5?13-4*sstep(.78,1,tod):9-sstep(0,.25,tod);crk=124/Math.max(12,7*(T-10)+40);}
      const cOn=Math.min(nightAmt,S.cricketN/7)*.999;
      for(const c of N.crickets){if(c.next<t)c.next=t+rand()*c.period*crk;
        while(c.next<t+.25){if(c.th<cOn&&c.next>c.rest){cricket(c,c.next);if(rand()<.03)c.rest=c.next+2+rand()*5;}
          c.next+=c.period*crk*(.96+rand()*.08);}}
      for(const tr of N.trills){if(t>tr.next){tr.lv=rand()<.75?.004+rand()*.008:0;tr.next=t+3+rand()*8;}
        tr.lvl.gain.setTargetAtTime((tr.lv||0)*nightAmt*S.trills,t,1.5);}
    }],
    [60,({t,step})=>{
      if(!S.ice&&cur.rain<.1&&rand()<.05*step)plop(t+.05);
    }],
    [70,({t,step,day})=>{
      // crackling fire by the cabin: a soft ~900 Hz breathing hiss, a high hiss, crackles and the odd pop
      const fireAmt=S.fire?S.fire[0]+S.fire[1]*(1-day):0;
      N.fire.gain.setTargetAtTime(fireAmt*(.006+.008*rand()),t,.18);
      N.fireHiss.gain.setTargetAtTime(fireAmt*(.004+.006*rand()),t,.15);
      let fc=fireAmt*(6+6*rand())*step;
      while(fc>0){if(rand()<fc){const amp=(.02+rand()**3*.26)*fireAmt,tt=t+rand()*step;
        burst(tt,M.white,'bandpass',1200+rand()*4200,1.3,amp,.003+rand()*.016,.3+rand()*.16-.08,M.bus.fire,rand);
        if(rand()<.4)burst(tt+.01+rand()*.03,M.white,'bandpass',2500+rand()*3000,2,amp*.45,.004,.32,M.bus.fire,rand);}
        fc-=1;}
      if(rand()<fireAmt*.22*step)burst(t+rand()*step,M.white,'bandpass',900,1.5,.2*fireAmt,.05,.3,M.bus.fire,rand);
    }],
    [80,x=>{if(S.autumnLife)autumnTick(x);}],
    [85,x=>springTick(x)]]
};
})();
