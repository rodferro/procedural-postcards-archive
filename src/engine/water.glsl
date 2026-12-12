// ---- planar water: for a pixel below a waterline wl, waterWaves() sets the wave state and returns the mirrored
// position to sample the biome's world at; waterShade() mixes that reflection with the water color and adds ripple
// highlights and the sun/moon glitter path; waterRain() adds rain rings.
float wDepth, wZf, wWav; // the current water pixel: depth below the waterline, perspective scale, wave height 0..1
vec2 waterWaves(vec2 q,float wl){
  wDepth=wl-q.y;
  wZf=1./(wDepth+.025);
  float wx=q.x*4.*wZf*.12,wy=wZf*.9;
  float w1=n2(vec2(wx+dcyc(.05,289.),wy-cyc(.35,289.)));
  float w2=n2(vec2(wx*2.3+dcyc(.115,289.)+4.,wy*2.3-cyc(.605,289.))); // the old n2(wp*2.3+vec2(4.,uTime*.2))
  wWav=w1*.65+w2*.35;
  float disp=(wWav-.5)*(.006+wDepth*.05)*(.6+.6*uWind)*(1.+uRain*1.5);
  return vec2(q.x+disp,2.*wl-q.y+(wWav-.5)*wDepth*.04);
}
// r: the reflected color, wb: the water's own color
vec3 waterShade(vec3 r,vec3 wb,vec2 q){
  float ra=mix(.82,.5,smoothstep(0.,.3,wDepth));
  vec3 col=mix(wb,r*.9,ra);
  // ripple highlights
  float hl=step(.7,wWav)*smoothstep(.0,.02,wDepth);
  col+=hl*mix(vec3(.04,.05,.08),vec3(.12,.14,.16),dayAmt);
  // glitter path under sun / moon
  float g=n2(vec2(q.x*70.,wZf*14.-cyc(1.5,289.)));
  float sw=.02+wDepth*.35;
  float sg=exp(-pow((q.x+uPan-sunP.x)/sw,2.))*step(.8,g)*smoothstep(-.05,.15,sunUp)*(1.-.75*dayAmt)*(1.-uCov);
  col+=sg*mix(vec3(1.,.6,.3),vec3(1.,.95,.8),dayAmt)*.8;
  float mg=exp(-pow((q.x+uPan-moonP.x)/(sw*.7),2.))*step(.84,g)*smoothstep(0.,.15,moonUp)*night*(1.-uCov)*step(.04,abs(uMoon-.5));
  col+=mg*vec3(.6,.65,.75);
  return col;
}
// rain rings on the water plane
vec3 waterRain(vec3 col,vec2 q){
  vec2 P=vec2((q.x-aspect*.5)*wZf,wZf)*5.;
  vec2 ci=floor(P);
  float rh=hash21(ci+uSeed);
  if(rh<uRain*.8){
    vec2 f=fract(P)-.5-(vec2(hash21(ci+3.1),hash21(ci+7.7))-.5)*.4;
    float tt=fract(cyc(.9,1.)+rh*13.);
    float ring=smoothstep(.07,.0,abs(length(f)-tt*.42))*(1.-tt);
    col+=ring*mix(vec3(.12,.14,.18),vec3(.35,.38,.42),dayAmt)*smoothstep(.015,.08,wDepth);
  }
  return col;
}
// an ice sheet from the near bank outwards, ending edge below the waterline: pale blue-white plates with cracks and a
// faint reflection r (the lake's and the garden's winters)
vec3 waterIce(vec3 col,vec3 r,vec2 q,float edge){
  float ice=smoothstep(edge-.004,edge+.004,wDepth);
  vec3 ic=mix(vec3(.58,.68,.8),vec3(.78,.85,.93),step(.5,n2(vec2(q.x*9.,wZf*3.))));
  if(fbm2(vec2(q.x*14.,wZf*2.))>.64) ic=vec3(.88,.92,.98);
  if(abs(n2(vec2(q.x*26.,wZf*5.))-.5)<.025) ic*=.78;
  ic=mix(ic,r,.15)*L;
  return mix(col,ic,ice);
}
