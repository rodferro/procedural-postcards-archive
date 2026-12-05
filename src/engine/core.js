// ---------- engine: WebGL, shared state and helpers ----------
// The page's scripts (src/engine/*.js and each src/biomes/*/biome.js) are concatenated into one function scope.
const cv=document.getElementById('c');
// shows a message in place of the scene and hides the control panel, which would do nothing
const fail=msg=>{const e=document.getElementById('err');e.textContent=msg;e.style.display='grid';document.getElementById('ui').style.display='none';};
const gl=cv.getContext('webgl2',{antialias:false,powerPreference:'low-power'});
if(!gl){fail("This postcard needs WebGL2, which this browser doesn't seem to offer.");return;}
const vs=`#version 300 es
void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(p*2.-1.,0,1);}`;
const U={}; // uniform locations: the engine's and the current biome's
let prog=null;
const ENGINE_UNIFORMS=['uRes','uTime','uTod','uSeed','uWind','uMoon','uCov','uRain','uDark','uFlash','uSeason','uDrift','uCO','uPan','uSpan','uLight'];
// Builds the program for the current biome B. Runs again when the biome changes and after a lost context is
// restored (mobile browsers drop it under memory pressure). The fragment shader is the engine prelude (noise, sky,
// precipitation), then the biome's GLSL, then the engine's main().
function setupGL(){
  const mk=(t,s)=>{const sh=gl.createShader(t);gl.shaderSource(sh,s);gl.compileShader(sh);
    if(gl.getShaderParameter(sh,gl.COMPILE_STATUS))return sh;console.error(gl.getShaderInfoLog(sh));return null;};
  const v=mk(gl.VERTEX_SHADER,vs),f=mk(gl.FRAGMENT_SHADER,['glsl-engine','glsl-'+B.id,'glsl-main'].map(id=>$(id).textContent).join('\n')),pr=gl.createProgram();
  if(v&&f){gl.attachShader(pr,v);gl.attachShader(pr,f);gl.linkProgram(pr);}
  if(!v||!f||!gl.getProgramParameter(pr,gl.LINK_STATUS)){
    if(gl.isContextLost())return false; // a restore event will follow
    if(v&&f)console.error(gl.getProgramInfoLog(pr));
    fail("This postcard's shader didn't compile on this device. The browser console has the details.");return false;}
  if(prog)gl.deleteProgram(prog);
  prog=pr;gl.useProgram(pr);
  gl.bindVertexArray(gl.createVertexArray());
  for(const k in U)delete U[k];
  for(const n of[...ENGINE_UNIFORMS,...B.uniformNames])U[n]=gl.getUniformLocation(pr,n);
  return true;
}
// Time and drift are sent wrapped so shader inputs stay small (see cyc/dcyc in the shader).
const TP=5780,DP=5780; // must match the shader constants
const CO=new Float32Array(10); // cloud drift per layer and octave, wrapped mod 289 in double precision
const cloudOff=d=>{for(let l=0;l<2;l++)for(let i=0;i<5;i++)CO[l*5+i]=(d*(.006+l*.004)*2*2.02**i)%289;return CO;};

const $=id=>document.getElementById(id);
// mulberry32: small seeded PRNG for everything the video export must reproduce
const prng=s=>()=>{s=s+0x6D2B79F5|0;let x=Math.imul(s^s>>>15,1|s);x=x+Math.imul(x^x>>>7,61|x)^x;return((x^x>>>14)>>>0)/4294967296;};
const ui=$('ui'),todIn=$('tod'),todOut=$('todOut'),lenIn=$('len'),lenOut=$('lenOut'),liveBtn=$('liveBtn');
let seed, tod=.70, dayCount=12, live=false;
let lightOn=1; // lighting pass (uLight), on by default: window.__lighting(false), opts.lighting false in exports
// reduced motion: time stays frozen unless the user scrubs it (or picks Real clock), no lightning, steady wind
let reduce=false;{const mq=matchMedia('(prefers-reduced-motion: reduce)');reduce=mq.matches;mq.addEventListener?.('change',e=>{reduce=e.matches;});}
const pad=n=>String(n).padStart(2,'0');
const fmt=t=>{const m=Math.floor(t*1440)%1440;return pad(Math.floor(m/60))+':'+pad(m%60);};
const sstep=(a,b,x)=>{x=Math.min(1,Math.max(0,(x-a)/(b-a)));return x*x*(3-2*x);};

// Biomes register themselves here (BIOMES.lake = descriptor); see src/biomes/lake/biome.js for the fields.
// The default biome gets no token in the URL hash and is what exports use without opts.biome.
const BIOMES={},DEFAULT_BIOME='lake';
