// ---------- engine: biome and season, seed, controls ----------
let B=BIOMES.lake; // the current biome
let glOK=setupGL();
cv.addEventListener('webglcontextlost',e=>{e.preventDefault();glOK=false;});
cv.addEventListener('webglcontextrestored',()=>{glOK=setupGL();resize();});
let season=B.defaultSeason,S=B.seasons[season],drift=0;
const writeHash=()=>{try{history.replaceState(null,'','#seed'+seed+(season===B.defaultSeason?'':'-'+season));}catch(e){}};
const wxName=k=>S.names[k]||WX[k].label;
const updLabel=()=>{$('seedLabel').textContent=S.label+' · seed '+seed+' · '+wxName(wMode==='auto'?wState:wMode);};
function setSeason(name){
  season=B.seasons[name]?name:B.defaultSeason;S=B.seasons[season];$('season').value=season;
  wxSel.querySelector('[value=rain]').textContent=wxName('rain');
  wxSel.querySelector('[value=storm]').textContent=wxName('storm');
  updLabel();writeHash();
}
wxSel.addEventListener('change',()=>{wMode=wxSel.value;updLabel();});
function setSeed(s){seed=s;updLabel();writeHash();}
const randomSeed=()=>Math.floor(Math.random()*9000)+1000;
// #seed1187, #seed1187-autumn or #seed1187-winter; also follows hash edits in the address bar
const fromHash=()=>{const m=/seed(\d+)/.exec(location.hash),sm=/(autumn|winter)/.exec(location.hash);
  seed=m?+m[1]:randomSeed();setSeason(sm?sm[1]:B.defaultSeason);};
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

buildMixer();
