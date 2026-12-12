// ---------- engine: weather ----------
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
// the targets for a state in the current season: a season's wx can replace any of them (e.g. gentler showers)
const wxT=k=>S.wx?.[k]||WX[k];
const seedU=()=>(seed%997)*.731;
// a season's next(tod) can replace the odds by time of day (e.g. the garden's late-afternoon summer storms)
const pick=s=>{let r=Math.random();for(const[n,p]of(S.next?.(tod)||NEXT)[s]){if((r-=p)<=0)return n;}return s;};
const wxSel=$('wx');
function stepWeather(dt,dayLenSec){
  if(wMode==='auto'){wLeft-=dt;if(wLeft<=0){wState=pick(wState);wLeft=Math.max(40,(.06+Math.random()*.12)*dayLenSec);updLabel();}}
  easeTo(cur,wxT(wMode==='auto'?wState:wMode),dt);
  flash*=Math.exp(-dt*9);
  if(!reduce&&S.lightning&&(wMode==='auto'?wState:wMode)==='storm'&&cur.rain>.8&&Math.random()<dt*.12){
    flash=1;onBolt();if(Math.random()<.6)setTimeout(()=>{flash=Math.max(flash,.8);},90+Math.random()*120);}
}
window.__wx=m=>{wMode=m;if(!wxSel.querySelector(`[value="${m}"]`))wxSel.add(new Option(wxName(m),m)); // e.g. flurries
  wxSel.value=m;if(WX[m])for(const key of WK)cur[key]=wxT(m)[key];updLabel();};
let windPin=null;
window.__wind=v=>{windPin=v==null?null:+v;}; // pin the wind (debug and screenshots); __wind() releases it
