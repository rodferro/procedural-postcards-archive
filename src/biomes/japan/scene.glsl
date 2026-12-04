// the red arched (drum) bridge, p in screen space; rgb, and a=1 where the bridge is
vec4 bridge(vec2 p){
  float u=(p.x-BX)/BW,rh=.024*fsJ;
  if(abs(u)>1.04||p.y<BY-.002||p.y>BY+BA+rh+.02*fsJ) return vec4(0.);
  float au=min(abs(u),1.);
  float yd=BY+.006*fsJ+BA*pow(1.-au*au,.7); // top of the deck
  float th=.02*fsJ,ry=p.y-yd;
  vec3 red=vec3(.78,.20,.12),c=vec3(0.),e=vec3(0.);
  float lf=litF(u*lightSide>0.);
  bool hit=false;
  // deck: a vermilion side beam under a thin wooden walking edge
  if(abs(u)<1.&&ry<0.&&ry>-th){c=ry>-1.5/H?vec3(.45,.33,.24):ry<-th+1.5/H?red*.55:red*mix(.75,.9,lf);hit=true;}
  // piers under the low ends
  float pu=abs(u);
  if(!hit&&ry<-th&&(abs(pu-.62)*BW<.0035||abs(pu-.84)*BW<.0035)){c=red*.6;hit=true;}
  if(!hit&&ry<-th&&p.y<BY+.004&&pu>.55) {c=vec3(.10,.08,.08);hit=true;} // dark footing at the water
  // railing: posts, a top rail and a middle rail
  if(!hit&&abs(u)<1.&&ry>=0.&&ry<rh){
    bool post=abs(fract(u*5.+.5)-.5)/5.*BW<.003;
    if(post||ry>rh-.006||abs(ry-rh*.45)<.0022){c=red*mix(.85,1.05,lf);hit=true;}
  }
  // bronze caps (giboshi) on the next posts in, and small lanterns on the two end posts
  if(!hit&&pu>.78&&pu<.97&&abs(fract(u*5.+.5)-.5)/5.*BW<.004&&ry>=rh&&ry<rh+.006*fsJ){c=vec3(.55,.45,.24)*mix(.8,1.1,lf);hit=true;}
  if(!hit&&pu>.97&&abs(pu-1.)*BW<.0045*fsJ&&ry>=rh&&ry<rh+.016*fsJ){
    hit=true;c=vec3(.9,.86,.76);
    if(ry>rh+.012*fsJ) c=vec3(.1,.08,.07); else{float i=u<0.?1.:2.;e=LAMP*lampOn(i)*flick(i)*1.1;}
  }
  return hit?vec4(c*L+e,1.):vec4(0.);
}
// stone lantern (toro) standing on the rock, p in screen space, base at (RX, RY+.006)
vec4 toro(vec2 p){
  float s=fsJ*1.6;
  vec2 l=(p-vec2(RX,RY+.006*s))/s;
  if(abs(l.x)>.025||l.y<0.||l.y>.08) return vec4(0.);
  vec3 st=vec3(.46,.46,.43)*mix(.7,1.,litF(l.x*lightSide>0.));
  bool hit=false;vec3 c=st,e=vec3(0.);
  if(l.y<.006&&abs(l.x)<.014) hit=true;                                  // base
  else if(l.y<.036&&abs(l.x)<.004) hit=true;                             // pillar
  else if(l.y<.042&&abs(l.x)<.011) hit=true;                             // platform
  else if(l.y<.058&&abs(l.x)<.0075){hit=true;if(abs(l.x)<.004&&l.y>.045&&l.y<.055){c=vec3(.10,.09,.08);e=LAMP*lampOn(0.)*flick(0.)*1.2;}} // firebox, lit at night
  else if(l.y<.07&&abs(l.x)<.024-(l.y-.058)*1.6){hit=true;c=st*.85;}      // roof
  else if(length(l-vec2(0.,.074))<.004) hit=true;                        // jewel on top
  if(hit&&hash21(floor(p*H))<.15) c*=vec3(.8,.95,.75);                   // moss
  return hit?vec4(c*L+e,1.):vec4(0.);
}
// one of the two framing cherry trees: base x bx, dir 1 (left tree) or -1 (mirrored, right tree), v a variation
// offset. Returns rgb and a=1 where trunk, branches or blossoms are.
vec4 cherry(vec2 q,float bx,float dir,vec2 v){
  float lx=(q.x-bx)*dir/fsJ;
  if(lx<-.3||lx>.65) return vec4(0.);
  // canopy: overlapping blobs with ragged edges, blossom clumps and a few gaps. Scaled from the top of the frame, so a
  // narrow (portrait) frame keeps it in the top corner.
  float fy=(fsJ-.5)*2.;
  vec2 p=vec2(lx,(q.y-1.)/mix(.75,1.,fy)+1.);
  const vec3 BL[9]=vec3[9](vec3(.18,.74,.16),vec3(.02,.76,.15),vec3(.30,.67,.11),vec3(-.08,.66,.11),vec3(.12,.92,.19),
    vec3(.32,.86,.14),vec3(.24,1.04,.17),vec3(-.06,.98,.16),vec3(.42,.77,.08));
  float en=n2(q*vec2(28.,32.)+v*40.),bestK=-1.,lit=0.;
  if(p.y>.5) for(int i=0;i<9;i++){
    vec3 b=BL[i];b.xy+=v*float(i%3);
    vec2 d=p-b.xy;float r=b.z*(.82+.36*en);
    float k=1.-length(d)/r;
    if(k>bestK){bestK=k;lit=clamp(.5+.45*d.y/r+.35*lightSide*lightK*d.x*dir/r,0.,1.);}
  }
  if(bestK>0.){
    float tx=n2(q*vec2(85.,95.)+v*17.),tx2=hash21(floor(q*H)+v);
    if(!(bestK<.18&&tx<.32)){ // ragged holes near the edge let the sky and branches through
      float lv=clamp(lit*.8+tx*.5-.15+(tx2-.5)*.15,0.,1.);
      vec3 bc=lv<.33?vec3(.78,.52,.64):lv<.66?vec3(.92,.71,.80):vec3(.99,.88,.92);
      if(tx<.2&&bestK>.25) bc=vec3(.55,.36,.42); // shadowed hollows inside the canopy
      // yozakura: at night the lit lanterns below wash the blossoms warm pink, most on the lower branches
      return vec4(bc*mix(L,vec3(1.),.08)+bc*vec3(1.,.55,.5)*yoz*(1.-smoothstep(.45,1.05,q.y)),1.);
    }
  }
  // trunk and branches: tapered capsules, scaled from the ground (taller in portrait, to reach the canopy)
  p=vec2(lx,q.y*mix(.88,1.,fy));
  const vec4 SA[7]=vec4[7](vec4(0.,-.02,.03,.3),vec4(.03,.3,.02,.62),vec4(.03,.3,.22,.62),vec4(.025,.42,-.07,.66),
    vec4(.02,.55,.14,.8),vec4(.13,.48,.34,.68),vec4(.02,.62,-.02,.86));
  const vec2 SW[7]=vec2[7](vec2(.03,.022),vec2(.022,.012),vec2(.014,.006),vec2(.011,.004),vec2(.009,.004),vec2(.007,.003),vec2(.008,.003));
  for(int i=0;i<7;i++){
    vec2 a=SA[i].xy,b=SA[i].zw,pa=p-a,ba=b-a;
    float h=clamp(dot(pa,ba)/dot(ba,ba),0.,1.);
    vec2 dd=pa-ba*h;float w=mix(SW[i].x,SW[i].y,h);
    if(length(dd)<w){
      float side=dd.x*dir*lightSide; // bark: darker on the shadow side, with rough rings
      vec3 tc=mix(vec3(.13,.09,.09),vec3(.27,.19,.17),litF(side>0.));
      if(hash21(vec2(floor(q.y*H*.5),float(i)))<.25) tc*=.8;
      return vec4(tc*L,1.);
    }
  }
  return vec4(0.);
}

// the paper lantern nearest x along the string: its center (xy, swaying in the wind) and number along the string (z)
vec3 paperLantern(float x){
  float k=floor(x/SEGW),tt=fract(x/SEGW);
  float j=clamp(floor(tt*4.+.5),1.,3.),lt=j*.25,li=k*3.+j-1.;
  float sway=sin(cyc(1.1,TAU)+li*1.7)*.0025*uWind;
  float ly=YTOP-.004-.025*4.*lt*(1.-lt);
  return vec3((k+lt)*SEGW+sway,ly-.006-.016*max(fsJ,.75),li);
}
// light centers: the stone lantern's window and the bridge's end-post lanterns
vec2 toroWin(){float s=fsJ*1.6;return vec2(RX,RY+.056*s);}
vec2 bridgeLamp(float sd){return vec2(BX+sd*BW,BY+.006*fsJ+.032*fsJ);}

vec3 biomeScene(vec2 q){
  dawnH=smoothstep(.20,.245,uTod)*(1.-smoothstep(.31,.40,uTod))*(1.-uRain)*(1.-smoothstep(.9,1.4,uWind));
  hazeC=mix(skyH*1.05+.04,vec3(.93,.86,.90)*L,.5);
  BX=aspect*.5; BW=.3*fsJ; BA=.07*fsJ; BY=hy-(.08+.04*fsJ);
  RX=aspect*.24; RY=shoreJ(RX)+.045;
  SEGW=aspect/ceil(aspect/.42); YTOP=.2;
  yoz=lampOn(5.+1.5*ceil(aspect/.42))*.55*(1.-dayAmt); // the string's middle lantern stands for all of them
  float on0=lampOn(0.)*flick(0.),on1=lampOn(1.)*flick(1.),on2=lampOn(2.)*flick(2.);
  vec3 col;
  float shore=shoreJ(q.x);
  if(q.y>=hy){
    col=world(q,false);
  }else{
    // pond: the far world mirrored about hy; the bridge and the stone lantern about their own waterlines
    vec2 rq=waterWaves(q,hy);
    vec3 r=world(rq,true);
    float disp=rq.x-q.x;
    if(q.y<BY){vec4 b=bridge(vec2(q.x+disp,2.*BY-q.y+(wWav-.5)*(BY-q.y)*.04));r=mix(r,b.rgb,b.a);}
    if(q.y<RY){vec4 t=toro(vec2(q.x+disp,2.*RY-q.y));r=mix(r,t.rgb,t.a);}
    vec3 wb=mix(vec3(.02,.05,.07),vec3(.11,.26,.26),dayAmt); // jade
    wb=mix(wb,vec3(.36,.22,.26),twi*.4);
    col=waterShade(r,wb,q);
    if(uRain>0.) col=waterRain(col,q);
    if(wDepth<.004) col=mix(col,col+.05,.6);
    // the lit lanterns: mirrored halos of the stone lantern and the bridge lanterns; the paper lanterns hang in front
    // of the water, so their light shows as warm shimmer on the water nearest the bank
    if(night>0.||on0>0.){
      vec2 tw=toroWin(),b1=bridgeLamp(-1.),b2=bridgeLamp(1.);
      col+=LAMP*(on0*glow(q,vec2(tw.x,2.*RY-tw.y),70.)+on1*glow(q,vec2(b1.x,2.*BY-b1.y),90.)+on2*glow(q,vec2(b2.x,2.*BY-b2.y),90.))*.35;
      float dy=q.y-shore;
      if(dy<.1){
        vec3 pl=paperLantern(q.x);
        float on=lampOn(5.+pl.z)*flick(5.+pl.z);
        float g2=n2(vec2(q.x*110.,wZf*22.-cyc(1.2,289.)));
        col+=LAMP*on*exp(-pow((q.x-pl.x)/(.004+.06*dy),2.))*exp(-dy*16.)*step(.55,g2)*.8;
      }
    }
    // petals floating on the pond, drifting with the wind; foreshortened by the perspective
    vec2 P=vec2(q.x*wZf*1.2+dcyc(.02,289.),wZf*.9);
    vec2 ci=mod(floor(P),289.);
    if(H/(.9*wZf*wZf)>4.&&hash21(ci+51.)<.22){
      vec2 f=fract(P)-.5-.6*(vec2(hash21(ci+3.),hash21(ci+8.))-.5);
      if(length(f)<.1) col=mix(col,vec3(.97,.84,.88)*L*.9,.85);
    }
    // the rock under the stone lantern
    vec2 rd=(q-vec2(RX,RY))/vec2(.05*fsJ,.014*fsJ);
    if(length(rd)<1.&&q.y>RY-.006) col=mix(vec3(.24,.25,.22),vec3(.36,.38,.32),step(.5,n2(q*90.)))*L;
  }
  vec4 b=bridge(q);col=mix(col,b.rgb,b.a);
  vec4 t=toro(q);col=mix(col,t.rgb,t.a);
  if(on0+on1+on2>0.) col+=LAMP*(on0*glow(q,toroWin(),70.)+on1*glow(q,bridgeLamp(-1.),90.)+on2*glow(q,bridgeLamp(1.),90.))*.5;
  // dawn haze lying on the pond (drawn after the water, so not reflected)
  float my=q.y<hy?exp(-pow((hy-q.y)/.12,2.)):exp(-pow((q.y-hy-.004)/.04,2.));
  if(dawnH*my>.01){
    float wx=q.x+uPan;
    float wn=.6*n2(vec2(wx*5.+dcyc(.02,289.),q.y*28.))+.4*n2(vec2(wx*13.+dcyc(.05,289.)+3.,q.y*55.));
    col=mix(col,hazeC*1.05,dawnH*my*smoothstep(.25,.75,wn)*.85);
  }
  // near bank: grass along the water, a gravel path, moss below; fallen petals everywhere
  if(q.y<shore+.02){
    float colx=floor(q.x*H),gh=hash21(vec2(colx,3.)+uSeed);
    if(q.y<shore||(gh>.4&&q.y<shore+gh*.016)){
      float rw=hash21(vec2(colx,floor(q.y*H*.5)));
      vec3 gc=mix(vec3(.22,.40,.16),vec3(.32,.52,.22),step(.55,rw));
      if(q.y<.058&&q.y>.022){ // path
        gc=mix(vec3(.58,.53,.44),vec3(.70,.65,.55),step(.5,hash21(floor(q*H)+.7)));
        if(q.y>.054||q.y<.026) gc=vec3(.42,.40,.36);
      }else if(q.y<=.022) gc=mix(vec3(.15,.28,.14),vec3(.22,.36,.18),step(.5,rw));
      if(hash21(floor(q*H)+7.3)>.94) gc=vec3(.96,.80,.86);
      col=gc*L*.95;
    }
  }
  // string of paper lanterns on posts along the path
  float seg=SEGW,ytop=YTOP;
  vec3 pl=paperLantern(q.x);
  float pon=lampOn(5.+pl.z)*flick(5.+pl.z);
  if(q.y<shore&&pon>0.) col+=LAMP*pon*exp(-pow((q.x-pl.x)/.05,2.))*exp(-pow((q.y-.04)/.035,2.))*.3; // light on the path
  if(q.y<ytop+.01&&q.y>.05){
    float k=floor(q.x/seg),tt=fract(q.x/seg);
    // posts
    float pdx=min(tt,1.-tt)*seg;
    if(pdx<.0035&&q.y<ytop) col=vec3(.22,.15,.11)*L;
    if(pdx<.005&&q.y>=ytop&&q.y<ytop+.006) col=vec3(.15,.10,.08)*L;
    // rope, sagging between posts
    float yr=ytop-.004-.025*4.*tt*(1.-tt);
    if(abs(q.y-yr)<.6/H) col=vec3(.12,.10,.10)*L;
    // lanterns at a quarter, half and three quarters of each span, alternating red and white
    float lrx=.011*max(fsJ,.75),lry=.016*max(fsJ,.75);
    vec2 d=q-pl.xy;
    if(abs(d.x)<.6/H&&q.y<pl.y+.006+lry&&q.y>pl.y+lry) col=vec3(.12,.10,.10)*L; // hanger
    vec2 e=d/vec2(lrx,lry);
    bool red=mod(pl.z,2.)<.5;
    if(abs(e.y)<1.&&abs(e.x)<.55&&abs(e.y)>.78) col=vec3(.08,.07,.07)*L; // black caps
    else if(dot(e,e)<1.&&abs(e.y)<.82){
      vec3 pc=red?vec3(.80,.22,.16):vec3(.95,.91,.82);
      float rib=fract(d.y*H*.5)<.5?.9:1.; // paper ribs
      col=mix(pc*L,(red?vec3(1.,.42,.22):vec3(1.,.84,.58))*(.75+.25*(1.-dot(e,e))),pon)*rib;
    }
  }
  if(pon>0.&&q.y<ytop+.08) col+=LAMP*pon*glow(q,pl.xy,38.)*.4; // halo
  // the framing cherry trees
  float off=.07*(1.-(fsJ-.5)*2.); // in portrait the trunks stand partly outside the frame
  vec4 ct=cherry(q,aspect*.06-off,1.,vec2(0.));col=mix(col,ct.rgb,ct.a);
  ct=cherry(q,aspect*.95+off,-1.,vec2(.03,-.04));col=mix(col,ct.rgb,ct.a);
  if(uRain>0.) col=rainFall(q,col);
  // falling petals everywhere; gusts (hanafubuki) send clouds of them across; fewer in rain
  float gst=smoothstep(.6,1.3,uWind);
  float cloud=smoothstep(.45,.8,n2(vec2((q.x+uPan)*1.3-dcyc(.12,289.),q.y*1.8+cyc(.03,289.))));
  float pd=((.004+.008*gst)+gst*gst*.3*cloud)*(1.-.7*uRain);
  for(int k=0;k<3;k++){
    float fk=float(k),h,hc,a;
    if(tumble(q,k,gst,pd*(fk<.5?.4:fk<1.5?.8:1.),vec2(1.1,1.25),h,hc,a)){
      vec3 pc=hc<.5?vec3(.98,.84,.88):hc<.85?vec3(1.,.93,.95):vec3(.93,.68,.78);
      pc*=.85+.15*sin(a*2.);
      col=mix(col,pc*max(L,vec3(.22))*mix(.6,1.,dayAmt),.95);
    }
  }
  return col;
}
