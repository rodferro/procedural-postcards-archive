// ---- lighting pass (uLight 1; with 0 nothing here changes a pixel): rim light on silhouettes, slightly deeper shadows
// at low sun, god rays and dust motes. lightSetup() runs from main(); biomes add rims where they draw silhouettes
// (rimD) and finish biomeScene() with lightPass(). Everything keys off LS, which is 0 with the sun high, below the
// horizon, in overcast or rain, so phones skip all of it most of the day.
float LS;    // low-sun strength: peaks in the morning and at golden hour, 0 with the light off
float rimK;  // > 0 when there is rim light to draw (sun, or a faint moon at night)
vec3 rimC;   // rim light added to dark surfaces, strength included
vec3 rimHi; float rimM,rimT; // bright surfaces (blossoms, snow) can't get brighter: from brightness rimT up they are
                        // tinted toward rimHi, by up to rimM
vec2 rimSrc; // where the rim light comes from, world coordinates (like sunP)
void lightSetup(){
  LS=0.;rimK=0.;
  if(uLight<.5) return;
  float clr=(1.-smoothstep(.45,.9,uCov))*(1.-uRain);
  LS=smoothstep(-.04,.05,sunUp)*(1.-smoothstep(.4,.85,sunUp))*clr;
  // the moon (full at uMoon 0 or 1): a faint cool rim on clear nights
  float ML=smoothstep(0.,.15,moonUp)*night*(1.-smoothstep(.3,.7,uCov))*(1.-uRain)*(.3+.7*abs(uMoon-.5)*2.);
  if(LS>.001){vec3 w=mix(vec3(1.,.62,.32),vec3(1.,.86,.62),smoothstep(.1,.45,sunUp));
    rimC=w*LS*.42;rimHi=mix(w,vec3(1.),.45);rimM=.6*LS;rimT=.4;rimSrc=sunP;rimK=LS;}
  else if(ML>.001){rimC=vec3(.45,.55,.8)*ML*.22;rimHi=vec3(.66,.72,.92);rimM=.4*ML;rimT=.12;rimSrc=moonP;rimK=ML;}
}
// one canvas pixel from world position w toward the rim light: a silhouette pixel whose neighbor there lies outside
// the shape is on its lit edge
vec2 rimD(vec2 w){return normalize(rimSrc-w+vec2(1e-5,0.))/H;}
// a lit edge pixel of color c, k its strength: light added to dark surfaces, a tint toward rimHi on bright ones
vec3 rimLit(vec3 c,float k){return mix(c+rimC*k,rimHi,min(rimM*k,.85)*smoothstep(rimT,rimT+.45,dot(c,vec3(.3,.59,.11))));}
// the end of biomeScene(): occ (0..1) how much shaft light reaches q past the biome's own occluders, med (0..1) how
// much mist or haze there is at q (the shafts show more in it), motes (0..1) the dust-mote density, bm the beams:
// x angular frequency (lower: fewer, wider beams), y and z the noise range of a beam's soft edge (higher y: fewer
// beams), w strength
vec3 lightPass(vec2 q,vec3 col,float occ,float med,float motes,vec4 bm){
  if(LS<=.001) return col;
  // deeper shadows: the darker half of the tones, a little, so the low light shapes the scene
  float lum=dot(col,vec3(.3,.59,.11));
  col*=1.-.22*LS*(1.-smoothstep(.08,.5,lum));
  // god rays: beams around the sun from a noise pattern on the circle (so no seam), drifting slowly, each shimmering
  vec2 d=vec2(q.x+uPan,q.y)-sunP;float r=length(d);
  vec2 dir=d/max(r,1e-4);
  float sh=smoothstep(bm.y,bm.z,n2(dir*bm.x+vec2(cyc(.004,289.),0.)));
  if(sh<=0.) return col;
  sh*=.7+.3*n2(dir*bm.x*2.1+vec2(7.,cyc(.05,289.)));
  // strongest falling into the scene; beams rising into open sky stay faint
  float s=sh*exp(-r*1.2)*smoothstep(.04,.25,r)*mix(1.,.35,smoothstep(0.,.25,dir.y))*LS*occ*(1.+med);
  vec3 rc=mix(vec3(1.,.66,.36),vec3(1.,.9,.7),smoothstep(.1,.45,sunUp));
  col+=rc*s*bm.w*(1.-.5*col); // (under a quantize level, ~.077, a beam vanishes)
  // dust motes or pollen: rare single-pixel specks drifting slowly through the beams, sparkling
  if(motes>0.&&s>.03){
    vec2 mp=q*vec2(42.,48.)+vec2(dcyc(.5,289.)+.3*sin(cyc(.21,TAU)+q.y*9.),cyc(.12,289.));
    vec2 ci=mod(floor(mp),289.);float h=hash21(ci+71.);
    if(h<.07*motes){
      vec2 o=(fract(mp)-.5-.6*(vec2(hash21(ci+3.),hash21(ci+9.))-.5))*H/vec2(42.,48.);
      if(max(abs(o.x),abs(o.y))<.5) col+=rc*(.4+.6*pow(.5+.5*sin(cyc(1.7,TAU)+h*300.),3.))*min(1.,s*5.)*.55;
    }
  }
  return col;
}
