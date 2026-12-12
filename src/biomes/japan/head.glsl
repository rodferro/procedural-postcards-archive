// Japanese garden biome. Seasons: uSeason 0 spring, 1 autumn (momiji), 2 summer, 3 winter.
// Layout: far, a snow-capped volcanic cone, hills with a pagoda (left) and a torii on the far bank (right), all in
// world() and reflected; middle, the pond with the red arched bridge and a stone lantern on a rock, which reflect
// about their own waterlines; near, the bank with a gravel path, a string of paper lanterns and two framing cherry
// trees. The pond's far bank is the horizon hy.
float fsJ;          // foreground scale, like the lake's fs
float dawnH;        // dawn haze strength, 0..1
vec3 hazeC;         // the pastel haze color
float BX, BW, BA, BY; // bridge: center x, half span, arch height, waterline (screen space)
float RX, RY;       // stone lantern: x and the waterline of its rock
float SEGW, YTOP;   // paper lantern string: span between posts, height of the post tops
float yoz;          // yozakura: how much the lit lanterns warm the blossoms at night
float cK;           // set by cherry(): how far inside the canopy outline the last hit was (-1 for trunk and branches)
bool AUT;           // autumn: maples for the cherries, falling leaves, valley mist, a large full moon
bool SUM;           // summer: trees in leaf, lotus on the pond, heat haze, no snow on the massif, fireflies
bool WNT;           // winter: snow on everything, bare trees, camellias, a partly frozen pond, snowfall

// ---- lanterns: lit one by one from just before sunset, in the order of their numbers i, and put out one by one
// after dawn. Numbers: 0 the stone lantern, 1-2 the bridge's end-post lanterns, 3-4 those by the torii, 5 on the
// paper lanterns from left to right.
const vec3 LAMP=vec3(1.,.66,.36); // warm lantern light
float lampOn(float i){return uTod>.5?smoothstep(.742+i*.0032,.746+i*.0032,uTod):1.-smoothstep(.235+i*.0016,.239+i*.0016,uTod);}
float flick(float i){return .84+.16*n1(cyc(2.3,289.)+i*13.7);} // a gentle flicker, different for each lantern
float glow(vec2 q,vec2 c,float k){return exp(-length(q-c)*k);}

float pagX(){return span*(aspect<1.?.33:.355);} // the pagoda's hill, world x
float hillJ(float x){return hy+.022+.045*fbm1(x*3.+11.)+.07*exp(-pow((x-pagX())/.09,2.));} // far hills, world x
// a generic volcanic massif (not any real peak): a lopsided main cone with a notched crater rim, steep on the left
// and long on the right, a lower older summit on its left shoulder and a bump on the right flank
float cone(float x){
  float vx=span*.62;
  float s=(x-vx)/.5; s*=s<0.?1.25:.8;
  float h=hy+.03+.26*pow(max(0.,1.-abs(s)),1.9);
  float s2=(x-vx+.2)/.2;
  h=max(h,hy+.03+.17*pow(max(0.,1.-abs(s2)),1.4)); // the older summit
  h+=.02*exp(-pow((x-vx-.19)/.05,2.));
  h=min(h,hy+.255-.012*exp(-pow((x-vx-.01)/.014,2.)));
  return h+.008*(fbm1(x*18.)-.5);
}
float shoreJ(float x){return .105+.015*fbm1(x*6.+2.);} // top of the near bank

// five-story pagoda, p relative to the center of its base. Returns 0 none, 1 roof, 2 wall, 3 trim along the eave,
// 4 stone base, 5 spire, 6 window, 7 shadow under the eaves. Each story is a short wall band (about 65% of its eave
// width) under a deep roof that reaches up to the next wall, so only small notches of sky show at the eave tips;
// each story is narrower and a little lower than the one below. A stone platform under it, a bronze spire on top.
const float PB=.008; // height of the stone platform
float pagH(float i){return .026-.0015*i;}                  // story height
float pagY(float i){return PB+.026*i-.00075*i*(i-1.);}      // story bottom (sum of the heights below)
float pagoda(vec2 p){
  float ax=abs(p.x);
  if(p.y<0.||ax>.04||p.y>.18) return 0.;
  if(p.y<PB) return ax<(p.y<PB*.5?.031:.027)?4.:0.;
  float top=pagY(5.);
  if(p.y<top){
    float i=min(floor((p.y-PB)/.026),4.);
    if(p.y<pagY(i)) i-=1.;                                 // stories shrink, so step back when below this one
    float h=pagH(i),ly=p.y-pagY(i);
    float rw=.035-.0035*i,bw=rw*.65,u=ax/rw;                 // eave and wall half widths
    // roof: flat out to the wall above, then sloping down to the eave, whose underside curls up into a tip
    float yb=h*(.42+.3*pow(max(u-.75,0.)/.25,2.));
    float yt=max(h*(1.-.42*smoothstep(.6,1.,u)),h*(.62+.28*smoothstep(.82,1.,u)));
    if(u<1.06&&ly>=yb+1./H&&ly<=yt) return 1.;
    if(u<1.03&&ly>=yb&&ly<yb+1./H) return 3.;             // light trim along the eave's edge
    if(ax<bw&&ly<yb){
      if(i==1.&&ax<.0035) return 6.;                       // one window
      if(ly>=yb-1.3/H) return 7.;                          // shadow under the eaves
      return 2.;
    }
    return 0.;
  }
  float ys=p.y-top; // spire: a short dark bronze mast with three ring nubs and a tiny finial
  if(ys<.003) return ax<.005?5.:0.;
  float rn=min(min(abs(ys-.011),abs(ys-.019)),abs(ys-.027)); // ring nubs, at least a pixel tall
  if(ys<.038) return ax<.001+.4/H||(rn<max(.0011,.5/H)&&ax<max(.003,1.5/H))?5.:0.;
  return length(vec2(ax,ys-.04))<max(.002,.9/H)?5.:0.;
}
// torii, p relative to the center of its base, s its height scale; returns 0 none, 1 vermilion, 2 black
float torii(vec2 p,float s){
  p/=s;
  if(p.y<0.||p.y>.075||abs(p.x)>.036) return 0.;
  float k=.058+.006*pow(p.x/.032,2.); // the top beam's ends lift
  if(abs(p.x)<.033&&p.y>k&&p.y<k+.008) return p.y>k+.005?2.:1.;
  if(abs(p.x)<.027&&p.y>.045&&p.y<.05) return 1.;
  if(abs(p.x)<.0018&&p.y>.05&&p.y<k) return 1.;
  if(abs(abs(p.x)-.018+p.y*.03)<.0022&&p.y<k) return 1.; // pillars, leaning in a little
  return 0.;
}

void biomeSetup(){
  AUT=uSeason>.5&&uSeason<1.5;
  SUM=uSeason>1.5&&uSeason<2.5;
  WNT=uSeason>2.5;
  hy=aspect<1.?.50:.44;
  fsJ=clamp(aspect/1.6,.5,1.);
}
// spring: a pastel lavender-pink horizon and softer, slightly warm light. Autumn: a clear deep blue over an amber
// horizon, and light that turns golden through the afternoon and richer at sunset
void biomeLight(){
  if(WNT){ // winter: a cooler, greyer horizon and bluish light, like the lake's; a pale, cold dawn and a muted gold sunset
    skyH=mix(skyH,vec3(dot(skyH,vec3(.33)))*vec3(.92,.97,1.08),.35);
    L*=vec3(.96,.98,1.04);
    float cl=1.-.7*uCov;
    if(uTod<.5){
      skyH=mix(skyH,vec3(.74,.80,.94)*(.55+.45*dayAmt),.72*twi*cl);
      skyZ=mix(skyZ,skyZ*vec3(.88,.96,1.12),.5*twi);
      L=mix(L,vec3(.88,.93,1.06)*max(L.g,.5),.5*twi);
    }else{
      skyH=mix(skyH,vec3(.95,.76,.54)*(.6+.4*dayAmt),.35*twi*cl);
      L=mix(L,vec3(1.04,.84,.64),.22*twi);
    }
    return;
  }
  if(SUM){ // summer: a pale, hazy horizon and strong light by day; a cool, pale dawn and a golden sunset (the higurashi hour)
    skyH=mix(skyH,vec3(.86,.90,.92)*(.25+.75*dayAmt),.32*dayAmt);
    skyZ=mix(skyZ,skyZ*vec3(.95,1.,1.02)+.02,.5*dayAmt);
    L*=vec3(1.03,1.01,.96);
    float cl=1.-.7*uCov;
    if(uTod<.5){ // dawn: pearl and lilac-blue instead of the engine's orange
      skyH=mix(skyH,vec3(.82,.84,.94)*(.55+.45*dayAmt),.55*twi*cl);
      skyZ=mix(skyZ,skyZ*vec3(.92,.98,1.08),.4*twi);
      L=mix(L,vec3(.92,.94,1.02)*max(L.g,.5),.35*twi);
    }else{ // sunset: deep gold
      skyH=mix(skyH,vec3(1.,.64,.30)*(.6+.4*dayAmt),.5*twi*cl);
      skyZ=mix(skyZ,skyZ*vec3(1.08,.95,.82)+vec3(.04,.02,0.),.3*twi*cl);
      L=mix(L,vec3(1.14,.76,.42),.3*twi);
    }
    return;
  }
  if(AUT){
    float aft=smoothstep(.5,.68,uTod)*(1.-smoothstep(.76,.79,uTod));
    skyH=mix(skyH,vec3(.98,.82,.60)*(.25+.75*dayAmt),.2*dayAmt+.18*twi);
    skyZ=mix(skyZ,skyZ*vec3(.92,.98,1.05),.6*dayAmt);
    L*=vec3(1.04,.99,.92);
    skyH=mix(skyH,vec3(1.,.78,.52)*(.3+.7*dayAmt),aft*dayAmt*.25*(1.-.8*uCov));
    L=mix(L,L*vec3(1.14,.88,.62),aft*dayAmt*.6*(1.-.8*uCov));
    L=mix(L,vec3(1.12,.70,.44),twi*.22);
    skyH=mix(skyH,vec3(1.,.66,.34)*(.55+.45*dayAmt),.45*twi*(1.-.7*uCov)); // a golden, not mauve, horizon at sunset
    skyZ=mix(skyZ,skyZ*vec3(1.1,.95,.8)+vec3(.04,.02,0.),.3*twi*(1.-.7*uCov));
    return;
  }
  skyH=mix(skyH,vec3(.95,.82,.88)*(.25+.75*dayAmt),.28*dayAmt+.12*twi);
  skyZ=mix(skyZ,skyZ*vec3(1.03,.97,1.03)+.025,.6*dayAmt);
  L*=vec3(1.02,.98,1.);
}
// autumn's full moon (tsukimi), larger than the engine's and always full: amber near the horizon, pale when high, with
// faint maria and a soft halo. Drawn over sky(), so cloudM, the engine's cloud mask, puts the clouds back in front.
const float MR=.046;
float cloudM(vec2 q){
  float m=0.;
  for(int k=0;k<2;k++){
    float fk=float(k);
    float base=hy+.38+fk*.2+(fbm1(q.x*3.1+fk*31.)-.5)*.2;
    float band=smoothstep(base-.12,base,q.y)*(1.-smoothstep(base+.08,base+.22,q.y));
    if(band<=0.) continue;
    vec2 cp=vec2(q.x*(2.2-fk*.8)+fk*9.,q.y*(9.-fk*3.));
    float th=.4-uCov*.24;
    m=max(m,smoothstep(th,th+.05,fbm2c(cp,k)*band)*(.75+.15*fk));
  }
  return max(m,smoothstep(.55,1.,uCov)*smoothstep(hy,hy+.4,q.y)*.8);
}
vec3 bigMoon(vec2 q,vec3 c){
  vec2 dm=q-moonP;float d=length(dm);
  if(d>MR*3.5||moonUp<-.1) return c;
  float vis=(1.-.75*dayAmt)*smoothstep(-.1,.05,moonUp)*(1.-.65*cloudM(q)); // clouds veil it, lit from behind
  if(vis<=0.) return c;
  vec3 mc=mix(vec3(1.,.72,.44),vec3(1.,.98,.90),smoothstep(.02,.3,moonUp));
  if(d<MR){
    vec2 u=dm/MR;
    float ma=.55*n2(u*3.+vec2(3.,7.))+.45*n2(u*7.+vec2(11.,2.));
    mc*=(ma>.6?.88:1.)*(1.-.08*dot(u,u));
    return mix(c,mc,vis);
  }
  return c+mc*exp(-(d-MR)*26.)*.16*vis*night;
}
