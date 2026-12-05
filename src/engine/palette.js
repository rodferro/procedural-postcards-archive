// ---------- engine: experimental curated palettes (off by default) ----------
// The final pass normally quantizes each channel to 13 levels. With a palette on, it maps each pixel to the palette
// instead (see palMap in main.glsl). Palettes are per biome and season in PALETTES (palettes.js): 'fixed' is one
// palette for the whole day, 'tod' a palette per key time of day, interpolated between them in OKLab. Each key's
// colors are matched to the next key's (least total distance) so every color glides to its nearest counterpart.
// Modes for setPalette (window.__palette live, opts.palette in exports): off, fixed, tod, fixed-flat, tod-flat
// (nearest color, no dither), raw (unquantized).
// sunset glow peaks near .748 (sunrise .252); twilight is the blue hour, used before dawn and after dusk
// full daylight from about .30 to .69 (the engine's dayAmt), so the day palette holds there
const PAL_KEYS=[[.14,'night'],[.218,'twilight'],[.252,'dawn'],[.30,'day'],[.69,'day'],[.715,'golden'],[.748,'dusk'],[.782,'twilight'],[.86,'night']];
const srgbLin=c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4;
const linSrgb=c=>c<=.0031308?12.92*c:1.055*c**(1/2.4)-.055;
function toLab(rgb){
  const [r,g,b]=rgb.map(srgbLin);
  const l=Math.cbrt(.4122214708*r+.5363325363*g+.0514459929*b),m=Math.cbrt(.2119034982*r+.6806995451*g+.1073969566*b),
    s=Math.cbrt(.0883024619*r+.2817188376*g+.6299787005*b);
  return [.2104542553*l+.7936177850*m-.0040720468*s,1.9779984951*l-2.4285922050*m+.4505937099*s,.0259040371*l+.7827717662*m-.8086757660*s];
}
function fromLab([L,a,b]){
  const l=(L+.3963377774*a+.2158037573*b)**3,m=(L-.1055613458*a-.0638541728*b)**3,s=(L-.0894841775*a-1.2914855480*b)**3;
  return [4.0767416621*l-3.3077115913*m+.2309699292*s,-1.2684380046*l+2.6097574011*m-.3413193965*s,-.0041960863*l-.7034186147*m+1.7076147010*s]
    .map(c=>Math.min(1,Math.max(0,linSrgb(Math.max(0,c)))));
}
const hexRGB=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)/255);
// least-cost assignment (Hungarian method, O(n^3)): returns p with row i matched to column p[i]
function assign(cost){
  const n=cost.length,u=new Array(n+1).fill(0),v=new Array(n+1).fill(0),p=new Array(n+1).fill(0),way=new Array(n+1).fill(0);
  for(let i=1;i<=n;i++){
    p[0]=i;let j0=0;const minv=new Array(n+1).fill(Infinity),used=new Array(n+1).fill(false);
    do{used[j0]=true;const i0=p[j0];let d=Infinity,j1=0;
      for(let j=1;j<=n;j++)if(!used[j]){const c=cost[i0-1][j-1]-u[i0]-v[j];if(c<minv[j]){minv[j]=c;way[j]=j0;}if(minv[j]<d){d=minv[j];j1=j;}}
      for(let j=0;j<=n;j++)if(used[j]){u[p[j]]+=d;v[j]-=d;}else minv[j]-=d;
      j0=j1;}while(p[j0]!==0);
    do{const j1=way[j0];p[j0]=p[j1];j0=j1;}while(j0);
  }
  const r=new Array(n);for(let j=1;j<=n;j++)r[p[j]-1]=j-1;return r;
}
let palMode=0,palKind='fixed';
const palCache={},palLab=new Float32Array(96),palRGB=new Float32Array(96);
function setPalette(m='off'){
  const [k,f]=String(m).split('-');
  if(!['off','fixed','tod','raw'].includes(k))throw new Error('palette: off, fixed, tod, fixed-flat, tod-flat or raw');
  palKind=k;palMode=k==='off'?0:k==='raw'?3:f==='flat'?2:1;
}
window.__palette=setPalette;
function palData(){
  const key=B.id+'-'+season;
  if(palCache[key]!==undefined)return palCache[key];
  const P=PALETTES[key];if(!P)return palCache[key]=null;
  const lab=list=>list.map(h=>toLab(hexRGB(h)));
  const keys=PAL_KEYS.map(([t,n])=>[t,lab(P.tod[n])]);
  const perm=keys.map(([,a],i)=>{const b=keys[(i+1)%keys.length][1];
    return assign(a.map(x=>b.map(y=>(x[0]-y[0])**2+(x[1]-y[1])**2+(x[2]-y[2])**2)));});
  return palCache[key]={fixed:lab(P.fixed),keys,perm};
}
// the palette at time of day t: between two keys, each color moves toward its match in the next key
function todPal(P,t){
  const K=P.keys,n=K.length;let k=n-1;
  for(let i=0;i<n;i++)if(t>=K[i][0])k=i;
  const a=K[k],b=K[(k+1)%n],span=(b[0]-a[0]+1)%1||1,u=sstep(0,1,((t-a[0]+1)%1)/span),pm=P.perm[k];
  return a[1].map((c,i)=>{const d=b[1][pm[i]];return [c[0]+(d[0]-c[0])*u,c[1]+(d[1]-c[1])*u,c[2]+(d[2]-c[2])*u];});
}
// called before each draw; off, it only sends uPalette 0 (the shader's default)
function palUniforms(t){
  gl.uniform1f(U.uPalette,palMode);
  if(palMode!==1&&palMode!==2)return;
  const P=palData();if(!P){gl.uniform1f(U.uPalette,0);return;}
  const cols=palKind==='tod'?todPal(P,t):P.fixed;
  cols.forEach((c,i)=>{palLab.set(c,i*3);palRGB.set(fromLab(c),i*3);});
  gl.uniform1f(U.uPalN,cols.length);gl.uniform3fv(U.uPalLab,palLab);gl.uniform3fv(U.uPalRGB,palRGB);
}
