#version 300 es
precision highp float;
uniform vec2 uRes;
uniform float uTime, uTod, uSeed, uWind, uMoon, uCov, uRain, uDark, uFlash, uSeason, uDrift; // uSeason: 0 summer, 1 autumn, 2 winter
uniform float uCO[10]; // cloud drift offset per layer and fbm octave, already wrapped mod 289 in JS
// Export-only framing (both 0 on the live page): uPan shifts the distant scenery left by that many screen heights,
// uSpan is the width of the world the sun and moon cross (0 = this frame's width). A portrait Short uses the 16:9
// episode's world (uSpan 16/9) and pans to the peak, so sky, sun and light match the episode.
uniform float uPan, uSpan;
// autumn geese: (progress 0..1 across the screen, height above the horizon, direction +1 = to the right, birds; 0 = none)
uniform vec4 uGeese;
out vec4 outColor;

float H, hy, aspect, span, dayAmt, twi, night;
bool WIN, AUT; // season, set from uSeason at the top of main()
vec2 sunP, moonP; float sunUp, moonUp; // sunP/moonP in world coordinates (screen x + uPan)
float lightSide, lightK; // which side is lit (+1 right), and how strongly (0 = evenly lit)
vec3 L, skyZ, skyH;

// uTime and uDrift arrive wrapped (JS sends t % TP and drift % DP) so noise, hash and sin() inputs stay small.
// cyc(k,per) is uTime*k reduced modulo per, with k nudged so a whole number of periods fits in TP, which makes
// the wrap seamless. Use per=TAU for sin(), 1 for fract(), 289 for n2 lattices and hashed cells (mod 289).
const float TAU=6.2831853, TP=5780., DP=5780.; // TP and DP must match the JS constants
float cyc(float k,float per){return per*fract(floor(k*TP/per+.5)*(uTime/TP));}
float dcyc(float k,float per){return per*fract(floor(k*DP/per+.5)*(uDrift/DP));}
float litF(bool lit){return lit?.5+.5*lightK:.5-.5*lightK;}

float hash11(float p){p=fract(p*.1031);p*=p+33.33;p*=p+p;return fract(p);}
float hash21(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
vec2 SO;
float n1(float x){x+=SO.x;float i=floor(x),f=x-i;float u=f*f*(3.-2.*f);return mix(hash11(mod(i,512.)),hash11(mod(i+1.,512.)),u);}
vec2 w289(vec2 v){return mod(v,289.);}
float n2(vec2 p){p+=SO;vec2 i=floor(p),f=p-i;vec2 u=f*f*(3.-2.*f);
  return mix(mix(hash21(w289(i)),hash21(w289(i+vec2(1,0))),u.x),mix(hash21(w289(i+vec2(0,1))),hash21(w289(i+vec2(1,1))),u.x),u.y);}
float fbm1(float x){float s=0.,a=.5;for(int i=0;i<5;i++){s+=a*n1(x);x*=2.03;a*=.5;}return s;}
float ridge1(float x){float s=0.,a=.55;for(int i=0;i<5;i++){float r=1.-abs(n1(x)*2.-1.);s+=a*r*r;x*=2.1;a*=.48;}return s;}
float fbm2(vec2 p){float s=0.,a=.5;for(int i=0;i<5;i++){s+=a*n2(p);p=p*2.02+vec2(1.7,9.2);a*=.5;}return s;}
// fbm2 of p + (drift,0) for cloud layer l: each octave's share of the drift comes pre-wrapped in uCO (n2 repeats every 289)
float fbm2c(vec2 p,int l){float s=0.,a=.5;for(int i=0;i<5;i++){s+=a*n2(p+vec2(uCO[l*5+i],0.));p=p*2.02+vec2(1.7,9.2);a*=.5;}return s;}

// tiered pine: returns 1 inside
float pine(vec2 q,vec2 b,float h,float w,float id,float swayAmt){
  float t=(q.y-b.y)/h; if(t<0.||t>1.) return 0.;
  float sway=sin(cyc(.9,TAU)+id*6.1)*swayAmt*uWind*t*t;
  float dx=q.x-b.x-sway;
  float ft=fract(t*4.+.15);
  float wd=w*(1.-t)*(.5+.5*(1.-ft));
  wd*=.85+.3*hash21(vec2(floor(q.y*H),id));
  return step(abs(dx),wd);
}

float farH(float x){return hy+.07+.30*ridge1(x*1.4+3.);}
float midH(float x){return hy+.035+.12*fbm1(x*2.6+40.);}
float shoreY(float x){return .05+.02*fbm1(x*7.+5.);} // top of the near bank

vec3 sky(vec2 q){
  float t=clamp((q.y-hy)/(1.-hy),0.,1.);
  vec3 c=mix(skyH,skyZ,pow(t,.7));
  // glow around sun
  float ds=length((q-sunP)*vec2(1.,1.6));
  vec3 warm=mix(vec3(1.,.55,.25),vec3(1.,.92,.75),dayAmt);
  c+=(1.-uCov*.85)*(warm*exp(-ds*5.)*.35*smoothstep(-.2,.05,sunUp)*(1.-.6*dayAmt)+warm*exp(-ds*18.)*.25*smoothstep(-.05,.05,sunUp));
  // stars
  if(night>0.){
    vec2 cell=floor(q*H);
    float h=hash21(cell+17.);
    if(h>.993){float tw=.6+.4*sin(cyc(1.5+h*3.,TAU)+h*50.);c+=vec3(.9,.92,1.)*night*(1.-uCov)*tw*smoothstep(hy+.05,hy+.25,q.y)*(h>.998?1.:.5);}
  }
  // sun disc
  if(length(q-sunP)<.032) c=mix(c,mix(vec3(1.,.6,.3),vec3(1.,.97,.85),dayAmt),smoothstep(-.06,.0,sunUp)*(1.-uCov*.9));
  // moon with phase
  float r=.024; vec2 dm=q-moonP;
  if(length(dm)<r){
    float off=(uMoon-.5)*4.*r;
    float lit=length(dm-vec2(off,0.))>r||abs(uMoon-.5)>.49?1.:0.;
    if(abs(uMoon-.5)<.02) lit=0.;
    vec3 mc=mix(c*1.2+.03,vec3(.93,.93,.85),lit*smoothstep(-.1,.05,moonUp));
    c=mix(c,mc,(1.-.7*dayAmt)*(1.-uCov*.9));
  }
  // clouds: two drifting layers
  for(int k=0;k<2;k++){
    float fk=float(k);
    float base=hy+.38+fk*.2+(fbm1(q.x*3.1+fk*31.)-.5)*.2;
    float band=smoothstep(base-.12,base,q.y)*(1.-smoothstep(base+.08,base+.22,q.y));
    if(band<=0.) continue; // most pixels: skips two fbm2 per layer
    vec2 cp=vec2(q.x*(2.2-fk*.8)+fk*9.,q.y*(9.-fk*3.)); // + drift*(.006+fk*.004)*2 via uCO
    float d=fbm2c(cp,k)*band;
    float th=.4-uCov*.24;float m=smoothstep(th,th+.05,d);
    if(m>0.){
      float top=fbm2c(cp+vec2(0.,.35),k)*band;
      vec3 day=mix(vec3(.78,.82,.9),vec3(1.),step(top,d-.02));
      vec3 cc=mix(vec3(.10,.11,.19),day,dayAmt);
      cc=mix(cc,vec3(1.,.62,.45)*.95,twi*.65*(1.-step(top,d-.02)*.4));
      cc=cc*(1.-uDark*.55)+uFlash*.45;c=mix(c,cc,m*(.75+.15*fk));
    }
  }
  // overcast blanket
  vec3 oc=mix(vec3(.07,.08,.11),vec3(.52,.55,.6),dayAmt)*(1.-uDark*.45)+uFlash*.5;
  c=mix(c,oc,smoothstep(.55,1.,uCov)*smoothstep(hy,hy+.4,q.y)*.8);
  return c;
}

vec3 world(vec2 q,bool refl){
  float sx=q.x; q.x+=uPan; // world coordinates from here on; birds stay in screen space (sx)
  // terrain first; the sky is only computed where neither the hills nor the far range cover it
  vec3 c;
  float fh=farH(q.x),mh=midH(q.x);
  if(q.y<mh){
    float g=fbm2(q*vec2(40.,60.));
    vec3 hill=mix(vec3(.14,.24,.22),vec3(.19,.30,.25),step(.5,g));
    if(WIN&&g>.33) hill=mix(vec3(.74,.79,.88),vec3(.86,.9,.97),step(.5,g));
    if(AUT){ // patchwork of evergreen, red, orange and gold, picked per coarse patch
      float pt=n2(q*vec2(9.,15.)+vec2(31.,7.));
      vec2 sh=pt<.32?vec2(0.):pt<.5?vec2(1.,0.):pt<.7?vec2(2.,0.):vec2(3.,0.);
      vec3 a=sh.x<.5?vec3(.13,.22,.17):sh.x<1.5?vec3(.50,.18,.10):sh.x<2.5?vec3(.60,.33,.10):vec3(.60,.49,.16);
      vec3 b=sh.x<.5?vec3(.18,.28,.21):sh.x<1.5?vec3(.63,.26,.12):sh.x<2.5?vec3(.75,.45,.14):vec3(.75,.61,.22);
      hill=mix(a,b,step(.5,g));
    }
    c=mix(hill*L,skyH,.22+uDark*.3);
  }else if(q.y<fh){
    float lf=litF(farH(q.x+lightSide*.035)<q.y+.022);
    vec3 rock=mix(vec3(.30,.34,.46),vec3(.42,.46,.58),lf);
    float snowL=hy+(WIN?.12:AUT?.21:.26)+.03*n1(q.x*9.); // autumn: first snow on the peaks
    if(q.y>snowL) rock=mix(vec3(.70,.76,.88),vec3(.95,.96,1.),lf);
    rock*=L;
    c=mix(rock,skyH,.3+uDark*.45);
  }else c=sky(q);
  // two rows of shoreline pines (the tallest reaches hy+.103)
  if(q.y<hy+.11) for(int row=0;row<2;row++){
    float fr=float(row);
    float w=fr<.5?.016:.022;
    float cell=floor(q.x/w);
    for(int o=-1;o<=1;o++){
      float ci=cell+float(o);
      float dens=n1(ci*.13+fr*20.);
      if(dens<.38) continue;
      float hh=hash21(vec2(ci,fr+1.));
      float cx=(ci+.5+(hh-.5)*.6)*w;
      float th=(fr<.5?.03:.04)+(fr<.5?.04:.065)*hash21(vec2(ci,fr+5.))*smoothstep(.38,.7,dens);
      float m=pine(q,vec2(cx,hy-.002),th,th*.32,ci+fr*99.,.0025);
      if(m>0.){
        float lf=litF((q.x-cx)*lightSide>0.);
        vec3 tc=fr<.5?vec3(.10,.20,.17):vec3(.07,.15,.11);
        tc*=mix(1.,1.35,lf);
        if(WIN){float ft=fract((q.y-hy+.002)/th*4.+.15);if(ft<.32&&hash21(floor(q*H)+ci)>.2)tc=mix(vec3(.7,.76,.88),vec3(.9,.93,1.),lf);}
        // autumn: about a third are golden larches, with sparser needles that let the background through
        if(AUT&&hash21(vec2(ci,fr+9.))<.35){
          if(hash21(floor(q*H)+ci*.37)<.2) continue;
          tc=mix(vec3(.52,.38,.10),vec3(.80,.62,.18),lf);
        }
        c=mix(tc*L,skyH,fr<.5?.2:.08);
      }
    }
  }
  // birds
  if(!refl && dayAmt>.2 && uRain<.3){
    for(int i=0;i<4;i++){
      if(WIN&&i>1) break;
      float fi=float(i);
      float bx=fract(cyc(.006,1.)+fi*.27+uSeed*.1)*(aspect+.4)-.2;
      float by=hy+.42+.08*hash11(fi+uSeed)+.01*sin(cyc(.5,TAU)+fi);
      float dx=sx-bx;
      if(abs(dx)<.011){
        float flap=sin(cyc(7.,TAU)+fi*2.);
        float yl=by+abs(dx)*(.25+.9*flap);
        if(abs(q.y-yl)<.75/H) c=mix(c,vec3(.12,.12,.16),dayAmt);
      }
    }
  }
  // autumn geese: a V crossing the sky (screen space like the birds; JS schedules it, see uGeese)
  if(AUT&&!refl&&uGeese.w>0.){
    float dir=uGeese.z;
    vec2 head=vec2(dir>0.?mix(-.3,aspect+.3,uGeese.x):mix(aspect+.3,-.3,uGeese.x),hy+uGeese.y+.01*sin(cyc(.2,TAU)));
    if(abs(sx-head.x+dir*.1)<.13&&abs(q.y-head.y)<.11){
      float vis=smoothstep(.05,.35,dayAmt+twi*.6);
      for(int i=0;i<11;i++){
        float fi=float(i); if(fi>=uGeese.w) break;
        float arm=floor((fi+1.)*.5),sd=mod(fi,2.)*2.-1.;
        vec2 gp=head+vec2(-dir*arm*.034,-arm*.018*sd)+.0025*vec2(sin(cyc(.31,TAU)+fi*1.7),sin(cyc(.23,TAU)+fi*2.9));
        float dx=sx-gp.x;
        if(abs(dx)<.0095){
          float flap=sin(cyc(2.6,TAU)+fi*.9);
          float yl=gp.y+abs(dx)*(.25+.8*flap);
          if(abs(q.y-yl)<.7/H) c=mix(c,vec3(.10,.10,.12),vis);
        }
      }
    }
  }
  return c;
}

void main(){
  H=uRes.y; aspect=uRes.x/uRes.y;
  WIN=uSeason>1.5; AUT=uSeason>.5&&uSeason<1.5;
  SO=floor(fract(vec2(uSeed*.1234,uSeed*.5678))*40.)+.5;
  vec2 q=gl_FragCoord.xy/H;
  hy=aspect<1.?.42:.36;

  float a=(uTod-.25)*6.2831853;
  sunUp=sin(a); moonUp=-sunUp;
  span=uSpan>0.?uSpan:aspect;
  sunP=vec2(span*(.5-.42*cos(a)),hy+sunUp*.55*(1.-hy)*1.25);
  moonP=vec2(span*(.5+.42*cos(a)),hy+moonUp*.5*(1.-hy)*1.2);
  dayAmt=smoothstep(-.12,.28,sunUp);
  twi=exp(-pow((sunUp-.02)/.16,2.));
  night=1.-smoothstep(-.22,.02,sunUp);
  twi*=1.-uDark*.8;
  // Light comes from the sun by day and the moon (always opposite it) by night. Strength fades to 0 at that
  // handoff and as the light passes overhead, so shading crossfades instead of flipping sides in one frame.
  // The shadow test itself stays a diagonal cast toward the light.
  float lx=clamp((sunP.x-span*.5)/(span*.1),-1.,1.)*(2.*smoothstep(.03,.3,dayAmt)-1.);
  lightSide=lx<0.?-1.:1.; lightK=abs(lx);

  skyZ=mix(vec3(.02,.03,.09),vec3(.22,.46,.84),dayAmt);
  skyZ=mix(skyZ,vec3(.27,.24,.48),twi*.55);
  skyH=mix(vec3(.07,.09,.19),vec3(.66,.82,.95),dayAmt);
  skyH=mix(skyH,vec3(1.,.56,.32),twi*.85);
  L=mix(vec3(.20,.25,.42),vec3(1.),dayAmt);
  L=mix(L,vec3(1.05,.72,.55),twi*.5);
  if(AUT){L*=vec3(1.03,1.,.94);L=mix(L,vec3(1.12,.74,.5),twi*.2);} // autumn: warmer light, richer golden hour
  if(WIN){skyH=mix(skyH,vec3(dot(skyH,vec3(.33)))*vec3(.92,.97,1.08),.35);L*=vec3(.96,.98,1.04);}
  vec3 grey=mix(vec3(.05,.06,.08),vec3(.46,.5,.56),dayAmt);
  skyZ=mix(skyZ,grey*.85,uDark);skyH=mix(skyH,grey*1.1,uDark);
  L*=1.-uDark*.4;
  skyZ+=uFlash*vec3(.5,.55,.7);skyH+=uFlash*vec3(.6,.65,.8);L+=uFlash*.6;

  vec3 col;
  float shore=shoreY(q.x);
  if(q.y>=hy){
    col=world(q,false);
  }else{
    // lake
    float depth=hy-q.y;
    float zf=1./(depth+.025);
    float wx=q.x*4.*zf*.12,wy=zf*.9;
    float w1=n2(vec2(wx+dcyc(.05,289.),wy-cyc(.35,289.)));
    float w2=n2(vec2(wx*2.3+dcyc(.115,289.)+4.,wy*2.3-cyc(.605,289.))); // the old n2(wp*2.3+vec2(4.,uTime*.2))
    float wav=w1*.65+w2*.35;
    float disp=(wav-.5)*(.006+depth*.05)*(.6+.6*uWind)*(1.+uRain*1.5);
    vec2 rq=vec2(q.x+disp,2.*hy-q.y+(wav-.5)*depth*.04);
    vec3 r=world(rq,true);
    vec3 wb=mix(vec3(.02,.04,.08),vec3(.10,.24,.33),dayAmt);
    wb=mix(wb,vec3(.35,.2,.22),twi*.4);
    float ra=mix(.82,.5,smoothstep(0.,.3,depth));
    col=mix(wb,r*.9,ra);
    // ripple highlights
    float hl=step(.7,wav)*smoothstep(.0,.02,depth);
    col+=hl*mix(vec3(.04,.05,.08),vec3(.12,.14,.16),dayAmt);
    // glitter path under sun / moon
    float g=n2(vec2(q.x*70.,zf*14.-cyc(1.5,289.)));
    float sw=.02+depth*.35;
    float sg=exp(-pow((q.x+uPan-sunP.x)/sw,2.))*step(.8,g)*smoothstep(-.05,.15,sunUp)*(1.-.75*dayAmt)*(1.-uCov);
    col+=sg*mix(vec3(1.,.6,.3),vec3(1.,.95,.8),dayAmt)*.8;
    float mg=exp(-pow((q.x+uPan-moonP.x)/(sw*.7),2.))*step(.84,g)*smoothstep(0.,.15,moonUp)*night*(1.-uCov)*step(.04,abs(uMoon-.5));
    col+=mg*vec3(.6,.65,.75);
    // winter: ice sheet from the near shore outwards
    if(WIN){
      float iceEdge=(hy-shore)-(.04+.06*fbm1(q.x*3.3+7.));
      float ice=smoothstep(iceEdge-.004,iceEdge+.004,depth);
      vec3 ic=mix(vec3(.58,.68,.8),vec3(.78,.85,.93),step(.5,n2(vec2(q.x*9.,zf*3.))));
      if(fbm2(vec2(q.x*14.,zf*2.))>.64) ic=vec3(.88,.92,.98);
      if(abs(n2(vec2(q.x*26.,zf*5.))-.5)<.025) ic*=.78;
      ic=mix(ic,r,.15)*L;
      col=mix(col,ic,ice);
    }
    // rain ripples on the lake plane
    if(uRain>0.&&!WIN){
      vec2 P=vec2((q.x-aspect*.5)*zf,zf)*5.;
      vec2 ci=floor(P);
      float rh=hash21(ci+uSeed);
      if(rh<uRain*.8){
        vec2 f=fract(P)-.5-(vec2(hash21(ci+3.1),hash21(ci+7.7))-.5)*.4;
        float tt=fract(cyc(.9,1.)+rh*13.);
        float ring=smoothstep(.07,.0,abs(length(f)-tt*.42))*(1.-tt);
        col+=ring*mix(vec3(.12,.14,.18),vec3(.35,.38,.42),dayAmt)*smoothstep(.015,.08,depth);
      }
    }
    // shore line foam
    if(depth<.004) col=mix(col,col+.06,.6);
    // autumn: a few leaves floating near the near bank, drifting with the wind
    if(AUT&&q.y-shore<.045){
      vec2 lp=vec2(q.x*70.+dcyc(.12,289.),q.y*150.);
      vec2 ci=mod(floor(lp),289.);
      if(hash21(ci+41.)<.05*smoothstep(.045,.012,q.y-shore)){
        vec2 d=(fract(lp)-.5)*H/vec2(70.,150.);
        if(abs(d.x)<1.&&abs(d.y)<.5){
          float hc=hash21(ci+3.);
          col=mix(col,(hc<.35?vec3(.70,.32,.10):hc<.65?vec3(.58,.16,.10):vec3(.74,.56,.16))*L*.8,.9);
        }
      }
    }
  }
  // autumn dawn mist: a low band over the lake and the far shore's tree line, thickest around sunrise and gone
  // by late morning; rain and strong wind clear it. Drawn after the water so it isn't reflected.
  if(AUT){
    float mist=smoothstep(.20,.245,uTod)*(1.-smoothstep(.31,.42,uTod))*(1.-uRain)*(1.-smoothstep(.9,1.4,uWind));
    float my=q.y<hy?exp(-pow((hy-q.y)/.11,2.)):exp(-pow((q.y-hy-.004)/.035,2.));
    if(mist*my>.01){
      float wx=q.x+uPan;
      float wn=.6*n2(vec2(wx*5.+dcyc(.02,289.),q.y*28.))+.4*n2(vec2(wx*13.+dcyc(.05,289.)+3.,q.y*55.));
      vec3 mc=mix(skyH*1.05+.03,vec3(.86,.87,.9)*L,.45);
      col=mix(col,mc,mist*my*smoothstep(.25,.75,wn)*.85);
    }
  }

  // near shore with grass
  float swayG=.004*sin(cyc(1.4,TAU)+q.x*6.)*uWind;
  if(q.y<shore+.025){
    float sx=q.x-swayG*clamp((q.y-shore)/.02,0.,1.);
    float colx=floor(sx*H);
    float gh=hash21(vec2(colx,3.)+uSeed);
    bool grass=q.y<shore||(gh>.35&&q.y<shore+gh*.022);
    if(WIN){
      if(q.y<shore) col=mix(vec3(.8,.85,.94),vec3(.93,.95,1.),step(.45,hash21(vec2(colx,floor(q.y*H*.5))+.3)))*L;
      else if(gh>.82&&q.y<shore+gh*.013) col=vec3(.42,.34,.24)*L;
    }else if(grass){
      vec3 gc=mix(vec3(.12,.22,.10),vec3(.20,.34,.14),step(.6,hash21(vec2(colx,floor(q.y*H*.5)))));
      if(AUT){ // straw-colored grass with darker stems
        gc=mix(vec3(.46,.38,.18),vec3(.62,.52,.26),step(.6,hash21(vec2(colx,floor(q.y*H*.5)))));
        if(hash21(vec2(colx,7.)+uSeed)>.84) gc=vec3(.34,.25,.12);
      }
      if(q.y<shore-.012) gc=vec3(.10,.09,.08);
      col=gc*L*.9;
    }
  }

  // foreground framing pines
  float side=min(aspect*.5,.9);float fs=clamp(aspect/1.6,.5,1.);

  // cabin on the near shore (autumn and winter), window light and chimney smoke; snow on it only in winter
  if(WIN||AUT){
    float cs=fs*1.9;
    float cabX=aspect*(aspect<1.?.6:.66);
    float baseY=shoreY(cabX)-.004;
    float w=.075*cs,wh=.04*cs,rh=.034*cs,ov=.008*cs;
    float lx=q.x-cabX,ly=q.y-baseY;
    float glow=clamp(1.15-dayAmt*1.25+uDark*.5,0.,1.);
    // warm light spilling onto the snow
    if(ly<0.&&ly>-.05) col+=vec3(.42,.25,.08)*glow*exp(-length(vec2(lx-w*.2,ly*3.))/((WIN?.03:.02)*cs))*(WIN?1.:.6);
    float roofHalf=(w*.5+ov)*(1.-(ly-wh)/rh);
    // chimney
    if(lx>w*.18&&lx<w*.31&&ly>wh+rh*.25&&ly<wh+rh*1.2){
      col=mix(vec3(.42,.39,.37),vec3(.33,.3,.29),step(.5,fract(ly*H/2.+step(.5,fract(lx*H/3.))*.5)))*L;
      if(ly>wh+rh*1.2-1.5/H) col=(WIN?vec3(.92,.94,1.):vec3(.27,.25,.24))*L;
    }
    if(ly>=wh&&ly<wh+rh&&abs(lx)<roofHalf){
      col=mix(vec3(.24,.17,.15),vec3(.19,.13,.12),step(.5,fract(ly*H/2.)))*L;
      if(roofHalf-abs(lx)<.0075*cs||ly>wh+rh-2.5/H) col=(WIN?mix(vec3(.84,.88,.97),vec3(.95,.97,1.),step(0.,-lx)):vec3(.15,.10,.09))*L;
    }
    if(ly>=0.&&ly<wh&&abs(lx)<w*.5){
      col=mix(vec3(.40,.25,.15),vec3(.30,.18,.11),step(.5,fract(ly*H/2.)))*L;
      if(abs(lx+w*.2)<w*.1&&ly<wh*.72) col=vec3(.2,.12,.08)*L;
      vec2 wn=vec2(lx-w*.19,ly-wh*.55);
      if(abs(wn.x)<w*.12&&abs(wn.y)<wh*.2){
        col=mix(skyH*.45*L+.03,vec3(1.,.78,.38)*(.85+.15*sin(cyc(7.,TAU)+sin(cyc(3.1,TAU)))),glow);
        if(abs(wn.x)<.6/H||abs(wn.y)<.6/H) col=vec3(.22,.13,.08)*L;
      }
    }
    // smoke puffs rising from the chimney, carried by the wind
    vec2 ct=vec2(cabX+w*.245,baseY+wh+rh*1.2);
    vec3 smk=mix(vec3(.5,.52,.62),vec3(.8,.82,.87),dayAmt);
    smk=mix(smk,vec3(1.,.78,.62),twi*.4);
    // plume extent: x from ct.x-.04cs to ct.x+(.3*wind+.04)cs, y up to .27cs above the chimney
    if(q.x>ct.x-.04*cs&&q.x<ct.x+(.3*max(uWind,0.)+.04)*cs&&q.y>ct.y-.03*cs&&q.y<ct.y+.27*cs)
    for(int i=0;i<16;i++){
      float fi=float(i),age=fract(cyc(.06,1.)+fi/16.);
      vec2 sp=ct+vec2(age*age*.3*uWind*cs+sin(age*6.+fi*1.7)*.01*cs,age*.24*cs);
      float r0=(.004+age*.02)*cs,dl=length(q-sp);
      if(dl<r0*1.15&&dl<r0*(.85+.3*n2(q*90.+fi))) col=mix(col,smk,(1.-age)*.8*smoothstep(0.,.04,age));
    }
  }
  vec4 fp[3]=vec4[3](vec4(side*.10,.6*fs,.11*fs,1.),vec4(side*.26,.42*fs,.08*fs,2.),vec4(aspect-side*.12,.52*fs,.1*fs,3.));
  for(int i=0;i<3;i++){
    vec4 p=fp[i];
    vec2 b=vec2(p.x,shore-.01);
    if(q.y<b.y+.03&&q.y>b.y-.04&&abs(q.x-p.x)<.006){col=vec3(.12,.08,.06)*L;}
    float m=pine(q,b+vec2(0.,.02),p.y,p.z,p.w+50.,.008);
    if(m>0.){
      float lf=litF((q.x-p.x)*lightSide>p.z*.15*(1.-(q.y-b.y)/p.y));
      vec3 tc=mix(vec3(.035,.07,.06),vec3(.09,.17,.12),lf);
      if(WIN){float ft=fract((q.y-b.y-.02)/p.y*4.+.15);if(ft<.3&&hash21(floor(q*H)+p.w)>.18)tc=mix(vec3(.62,.68,.82),vec3(.88,.92,1.),lf);}
      col=tc*mix(L,vec3(1.),.3);
    }
  }

  // falling rain
  if(uRain>0.&&!WIN){
    float xs=q.x+q.y*(.18+.12*uWind);
    float colr=floor(xs*H);
    float h=hash21(vec2(colr,11.)+uSeed);
    float yy=fract(q.y*1.3+cyc(1.6+h*.8,1.)+h*9.);
    if(h<uRain*.3&&yy<.045) col=mix(col,mix(vec3(.35,.4,.5),vec3(.8,.85,.9),dayAmt),.45);
  }

  // falling snow: three depth layers drifting with the wind
  if(uRain>0.&&WIN){
    for(int k=0;k<3;k++){
      float fk=float(k),sc=90.-fk*30.;
      vec2 sp=q*sc;
      sp.y+=cyc((.06+fk*.05)*sc,289.);
      // sway wavelength is 289/4 cells (was 1/.08) so it lines up when the fall offset wraps
      sp.x+=dcyc((.04+fk*.03)*sc,289.)+sin(cyc(.6,TAU)+sp.y*(TAU*4./289.)+fk)*.6;
      vec2 ci=mod(floor(sp),289.);
      if(hash21(ci+fk*17.+uSeed)<uRain*(.09+fk*.05)){
        vec2 fo=fract(sp)-vec2(.2,.2)-.6*vec2(hash21(ci+3.),hash21(ci+9.));
        float fd=length(fo*H/sc);
        if(fd<(fk<1.5?.6:1.1)) col=mix(col,vec3(.96,.97,1.)*max(L,vec3(.32)),.9-fk*.1);
      }
    }
  }

  // falling leaves (autumn): three depth layers that tumble, flutter and swirl with the gusts; fewer in rain,
  // dimmer at night. Same wrapped fall/drift offsets as the snow.
  if(AUT){
    float gst=smoothstep(.6,1.3,uWind);
    // density: sparse when calm, a flurry in gusts; mostly low in the frame (blown off the near trees), and gusts
    // carry some higher
    float la=(.0012+.008*gst)*(1.-.75*uRain)*mix(smoothstep(.95,.2,q.y),1.,gst*.5);
    for(int k=0;k<3;k++){
      float fk=float(k),sc=120.-fk*35.;
      vec2 sp=q*sc;
      sp.y+=cyc((.035+fk*.025)*sc,289.);
      sp.x+=dcyc((.07+fk*.05)*sc,289.)+sin(cyc(1.3,TAU)+sp.y*(TAU*8./289.)+fk*2.)*.35
           +sin(cyc(.37,TAU)+sp.y*(TAU*3./289.)+fk)*(.3+1.2*gst);
      vec2 ci=mod(floor(sp),289.);
      float h=hash21(ci+fk*23.+uSeed+.5);
      if(h<la*(fk<.5?.4:fk<1.5?.8:1.)){
        vec2 d=(fract(sp)-.5-.3*(vec2(hash21(ci+5.),hash21(ci+11.))-.5))*H/sc; // canvas pixels from the leaf
        float a=cyc(1.+floor(hash21(ci+13.)*4.)*.5,TAU)+h*977.; // tumbling angle; four speeds, picked per leaf
        vec2 r=vec2(cos(a),sin(a));
        if(abs(dot(d,r))<(fk<1.5?.9:1.5)&&abs(dot(d,vec2(-r.y,r.x)))<.55){
          float hc=hash21(ci+fk*7.+2.);
          vec3 lc=hc<.3?vec3(.80,.37,.10):hc<.55?vec3(.68,.17,.10):hc<.8?vec3(.86,.65,.18):vec3(.46,.29,.14);
          lc*=.8+.2*sin(a*2.); // the underside shows as it turns
          col=mix(col,lc*L*mix(.55,1.,dayAmt),.95);
        }
      }
    }
  }

  // fireflies
  if(night>.05&&uRain<.2&&uSeason<.5){ // fireflies: summer only
    for(int i=0;i<14;i++){
      float fi=float(i);
      vec2 fp2=vec2(hash11(fi*3.1+uSeed)*aspect,shore+.01+.13*hash11(fi*7.7+uSeed));
      fp2+=vec2(sin(cyc(.3,TAU)+fi)*.03,sin(cyc(.45,TAU)+fi*2.)*.015);
      float blink=pow(max(0.,sin(cyc(.8,TAU)+fi*5.3)),6.);
      float d=length((q-fp2)*H);
      if(d<1.) col=mix(col,vec3(1.,.95,.45),blink*night);
      else if(d<2.2) col+=vec3(.4,.38,.1)*blink*night*.35;
    }
  }

  // pixel-art palette: per-channel quantize with ordered dither
  const float B[16]=float[16](0.,8.,2.,10.,12.,4.,14.,6.,3.,11.,1.,9.,15.,7.,13.,5.);
  ivec2 ip=ivec2(mod(gl_FragCoord.xy,4.));
  float d=(B[ip.x+ip.y*4]+.5)/16.;
  col=pow(clamp(col,0.,1.),vec3(1./1.1));
  float lv=13.;
  col=floor(col*lv+d)/lv;
  outColor=vec4(col,1.);
}
