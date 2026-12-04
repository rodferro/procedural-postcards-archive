// the whole frame: the world above the waterline (world()), the lake mirroring it, then the foreground (shore,
// cabin, smoke, framing pines, precipitation, leaves, fireflies)
vec3 biomeScene(vec2 q){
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

  if(uRain>0.&&!WIN) col=rainFall(q,col);
  if(uRain>0.&&WIN) col=snowFall(q,col);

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
  return col;
}
