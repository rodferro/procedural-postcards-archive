{
const cv=document.getElementById('c');
// shows a message in place of the scene and hides the control panel, which would do nothing
const fail=msg=>{const e=document.getElementById('err');e.textContent=msg;e.style.display='grid';document.getElementById('ui').style.display='none';};
const gl=cv.getContext('webgl2',{antialias:false,powerPreference:'low-power'});
if(!gl){fail("This postcard needs WebGL2, which this browser doesn't seem to offer.");}
else{
  const vs=`#version 300 es
  void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(p*2.-1.,0,1);}`;
  const U={};
  // Builds the program. Runs again after a lost context is restored (mobile browsers drop it under memory pressure).
  function setupGL(){
    const mk=(t,s)=>{const sh=gl.createShader(t);gl.shaderSource(sh,s);gl.compileShader(sh);
      if(gl.getShaderParameter(sh,gl.COMPILE_STATUS))return sh;console.error(gl.getShaderInfoLog(sh));return null;};
    const v=mk(gl.VERTEX_SHADER,vs),f=mk(gl.FRAGMENT_SHADER,document.getElementById('fs').textContent),pr=gl.createProgram();
    if(v&&f){gl.attachShader(pr,v);gl.attachShader(pr,f);gl.linkProgram(pr);}
    if(!v||!f||!gl.getProgramParameter(pr,gl.LINK_STATUS)){
      if(gl.isContextLost())return false; // a restore event will follow
      if(v&&f)console.error(gl.getProgramInfoLog(pr));
      fail("This postcard's shader didn't compile on this device. The browser console has the details.");return false;}
    gl.useProgram(pr);
    gl.bindVertexArray(gl.createVertexArray());
    for(const n of['uRes','uTime','uTod','uSeed','uWind','uMoon','uCov','uRain','uDark','uFlash','uSeason','uDrift','uCO','uPan','uSpan','uGeese'])U[n]=gl.getUniformLocation(pr,n);
    return true;
  }
  let glOK=setupGL();
  cv.addEventListener('webglcontextlost',e=>{e.preventDefault();glOK=false;});
  cv.addEventListener('webglcontextrestored',()=>{glOK=setupGL();resize();});
  // Time and drift are sent wrapped so shader inputs stay small (see cyc/dcyc in the shader).
  const TP=5780,DP=5780; // must match the shader constants
  const CO=new Float32Array(10); // cloud drift per layer and octave, wrapped mod 289 in double precision
  const cloudOff=d=>{for(let l=0;l<2;l++)for(let i=0;i<5;i++)CO[l*5+i]=(d*(.006+l*.004)*2*2.02**i)%289;return CO;};

  const $=id=>document.getElementById(id);
  // mulberry32: small seeded PRNG for everything the video export must reproduce
  const prng=s=>()=>{s=s+0x6D2B79F5|0;let x=Math.imul(s^s>>>15,1|s);x=x+Math.imul(x^x>>>7,61|x)^x;return((x^x>>>14)>>>0)/4294967296;};
  const ui=$('ui'),todIn=$('tod'),todOut=$('todOut'),lenIn=$('len'),lenOut=$('lenOut'),liveBtn=$('liveBtn');
  let seed, tod=.70, dayCount=12, live=false;
  // reduced motion: time stays frozen unless the user scrubs it (or picks Real clock), no lightning, steady wind
  let reduce=false;{const mq=matchMedia('(prefers-reduced-motion: reduce)');reduce=mq.matches;mq.addEventListener?.('change',e=>{reduce=e.matches;});}
  const pad=n=>String(n).padStart(2,'0');
  const fmt=t=>{const m=Math.floor(t*1440)%1440;return pad(Math.floor(m/60))+':'+pad(m%60);};

  // weather state machine
  const WX={clear:{cov:.08,rain:0,dark:0,label:'Clear'},cloudy:{cov:.6,rain:0,dark:.14,label:'Cloudy'},
    rain:{cov:1,rain:.65,dark:.42,label:'Rain'},storm:{cov:1,rain:1,dark:.64,label:'Storm'},
    flurries:{cov:.65,rain:.3,dark:.12,label:'Flurries'}}; // flurries: scripted renders only
  const NEXT={clear:[['clear',.3],['cloudy',.7]],cloudy:[['clear',.4],['cloudy',.2],['rain',.4]],
    rain:[['cloudy',.5],['rain',.25],['storm',.25]],storm:[['rain',1]]};
  let wState='clear',wMode='auto',wLeft=60,flash=0;
  const cur={cov:.08,rain:0,dark:0},WK=['cov','rain','dark'];
  // Shared by the live loop and the video export, so an export matches what the page shows.
  const windAt=(t,dark)=>.55+.25*Math.sin(t*.05)+.2*Math.sin(t*.13+1)+dark*.6;
  // ease weather values toward the target with a 7 s time constant; snap when close so uRain etc. reach exactly 0
  const easeTo=(c,tg,dt)=>{const k=1-Math.exp(-dt/7);for(const key of WK){c[key]+=(tg[key]-c[key])*k;if(Math.abs(tg[key]-c[key])<1e-3)c[key]=tg[key];}};
  const seedU=()=>(seed%997)*.731;
  const writeHash=()=>{try{history.replaceState(null,'','#seed'+seed+(season==='summer'?'':'-'+season));}catch(e){}};
  const pick=s=>{let r=Math.random();for(const[n,p]of NEXT[s]){if((r-=p)<=0)return n;}return s;};
  const wxSel=$('wx');
  // Everything that differs by season lives here instead of in scattered booleans. id is the shader's uSeason.
  // snow: precipitation falls as snow (no rain sound, no ripples, 30 fps); ice: frozen lake (no fish plops);
  // windBoost: extra wind level per unit of precipitation; water: lapping level; birds: songbird rate;
  // crickets: 0/1; cricketN: how many of the 7 crickets can sing; trills: tree-cricket level; cold: crickets slow
  // down with the evening temperature (Dolbear's law); fire: [base, extra after dark] for the cabin fire, or 0.
  // autumnLife: leaf rustle, geese honks and the owl.
  const SEASONS={
    summer:{id:0,label:'Mountain lake',names:{},snow:false,ice:false,lightning:true,windPitch:1,windBoost:0,water:1,birds:1,
      crickets:1,cricketN:7,trills:1,cold:false,fire:0,autumnLife:false},
    autumn:{id:1,label:'Autumn cabin',names:{},snow:false,ice:false,lightning:true,windPitch:1,windBoost:0,water:1,birds:.5,
      crickets:1,cricketN:3,trills:.5,cold:true,fire:[.25,.45],autumnLife:true},
    winter:{id:2,label:'Winter cabin',names:{rain:'Snow',storm:'Blizzard',flurries:'Flurries'},snow:true,ice:true,lightning:false,
      windPitch:1.15,windBoost:.5,water:.35,birds:.2,crickets:0,cricketN:7,trills:1,cold:false,fire:[.6,.4],autumnLife:false}};
  let season='summer',S=SEASONS.summer,drift=0;
  const wxName=k=>S.names[k]||WX[k].label;
  const updLabel=()=>{$('seedLabel').textContent=S.label+' · seed '+seed+' · '+wxName(wMode==='auto'?wState:wMode);};
  function setSeason(name){
    season=SEASONS[name]?name:'summer';S=SEASONS[season];$('season').value=season;
    wxSel.querySelector('[value=rain]').textContent=wxName('rain');
    wxSel.querySelector('[value=storm]').textContent=wxName('storm');
    updLabel();writeHash();
  }
  wxSel.addEventListener('change',()=>{wMode=wxSel.value;updLabel();});
  function stepWeather(dt,dayLenSec){
    if(wMode==='auto'){wLeft-=dt;if(wLeft<=0){wState=pick(wState);wLeft=Math.max(40,(.06+Math.random()*.12)*dayLenSec);updLabel();}}
    easeTo(cur,WX[wMode==='auto'?wState:wMode],dt);
    flash*=Math.exp(-dt*9);
    if(!reduce&&S.lightning&&(wMode==='auto'?wState:wMode)==='storm'&&cur.rain>.8&&Math.random()<dt*.12){
      flash=1;onBolt();if(Math.random()<.6)setTimeout(()=>{flash=Math.max(flash,.8);},90+Math.random()*120);}
  }
  window.__wx=m=>{wMode=m;if(!wxSel.querySelector(`[value="${m}"]`))wxSel.add(new Option(wxName(m),m)); // e.g. flurries
    wxSel.value=m;if(WX[m])for(const key of WK)cur[key]=WX[m][key];updLabel();};

  // autumn geese: a V of 7-11 crossing in GDUR seconds. The live page schedules its own crossings (daylight, no
  // rain, every few minutes); exports cross at opts.geese times. Audio reads the same flock state (geeseAt).
  const GDUR=36;
  const flock=(t0,r)=>({t0,y:.30+.12*r(),dir:r()<.5?-1:1,n:7+2*Math.floor(r()*3)});
  const geeseAt=(f,t)=>f&&t>=f.t0&&t<f.t0+GDUR?[(t-f.t0)/GDUR,f.y,f.dir,f.n]:[0,0,0,0];
  let gLive=null,gNext=60+Math.random()*120,tNow=0,windPin=null;
  // the flock within 6 s of its crossing at scene time t (audio); the export swaps in its own planned flocks
  let geeseNear=t=>gLive&&t>=gLive.t0-6&&t<gLive.t0+GDUR+6?gLive:null,sceneT=0;
  window.__geese=()=>{gLive=flock(tNow,Math.random);}; // a crossing starts now
  window.__wind=v=>{windPin=v==null?null:+v;}; // pin the wind (debug and screenshots); __wind() releases it

  function setSeed(s){seed=s;updLabel();writeHash();}
  const randomSeed=()=>Math.floor(Math.random()*9000)+1000;
  // #seed1187, #seed1187-autumn or #seed1187-winter; also follows hash edits in the address bar
  const fromHash=()=>{const m=/seed(\d+)/.exec(location.hash),sm=/(autumn|winter)/.exec(location.hash);
    seed=m?+m[1]:randomSeed();setSeason(sm?sm[1]:'summer');};
  $('season').addEventListener('change',e=>setSeason(e.target.value));
  addEventListener('hashchange',fromHash);
  fromHash();

  function resize(){
    const dpr=window.devicePixelRatio||1;
    const w=innerWidth*dpr,h=innerHeight*dpr;
    const px=Math.max(1,Math.round(Math.sqrt(w*h/62000)));
    cv.width=Math.ceil(w/px);cv.height=Math.ceil(h/px);
    // exactly px device pixels per canvas pixel (an even pixel grid); the canvas is anchored bottom-left and
    // overhangs the window by less than one canvas pixel at the top and right
    cv.style.width=cv.width*px/dpr+'px';cv.style.height=cv.height*px/dpr+'px';
    gl.viewport(0,0,cv.width,cv.height);
  }
  addEventListener('resize',resize);resize();

  todIn.addEventListener('input',()=>{tod=todIn.value/1440;if(live)setLive(false);});
  lenIn.addEventListener('input',()=>{lenOut.textContent=lenIn.value+' min';});
  $('newBtn').addEventListener('click',()=>setSeed(randomSeed()));
  function setLive(v){live=v;liveBtn.setAttribute('aria-pressed',v);}
  liveBtn.addEventListener('click',()=>setLive(!live));

  // The panel fades after 6 s without input, but not while keyboard focus is in it or the mixer is open
  // (:focus-visible, because Chrome leaves focus on a button clicked with the mouse, which shouldn't pin the panel).
  // Clicking the scene hides it until the next click or key press (moving the mouse doesn't bring it back).
  let idleT,held=false;
  const mixD=ui.querySelector('details.mix');
  const busy=()=>mixD.open||!!ui.querySelector(':focus-visible');
  const arm=()=>{clearTimeout(idleT);idleT=setTimeout(()=>{if(busy())arm();else ui.classList.add('idle');},6000);};
  const wake=()=>{held=false;ui.classList.remove('idle');arm();};
  addEventListener('pointermove',()=>{if(!held)wake();});
  addEventListener('keydown',wake);
  ui.addEventListener('pointerdown',wake);
  ui.addEventListener('focusout',arm);mixD.addEventListener('toggle',arm);
  cv.addEventListener('click',()=>{if(ui.classList.contains('idle'))wake();else{clearTimeout(idleT);held=true;ui.classList.add('idle');}});
  wake();

  // ---------- procedural nature audio (Web Audio, no samples) ----------
  // All audio randomness goes through rand(): Math.random live, a seeded PRNG for the offline export render.
  let rand=Math.random;
  let AC=null,soundOn=false,M={};
  const MIXK=[['wind','Wind'],['water','Water'],['rain','Rain'],['thunder','Thunder'],['birds','Birds'],['insects','Crickets'],['fire','Fire'],['leaves','Leaves']];
  let mix={};try{mix=JSON.parse(localStorage.getItem('pp-mix')||'{}');}catch(e){}
  if(!mix||typeof mix!=='object')mix={};
  const mixV=k=>typeof mix[k]==='number'&&isFinite(mix[k])?Math.min(200,Math.max(0,mix[k])):100; // ignore bad saved values
  $('mixer').innerHTML=MIXK.map(([k,l])=>`<div class="row"><label for="mx-${k}">${l}</label><input id="mx-${k}" type="range" min="0" max="200" step="5" value="${mixV(k)}"><output id="mo-${k}">${mixV(k)}%</output></div>`).join('')+'<button id="mixReset" type="button">Reset mix</button>';
  const setMix=(k,v)=>{mix[k]=v;$('mx-'+k).value=v;$('mo-'+k).textContent=v+'%';if(M.bus)M.bus[k].gain.setTargetAtTime(v/100,AC.currentTime,.05);
    try{localStorage.setItem('pp-mix',JSON.stringify(mix));}catch(e){}};
  for(const[k]of MIXK)$('mx-'+k).addEventListener('input',e=>setMix(k,+e.target.value));
  $('mixReset').addEventListener('click',()=>{for(const[k]of MIXK)setMix(k,100);});
  const volIn=$('vol'),volOut=$('volOut'),sndBtn=$('sndBtn');
  let OFF=false; // true while rendering offline for the video export
  const filt=(type,f,Q)=>{const b=AC.createBiquadFilter();b.type=type;b.frequency.value=f;if(Q)b.Q.value=Q;return b;};
  const gain=v=>{const g=AC.createGain();g.gain.value=v;return g;};
  function initAudio(ctx){
    AC=ctx||new (window.AudioContext||window.webkitAudioContext)();
    const sr=AC.sampleRate,len=sr*4;
    const mkBuf=fn=>{const b=AC.createBuffer(1,len,sr),d=b.getChannelData(0);fn(d);return b;};
    const white=mkBuf(d=>{for(let i=0;i<d.length;i++)d[i]=rand()*2-1;});
    const brown=mkBuf(d=>{let l=0;for(let i=0;i<d.length;i++){l=(l+.02*(rand()*2-1))/1.02;d[i]=l*3.5;}
      const drift=d[d.length-1]-d[0];for(let i=0;i<d.length;i++)d[i]-=drift*i/d.length;});
    M.white=white;M.brown=brown;
    const master=AC.createGain();master.gain.value=0;
    const comp=AC.createDynamicsCompressor();comp.threshold.value=-14;
    master.connect(comp).connect(AC.destination);M.master=master;
    M.bus={};for(const[k]of MIXK){const g=AC.createGain();g.gain.value=mixV(k)/100;g.connect(master);M.bus[k]=g;}
    const an=AC.createAnalyser();an.fftSize=1024;comp.connect(an);M.an=an;
    const loop=(buf,pan)=>{const s=AC.createBufferSource();s.buffer=buf;s.loop=true;s.start(0,rand()*3.5);
      const p=AC.createStereoPanner();p.pan.value=pan;s.connect(p);return p;};
    const chain=(...n)=>{for(let i=0;i<n.length-1;i++)n[i].connect(n[i+1]);return n[n.length-1];};
    // wind: two decorrelated brown-noise bands
    M.wind=[-.6,.6].map(pan=>{const bp=filt('bandpass',400,.6),g=gain(0);chain(loop(brown,pan),bp,g,M.bus.wind);return{bp,g};});
    // winter blizzard gusts: a soft high band that only opens in a storm. Fixed loop offsets instead of rand(),
    // so adding it leaves the seeded random stream (and every calm section of an export) unchanged.
    M.gust=[[-.4,.7],[.4,2.1]].map(([pan,off])=>{const s=AC.createBufferSource();s.buffer=white;s.loop=true;s.start(0,off);
      const p=AC.createStereoPanner();p.pan.value=pan;const bp=filt('bandpass',1600,.7),g=gain(0);
      chain(s,p,bp,filt('lowpass',4000),g,M.bus.wind);return{bp,g};});
    // rain: hiss in two channels
    M.rain=[-.7,.7].map(pan=>{const g=gain(0);chain(loop(white,pan),filt('highpass',900),filt('lowpass',6500),g,M.bus.rain);return g;});
    // lake lapping: low brown noise + soft slosh band, swelled by slow LFOs
    M.water=gain(0);chain(loop(brown,0),filt('lowpass',320),M.water,M.bus.water);
    M.slosh=gain(0);chain(loop(white,.2),filt('bandpass',700,1.2),M.slosh,M.bus.water);
    for(const [f,d] of [[.13,.03],[.21,.018]]){const o=AC.createOscillator();o.frequency.value=f;const dg=gain(d);o.connect(dg);dg.connect(M.water.gain);
      const dg2=gain(d*.25);o.connect(dg2);dg2.connect(M.slosh.gain);o.start();}
    // shared bus for birds / insects, slightly softened
    M.life=gain(1);chain(M.life,filt('lowpass',7000),master);
    for(const k of['birds','insects']){M.bus[k].disconnect();M.bus[k].connect(M.life);}
    // night-air space for birds and insects
    const ir=AC.createBuffer(2,Math.floor(sr*1.2),sr);
    for(let ch=0;ch<2;ch++){const d=ir.getChannelData(ch);for(let i=0;i<d.length;i++)d[i]=(rand()*2-1)*Math.pow(1-i/d.length,3);}
    const conv=AC.createConvolver();conv.buffer=ir;M.life.connect(conv);chain(conv,gain(.22),master);
    // distant tree-cricket trills: tones pulsed by a shaped LFO
    const sc=new Float32Array(256);for(let i=0;i<256;i++)sc[i]=Math.pow(Math.max(0,i/127.5-1),2.5);
    M.trills=[[2950,38,-.55],[3350,44,.45],[4650,31,.1]].map(([f,r,pan])=>{
      const o=AC.createOscillator();o.frequency.value=f;const am=gain(0),lfo=AC.createOscillator();lfo.frequency.value=r;
      const sh=AC.createWaveShaper();sh.curve=sc;lfo.connect(sh).connect(am.gain);
      const lvl=gain(0),pn=AC.createStereoPanner();pn.pan.value=pan;
      chain(o,am,lvl,pn,filt('lowpass',5000),M.bus.insects);o.start();lfo.start();return{lvl,next:0};});
    // field crickets at different distances
    M.crickets=Array.from({length:7},(_,i)=>{const dist=.25+rand()*.75;return{pan:rand()*1.6-.8,f:4300+rand()*900,
      period:.45+rand()*.5,syl:3+Math.floor(rand()*2),sylLen:.014+rand()*.006,gap:.016+rand()*.008,
      next:0,rest:0,th:i/7,amp:.004+.032*dist*dist};});
    M.fire=gain(0);chain(loop(white,.3),filt('highpass',350),filt('bandpass',900,.6),M.fire,M.bus.fire);
    M.fireHiss=gain(0);chain(loop(white,.3),filt('highpass',3200),M.fireHiss,M.bus.fire);
    // autumn leaf rustle: a dry high noise bed that follows the gusts (fixed loop offsets, no rand(), like M.gust)
    M.leafBed=[[-.5,1.1],[.5,2.7]].map(([pan,off])=>{const s=AC.createBufferSource();s.buffer=white;s.loop=true;s.start(0,off);
      const p=AC.createStereoPanner();p.pan.value=pan;const g=gain(0);
      chain(s,p,filt('highpass',2200),filt('bandpass',4500,.7),g,M.bus.leaves);return g;});
    M.owl={next:0};M.honkNext=0;
  }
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
  function burst(t0,buf,type,f,Q,amp,dur,pan,dest){const s=AC.createBufferSource();s.buffer=buf;const b=filt(type,f,Q);
    const g=AC.createGain();g.gain.value=0;const p=AC.createStereoPanner();p.pan.value=pan;
    g.gain.setValueAtTime(amp,t0);g.gain.exponentialRampToValueAtTime(.0001,t0+dur);
    s.connect(b).connect(g).connect(p).connect(dest);s.start(t0,rand()*3);s.stop(t0+dur+.02);}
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
  const sstep=(a,b,x)=>{x=Math.min(1,Math.max(0,(x-a)/(b-a)));return x*x*(3-2*x);};
  function audioTick(dt,wind){
    if(!AC||!soundOn||(AC.state!=='running'&&!OFF))return;aAcc+=dt;if(aAcc<.1)return;const step=aAcc;aAcc=0;const t=AC.currentTime;
    M.master.gain.setTargetAtTime(soundOn?(volIn.value/100)*1.5:0,t,.4);
    const w=Math.max(0,wind);
    const wf=S.windBoost?1+cur.rain*S.windBoost:1;
    // storm: 0 up to steady snow, 1 in a full blizzard; gs: deterministic gusts every few seconds (no rand())
    const storm=S.snow?sstep(.65,1,cur.rain):0;
    const gs=storm?sstep(.4,.95,.5+.32*Math.sin(t*.83)+.18*Math.sin(t*2.17+1.3)):0;
    const sw=1+storm*(.45+.55*gs);
    for(const v of M.wind){v.g.gain.setTargetAtTime((.04+.14*w*w)*wf*sw,t,.7);
      v.bp.frequency.setTargetAtTime((200+380*w+rand()*40)*S.windPitch*(1+storm*.25*gs),t,.9);}
    for(const v of M.gust){v.g.gain.setTargetAtTime(storm*(.008+.024*gs),t,.3);v.bp.frequency.setTargetAtTime(1300+1200*gs,t,.5);}
    for(const g of M.rain)g.gain.setTargetAtTime(S.snow?0:.3*Math.pow(cur.rain,1.3),t,.8);
    M.water.gain.setTargetAtTime(.05*(1-cur.rain*.6)*S.water,t,1);M.slosh.gain.setTargetAtTime(.012*(1-cur.rain*.7),t,1);
    const calm=(1-cur.rain)*(1-cur.dark*.8);
    const dawn=Math.exp(-(((tod-.29)/.045)**2)),dusk=Math.exp(-(((tod-.76)/.03)**2));
    const day=sstep(.25,.3,tod)*(1-sstep(.74,.79,tod));
    const birdRate=(dawn*2.4+dusk*.6+day*.25)*calm*S.birds;
    if(rand()<birdRate*step)chirp(t+rand()*.1,rand()*1.6-.8,SPECIES[Math.floor(rand()*SPECIES.length)],.35+rand()*.65);
    const nightAmt=(1-sstep(.2,.26,tod)+sstep(.78,.84,tod))*(1-cur.rain)*S.crickets;
    // cold nights: evening ~13 °C cooling to ~8 °C by dawn; Dolbear's law (chirps/min = 7(T-10)+40) against a 22 °C
    // summer night gives the period stretch. Fewer crickets sing (cricketN) and the trills are quieter.
    let crk=1;
    if(S.cold){const T=tod>.5?13-4*sstep(.78,1,tod):9-sstep(0,.25,tod);crk=124/Math.max(12,7*(T-10)+40);}
    const cOn=Math.min(nightAmt,S.cricketN/7)*.999;
    for(const c of M.crickets){if(c.next<t)c.next=t+rand()*c.period*crk;
      while(c.next<t+.25){if(c.th<cOn&&c.next>c.rest){cricket(c,c.next);if(rand()<.03)c.rest=c.next+2+rand()*5;}
        c.next+=c.period*crk*(.96+rand()*.08);}}
    for(const tr of M.trills){if(t>tr.next){tr.lv=rand()<.75?.004+rand()*.008:0;tr.next=t+3+rand()*8;}
      tr.lvl.gain.setTargetAtTime((tr.lv||0)*nightAmt*S.trills,t,1.5);}
    let k=(S.snow?0:cur.rain)*14*step;while(k>0){if(rand()<k)burst(t+rand()*step,M.white,'bandpass',2500+rand()*2500,2,.04+rand()*.05,.03,rand()*1.8-.9,M.bus.rain);k-=1;}
    if(!S.ice&&cur.rain<.1&&rand()<.05*step)plop(t+.05);
    // crackling fire by the cabin: a soft ~900 Hz breathing hiss, a high hiss, crackles and the odd pop
    const fireAmt=S.fire?S.fire[0]+S.fire[1]*(1-day):0;
    M.fire.gain.setTargetAtTime(fireAmt*(.006+.008*rand()),t,.18);
    M.fireHiss.gain.setTargetAtTime(fireAmt*(.004+.006*rand()),t,.15);
    let fc=fireAmt*(6+6*rand())*step;
    while(fc>0){if(rand()<fc){const amp=(.02+rand()**3*.26)*fireAmt,tt=t+rand()*step;
      burst(tt,M.white,'bandpass',1200+rand()*4200,1.3,amp,.003+rand()*.016,.3+rand()*.16-.08,M.bus.fire);
      if(rand()<.4)burst(tt+.01+rand()*.03,M.white,'bandpass',2500+rand()*3000,2,amp*.45,.004,.32,M.bus.fire);}
      fc-=1;}
    if(rand()<fireAmt*.22*step)burst(t+rand()*step,M.white,'bandpass',900,1.5,.2*fireAmt,.05,.3,M.bus.fire);
    if(S.autumnLife)autumnTick(t,step,w,calm);
  }
  // autumn: leaf rustle following the gusts (wet leaves in rain are quiet), geese honks while a flock passes (they
  // start before it enters and trail after it leaves), and an owl at night, sometimes answered by a distant one.
  function autumnTick(t,step,w,calm){
    const gst=sstep(.5,1.3,w),wet=1-cur.rain*.8;
    for(const g of M.leafBed)g.gain.setTargetAtTime((.003+.035*gst*gst)*wet*(.7+.6*rand()),t,.12);
    let k=(1+30*gst*gst)*wet*step;
    while(k>0){if(rand()<k){const tt=t+rand()*step,a=(.012+.03*rand())*wet,n=1+Math.floor(rand()*4);
      for(let i=0;i<n;i++)burst(tt+i*(.012+rand()*.03),M.white,'bandpass',2800+rand()*4500,1.4,a*(1-i*.15),.008+rand()*.03,rand()*1.6-.8,M.bus.leaves);}
      k-=1;}
    const f=geeseNear(sceneT);
    if(f){const p=(sceneT-f.t0)/GDUR,x=f.dir>0?p:1-p;
      const near=sstep(-.17,.05,p)*(1-sstep(.95,1.17,p)); // fades in before the flock enters, out after it leaves
      if(t>M.honkNext){M.honkNext=t+(.25+rand()*.9)*8/f.n;
        honk(t+rand()*.1,Math.max(-.9,Math.min(.9,(x-.5)*2.2)),.03*near*(.6+.4*rand()));}}
    const owlTime=1-sstep(.2,.24,tod)+sstep(.82,.86,tod);
    if(owlTime>.5&&cur.rain<.2&&t>M.owl.next){
      if(M.owl.next)owl(t+.05,-.45,300+rand()*20,.05*calm);
      if(M.owl.next&&rand()<.4)owl(t+3+rand()*3,.6,280+rand()*15,.022*calm);
      M.owl.next=t+20+rand()*40;
    }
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

  let last=performance.now(),t0=last;
  let VIDEO=false;
  function frame(now){
    if(VIDEO)return;
    requestAnimationFrame(frame);
    // 30 fps is plenty for this slow scene (and matches the video export). Falling rain moves about 9 canvas
    // pixels per frame at 30 fps, which strobes, so rain and lightning get 60 fps. The -4 ms absorbs rAF jitter.
    const fast=(cur.rain>.05&&!S.snow)||flash>.02;
    if(now-last<(fast?1000/60:1000/30)-4)return;
    const dt=Math.min(.1,(now-last)/1000);last=now;
    const t=(now-t0)/1000;
    if(live){const d=new Date();tod=(d.getHours()*3600+d.getMinutes()*60+d.getSeconds())/86400;dayCount=Math.floor(Date.now()/864e5);}
    else if(!reduce){tod+=dt/(lenIn.value*60);if(tod>=1){tod-=1;dayCount++;}}
    const tv=Math.round(tod*1440)%1440,ts=fmt(tod);
    if(document.activeElement!==todIn&&+todIn.value!==tv) todIn.value=tv;
    if(todOut.textContent!==ts) todOut.textContent=ts;
    stepWeather(dt,live?86400:lenIn.value*60);
    tNow=t;
    if(season==='autumn'&&!reduce&&!(gLive&&t<gLive.t0+GDUR)&&t>gNext){
      if(tod>.22&&tod<.8&&cur.rain<.1)gLive=flock(t,Math.random);
      gNext=t+150+Math.random()*240;
    }
    const wind=windPin??windAt(reduce?0:t,cur.dark);
    sceneT=t;audioTick(dt,wind);
    drift+=wind*dt;
    if(glOK){
    gl.uniform2f(U.uRes,cv.width,cv.height);
    gl.uniform1f(U.uTime,reduce?0:t%TP);
    gl.uniform1f(U.uTod,tod);
    gl.uniform1f(U.uSeed,seedU());
    gl.uniform1f(U.uWind,wind);
    gl.uniform1f(U.uMoon,((dayCount%29.5)/29.5+.5)%1);
    gl.uniform4fv(U.uGeese,season==='autumn'&&!reduce?geeseAt(gLive,t):[0,0,0,0]);
    gl.uniform1f(U.uSeason,S.id);gl.uniform1f(U.uDrift,reduce?0:drift%DP);gl.uniform1fv(U.uCO,cloudOff(reduce?0:drift));
    gl.uniform1f(U.uCov,cur.cov);gl.uniform1f(U.uRain,cur.rain);gl.uniform1f(U.uDark,cur.dark);gl.uniform1f(U.uFlash,Math.min(1,flash));
    gl.drawArrays(gl.TRIANGLES,0,3);
    }
  }
  requestAnimationFrame(frame);
  window.__setTod=v=>{tod=v;};

  // ---------- deterministic video export: one scripted day ----------
  // One-way: stops the live loop and, once audio() runs, replaces the live audio graph. Reload to get the page back.
  window.__video=(DUR=600,opts={})=>{
    setSeason(opts.season||(opts.winter?'winter':'summer'));
    VIDEO=true;
    const STEP=.1,N=Math.round(DUR/STEP)+2;
    // time of day: starts at todStart and covers todSpan of a day over the whole video (default: one day from .19)
    const T0=opts.todStart??.19,TS=opts.todSpan??1;
    const rnd=prng(0x2545F491^Math.imul(seed,0x9E3779B1)); // lightning schedule, different for every seed
    const plan=opts.plan||[[0,'clear'],[.18,'cloudy'],[.27,'rain'],[.33,'storm'],[.39,'rain'],[.45,'cloudy'],[.5,'clear']];
    const nameAt=f=>{let s='clear';for(const[a,n]of plan)if(f>=a)s=n;return s;};
    const gr=prng(0x1B873593^Math.imul(seed,0xCC9E2D51)); // flock shapes, seeded
    const GF=(opts.geese||[]).map(t0=>flock(+t0,gr)).sort((a,b)=>a.t0-b.t0);
    const geeseV=t=>geeseAt(GF.find(f=>t>=f.t0&&t<f.t0+GDUR),t);
    geeseNear=t=>GF.find(f=>t>=f.t0-6&&t<f.t0+GDUR+6)||null;
    const A={tod:[],cov:[],rain:[],dark:[],wind:[],drift:[]},bolts=[],c={};
    for(const key of WK)c[key]=WX[nameAt(0)][key]; // start settled in the plan's first state
    for(let i=0;i<N;i++){const t=i*STEP,f=t/DUR,nm=nameAt(f);
      if(i>0)easeTo(c,WX[nm],STEP);
      A.tod.push(T0+f*TS);A.cov.push(c.cov);A.rain.push(c.rain);A.dark.push(c.dark);
      A.wind.push(windAt(t,c.dark));
      A.drift.push(i?A.drift[i-1]+A.wind[i-1]*STEP:0);
      if(S.lightning&&nm==='storm'&&c.rain>.8&&rnd()<STEP*.12)bolts.push(t);}
    const at=(a,t)=>{const x=t/STEP,i=Math.min(N-2,Math.floor(x)),u=x-i;return a[i]*(1-u)+a[i+1]*u;};
    const flashAt=t=>{let f=0;for(const b of bolts){if(t>=b)f=Math.max(f,Math.exp(-(t-b)*9));if(t>=b+.15)f=Math.max(f,.8*Math.exp(-(t-b-.15)*9));}return Math.min(1,f);};
    const b64=u8=>{let s='';for(let i=0;i<u8.length;i+=32768)s+=String.fromCharCode.apply(null,u8.subarray(i,i+32768));return btoa(s);};
    let px=null;
    function render(t,w,h){
      if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h;}
      gl.viewport(0,0,w,h);
      gl.uniform2f(U.uRes,w,h);gl.uniform1f(U.uTime,t%TP);gl.uniform1f(U.uTod,at(A.tod,t)%1);
      gl.uniform1f(U.uSeed,seedU());gl.uniform1f(U.uWind,at(A.wind,t));gl.uniform1f(U.uMoon,.03);
      gl.uniform1f(U.uPan,opts.pan||0);gl.uniform1f(U.uSpan,opts.worldAspect||0);
      gl.uniform4fv(U.uGeese,season==='autumn'?geeseV(t):[0,0,0,0]);
      gl.uniform1f(U.uSeason,S.id);gl.uniform1f(U.uDrift,at(A.drift,t)%DP);gl.uniform1fv(U.uCO,cloudOff(at(A.drift,t)));
      gl.uniform1f(U.uCov,at(A.cov,t));gl.uniform1f(U.uRain,at(A.rain,t));gl.uniform1f(U.uDark,at(A.dark,t));gl.uniform1f(U.uFlash,flashAt(t));
      gl.drawArrays(gl.TRIANGLES,0,3);
    }
    return {
      bolts,A,geese:GF,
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
        OFF=true;rand=prng(0x6A09E667^Math.imul(seed,0x85EBCA6B));M={};initAudio(oc);soundOn=true;aAcc=0;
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
}
}
