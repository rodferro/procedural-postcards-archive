// ---------- biome: Japanese garden (spring) ----------
// Everything Japan-specific lives inside this function; the engine only sees the descriptor it returns.
BIOMES.japan=(()=>{
// engine traits as in the lake (see src/biomes/lake/biome.js); wx: gentler spring showers, and heavy rain without
// lightning in place of a storm; rainLevel: the rain's hiss and patter at half the lake's level
const seasons={
  spring:{id:0,menu:'Spring',label:'Cherry blossom pond',names:{rain:'Showers',storm:'Heavy rain',flurries:'Drizzle'},
    snow:false,lightning:false,windPitch:1.05,windBoost:0,rainLevel:.5,
    wx:{rain:{cov:.9,rain:.42,dark:.26},storm:{cov:1,rain:.8,dark:.44},flurries:{cov:.7,rain:.18,dark:.1}}}};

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
// a bubble or drip from the stream: a short sine rising in pitch
function bubble(t0,pan,f,amp,dest){
  const v=tone(pan,dest,0);v.f(f,t0);v.f(f*(1.4+rand()*.5),t0+.03,true);
  v.g.gain.setValueAtTime(0,t0);v.g.gain.linearRampToValueAtTime(amp,t0+.004);v.g.gain.exponentialRampToValueAtTime(.0001,t0+.05);
  v.start(t0,t0+.06);
}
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
// temple bell (bonsho), far away: inharmonic partials, some in beating pairs, each with its own long decay, after the
// dull thud of the wooden striker
const BELL=[[.5,.45,16,0],[1,1,12,.55],[1.19,.4,8,.35],[1.51,.28,6,0],[2,.38,5,.8],[2.52,.22,4,0],[2.74,.18,3.5,.3],[3.33,.1,2.4,0],[4.17,.07,1.8,0]];
function bell(t0){
  const f0=124,end=t0+17;
  for(const[r,a,dec,beat]of BELL){
    for(const db of beat?[-beat/2,beat/2]:[0]){
      const o=AC.createOscillator(),g=AC.createGain();o.frequency.value=f0*r+db;
      g.gain.setValueAtTime(0,t0);g.gain.linearRampToValueAtTime(.06*a/(beat?2:1),t0+.01);g.gain.setTargetAtTime(0,t0+.01,dec/4);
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
  buses:[['water','Stream',10],['blossoms','Blossoms',35],['birds','Birds',40],['frogs','Frogs',50],['bell','Temple bell',60]],
  lifeBuses:['birds','frogs'], // through the engine's softened, reverberant life bus
  audioInit:[
    [20,()=>{N=M.japan={};
      // the stream: two bands of babbling noise to the right of the pond
      N.stream=[[1700,.9,.35],[3600,1.3,.6]].map(([f,Q,pan])=>{const g=gain(0),bp=filt('bandpass',f,Q);
        chain(loop(M.white,pan,rand),bp,g,M.bus.water);return{g,bp,f};});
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
      for(const v of N.stream){v.g.gain.setTargetAtTime(.045*(.55+.9*rand()),t,.04+.08*rand());v.bp.frequency.setTargetAtTime(v.f*(.85+.3*rand()),t,.1);}
      let k=16*step;while(k>0){if(rand()<k)bubble(t+rand()*step,.2+rand()*.5,500+rand()*1100,.004+rand()*.012,M.bus.water);k-=1;}
      // rain on the pond: soft plinks
      k=cur.rain*24*step;while(k>0){if(rand()<k)bubble(t+rand()*step,rand()*1.6-.8,1600+rand()*1800,.003+rand()*.006,M.bus.water);k-=1;}
    }],
    [30,({t,step,calm,day})=>{
      const dawn=Math.exp(-(((tod-.28)/.05)**2));
      const r=(dawn*.75+day*.18)*calm;
      if(rand()<r*step){const s=rand(),pan=rand()*1.6-.8,a=.35+rand()*.65;
        if(s<.45)uguisu(t+rand()*.1,pan,.05*a);else if(s<.75)mejiro(t+rand()*.1,pan,.025*a);else hiyodori(t+rand()*.1,pan,.03*a);}
    }],
    [40,({t})=>{
      // frogs from dusk to dawn, a chorus answering itself; heavy rain quiets them a little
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
    [60,({t})=>{
      // the temple bell at dusk: a slow series of strikes while the lanterns are being lit
      if(tod<.7)N.bellCount=0;
      if(tod>.762&&tod<.81&&N.bellCount<7&&t>N.bellNext){bell(t+.05);N.bellCount++;N.bellNext=t+16+rand()*10;}
    }]]
};
})();
