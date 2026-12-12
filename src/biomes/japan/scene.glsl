// the red drum bridge (taiko-bashi) seen from the side, p in screen space; rgb, and a=1 where the bridge is.
// A high, nearly semicircular girder carrying the deck and a railing; its ends land on the two islets.
vec4 bridge(vec2 p){
  float u=(p.x-BX)/BW,rh=.026*fsJ;
  if(abs(u)>1.04||p.y<BY||p.y>BY+BA+rh+.024*fsJ) return vec4(0.);
  float au=min(abs(u),1.),pu=abs(u);
  float yd=BY+.018*fsJ+BA*pow(1.-au*au,.6); // top of the deck
  float th=.024*fsJ,ry=p.y-yd;
  vec3 red=vec3(.78,.20,.12),c=vec3(0.),e=vec3(0.);
  float lf=litF(u*lightSide>0.);
  bool hit=false;
  // the girder: the deck boards seen just from above, the vermilion face, a shadowed underside
  if(pu<1.&&ry<0.&&ry>-th){c=ry>-2./H?(WNT?vec3(.90,.92,.98):vec3(.55,.42,.30)):ry<-th+2./H?red*.45:red*mix(.78,.95,lf);hit=true;}
  // railing: posts, a top rail, a middle rail and a low rail along the deck
  if(!hit&&pu<1.&&ry>=0.&&ry<rh){
    bool post=abs(fract(u*6.+.5)-.5)/6.*BW<.0028*fsJ+.001;
    if(post||ry>rh-.006*fsJ||abs(ry-rh*.5)<.0018*fsJ+.0007||ry<.003*fsJ){c=red*mix(.88,1.06,lf);hit=true;}
    if(WNT&&hit&&ry>rh-1.2/H) c=vec3(.90,.92,.98); // winter: snow along the top rail
  }
  // bronze caps (giboshi) on the posts next to the ends, and small lanterns on the two end posts
  float postd=abs(fract(u*6.+.5)-.5)/6.*BW;
  if(!hit&&pu>.75&&pu<.95&&postd<.0042*fsJ+.001&&ry>=rh&&ry<rh+.007*fsJ){c=vec3(.58,.47,.25)*mix(.8,1.1,lf);hit=true;}
  if(!hit&&pu>.95&&postd<.0048*fsJ+.001&&ry>=rh&&ry<rh+.017*fsJ){
    hit=true;c=vec3(.9,.86,.76);
    if(ry>rh+.013*fsJ) c=vec3(.1,.08,.07); else{float i=u<0.?1.:2.;e=LAMP*lampOn(i)*flick(i)*1.1;}
  }
  return hit?vec4(c*L+e,1.):vec4(0.);
}
// the two islets the bridge lands on (left i=0, right i=1), p in screen space: banks of rough boulders rising out of
// the water at IY(), a few loose stones beyond, then moss and azalea mounds on top, and a small pine on the right one.
// Autumn: the azaleas turn red and a small ginkgo stands on the left islet
float IX(float i){return BX+(i<.5?-BW-.07*fsJ:BW+.09*fsJ);}
float IR(float i){return (i<.5?.12:.14)*fsJ;}
float IY(){return BY-.024*fsJ;}
vec4 islet(vec2 p,float i){
  float s=(p.x-IX(i))/IR(i),as=abs(s);
  if(as>=1.3||p.y<IY()-.001||p.y>BY+(WNT?.22:AUT?.15:.1)*fsJ) return vec4(0.);
  float w=max(1.-s*s,0.),px=p.x*H;
  // the rock line: a lumpy dome of boulders, and loose stones out in the water past the ends
  float top=as<1.?IY()+fsJ*(.05*pow(w,.4)+.012*(n1(px/7.+i*31.)-.4)*pow(w,.2)):
    IY()+.012*fsJ*smoothstep(.5,.8,n1(px/5.+i*7.))*(1.3-as)/.3;
  // earth on top, thinning out toward the ends so the rocks show; azalea mounds bulge above it
  float gk=smoothstep(.05,.35,w),mound=smoothstep(.5,.8,n1(p.x*45.+i*17.));
  float gtop=top+gk*fsJ*(.004+.01*pow(w,.6)*(.5+n1(p.x*35.+i*5.))+.01*mound);
  vec3 c;bool hit=false;
  float hh=hash21(floor(p*H)+i);
  if(p.y<gtop&&p.y>=top-.5/H&&gk>0.){
    hit=true;
    c=mix(vec3(.22,.36,.18),vec3(.30,.46,.22),step(.5,hh));                          // moss and grass
    if(mound>.3&&n2(p*vec2(70.,90.)+i*5.)>.45) c=mix(vec3(.72,.24,.42),vec3(.86,.36,.54),step(.5,hh)); // azaleas
    if(AUT){
      c=mix(vec3(.30,.34,.16),vec3(.40,.43,.20),step(.5,hh));
      if(mound>.3&&n2(p*vec2(70.,90.)+i*5.)>.45) c=mix(vec3(.50,.13,.09),vec3(.68,.22,.11),step(.5,hh));
    }
    if(WNT){ // winter: snow over the moss; the mounds are camellias (tsubaki), dark glossy leaves and red flowers, snow on top
      c=mix(vec3(.78,.82,.92),vec3(.93,.95,1.),step(.5,hh));
      if(mound>.3&&n2(p*vec2(70.,90.)+i*5.)>.45){
        c=mix(vec3(.07,.17,.11),vec3(.13,.26,.16),step(.5,hh));
        if(hash21(floor(p*H*.5)+i*3.)<.16) c=vec3(.82,.10,.14);
        if(p.y>gtop-1.5/H) c=vec3(.90,.92,.98);
      }
    }
    if(SUM){ // summer: lush moss, and the azalea mounds are hydrangeas (ajisai), blue to violet
      c=mix(vec3(.14,.30,.14),vec3(.22,.40,.18),step(.5,hh));
      if(mound>.3&&n2(p*vec2(70.,90.)+i*5.)>.45) c=mix(n2(p*30.+i)<.5?vec3(.36,.42,.74):vec3(.52,.40,.70),vec3(.62,.66,.90),step(.6,hh));
    }
  }else if(p.y<top){
    // boulders: cells of a jittered grid, each lit on its upper side, with dark cracks between them
    hit=true;
    vec2 cp=vec2(px/6.,p.y*H/4.5)+i*13.,ci=floor(cp),cc=vec2(0.);float d1=9.,d2=9.,ch=0.;
    for(int j=-1;j<=1;j++)for(int k=-1;k<=1;k++){
      vec2 g=ci+vec2(k,j),o=g+.15+.7*vec2(hash21(g),hash21(g+5.3));
      float d=length(cp-o);
      if(d<d1){d2=d1;d1=d;cc=o;ch=hash21(g+2.9);}else if(d<d2)d2=d;
    }
    float lv=.5+.6*(cp.y-cc.y)+.4*lightSide*lightK*(cp.x-cc.x)+(ch-.5)*.4;
    c=lv<.35?vec3(.24,.24,.23):lv<.7?vec3(.36,.36,.33):vec3(.50,.49,.45);
    if(ch>.7) c=mix(c,vec3(.28,.36,.22),.45);                 // mossy stones
    if(d2-d1<.12) c*=.55;                                      // cracks
    else if(WNT&&lv>.72) c=vec3(.84,.87,.95);                 // winter: snow on the stones' upper faces
    if(p.y<IY()+1.5/H) c*=.7;                                  // wet at the waterline
  }
  // a small pine on the right islet
  if(i>.5){
    vec2 t=p-vec2(IX(i)+.05*fsJ,gtop-.002);
    float ph=(WNT?.095:.06)*fsJ,tt=t.y/ph; // winter: taller, to carry its yukitsuri
    if(t.y>0.&&tt<1.){
      if(abs(t.x)<.002*fsJ+.0007&&tt<.4){c=vec3(.2,.14,.11);hit=true;}
      float w=(.024-.013*tt)*fsJ*(fract(tt*3.)<.55?1.:.55)*(WNT?1.25:1.);
      if(tt>.25&&abs(t.x-.004*fsJ*tt)<w&&fract(tt*3.)<.7){c=mix(vec3(.10,.20,.14),vec3(.16,.29,.18),litF(t.x*lightSide>0.));hit=true;
        if(WNT&&fract(tt*3.)>.42) c=mix(vec3(.72,.76,.86),vec3(.93,.95,1.),litF(t.x*lightSide>0.));} // snow on each tier
    }
    // winter: yukitsuri, a pole above the pine with ropes fanned out to its lower branches to bear the snow
    if(WNT&&t.y>ph*.15&&t.y<ph*1.42&&abs(t.x)<.042*fsJ){
      vec2 A=vec2(.002*fsJ,ph*1.4);
      if(abs(t.x-A.x)<.55/H&&t.y>ph*.85){c=vec3(.30,.22,.14);hit=true;}            // the pole
      if(length(t-A)<1./H){c=vec3(.30,.22,.14);hit=true;}                           // its knot of ropes
      for(int k=0;k<6;k++){
        vec2 pa=t-A,ba=vec2((float(k)/5.-.5)*.078*fsJ+.0015*fsJ,ph*.18)-A;
        float u=clamp(dot(pa,ba)/dot(ba,ba),0.,1.);
        if(length(pa-ba*u)<.5/H){c=vec3(.56,.44,.26);hit=true;}                    // straw ropes, darker than the snow
      }
    }
  }
  // autumn: a ginkgo on the left islet, a rounded golden crown on a slim trunk
  if(AUT&&i<.5){
    float gx=IX(i)-.035*fsJ;
    vec2 e=(p-vec2(gx,IY()+.11*fsJ))/vec2(.032,.04)/fsJ;
    float r=length(e)+.3*(n2(p*vec2(150.,170.))-.5);
    if(abs(p.x-gx)<.0018*fsJ+.0007&&p.y>gtop-.003&&e.y<.2){c=vec3(.22,.16,.12);hit=true;}
    if(r<1.){
      float lv=.5+.45*e.y+.35*lightSide*lightK*e.x+(hh-.5)*.3;
      c=lv<.3?vec3(.62,.46,.10):lv<.62?vec3(.84,.68,.16):vec3(.98,.86,.32);
      hit=true;
    }
  }
  return hit?vec4(c*L,1.):vec4(0.);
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
  if(WNT&&hit&&(l.y>.061&&e.r==0.||l.y>.04&&l.y<.042)) c=vec3(.90,.92,.98);        // winter: snow on the roof, the jewel and the platform
  else if(hit&&hash21(floor(p*H))<.15) c*=vec3(.8,.95,.75);              // moss
  return hit?vec4(c*L+e,1.):vec4(0.);
}
// canopy blobs of the left tree (x from its trunk, y from the top of the frame when scaled; z radius)
const vec3 BL[9]=vec3[9](vec3(.18,.74,.16),vec3(.02,.76,.15),vec3(.30,.67,.11),vec3(-.08,.66,.11),vec3(.12,.92,.19),
  vec3(.32,.86,.14),vec3(.24,1.04,.17),vec3(-.06,.98,.16),vec3(.42,.77,.08));
float fyJ(){return (fsJ-.5)*2.;} // 0 portrait .. 1 wide
// canopy space for a tree: scaled from the top of the frame, smaller in portrait
vec2 canopyP(vec2 q,float bx,float dir){return vec2((q.x-bx)*dir/fsJ,(q.y-1.)/mix(.75,1.,fyJ())+1.);}
float canopyR(){return mix(.86,1.,fyJ());}
// how far inside the canopy (smooth outline, no texture): >0 inside; used to hide the sun and moon
float canopyK(vec2 q,float bx,float dir,vec2 v){
  vec2 p=canopyP(q,bx,dir);float k=-1.;
  for(int i=0;i<9;i++){vec3 b=BL[i];b.xy+=v*float(i%3);k=max(k,1.-length(p-b.xy)/(b.z*canopyR()));}
  return k;
}
// one of the two framing cherry trees: base x bx, dir 1 (left tree) or -1 (mirrored, right tree), v a variation
// offset. Returns rgb and a=1 where trunk, branches or blossoms are.
vec4 cherry(vec2 q,float bx,float dir,vec2 v){
  float lx=(q.x-bx)*dir/fsJ,fy=fyJ();
  if(lx<-.3||lx>.65) return vec4(0.);
  // canopy: overlapping blobs with ragged edges, made of blossom clumps that catch the light on top, darker toward the
  // underside, with dark crevices between clumps and a few gaps
  vec2 p=canopyP(q,bx,dir);
  float en=n2(q*vec2(28.,32.)+v*40.),bestK=-1.,lit=0.,bottom=1.;
  if(p.y>.5&&!WNT) for(int i=0;i<9;i++){ // (winter: bare, no canopy)
    vec3 b=BL[i];b.xy+=v*float(i%3);
    vec2 d=p-b.xy;float r=b.z*canopyR()*(.85+.3*en);
    float k=1.-length(d)/r;
    if(k>bestK){bestK=k;lit=clamp(.5+.5*d.y/r+.3*lightSide*lightK*d.x*dir/r,0.,1.);}
    bottom=min(bottom,b.y-b.z);
  }
  if(bestK>0.&&!WNT){
    // clumps: the nearest of jittered points on a grid (cellular), each lit from above
    vec2 cp=p/.075,ci=floor(cp),cc=vec2(0.);float d1=9.,d2=9.,ch=0.;
    for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){
      vec2 g=ci+vec2(i,j),o=g+.1+.8*vec2(hash21(g+v*7.),hash21(g+v*7.+3.1));
      float cs=hash21(g+v*7.+9.),d=length((cp-o)*vec2(1.,1.25))/(.7+.6*cs); // clumps of different sizes
      if(d<d1){d2=d1;d1=d;cc=o;ch=cs;}else if(d<d2)d2=d;
    }
    float seam=d2-d1,dy=cp.y-cc.y; // seam is small between clumps
    if(bestK<.18&&seam<.25&&dy<.1) return vec4(0.);     // ragged outline
    if(ch<.06&&seam<.35&&bestK<.6&&dy<0.) return vec4(0.); // a few gaps inside
    float clit=clamp(.5+.9*dy+.35*lightSide*lightK*(cp.x-cc.x)*dir,0.,1.);
    float under=smoothstep(bottom+.02,bottom+.25,p.y);  // the underside of the canopy is in shade
    float lv=.45*lit+.25*clit+.35*under-.1+(ch-.5)*.12+(hash21(floor(q*H)+v)-.5)*.1;
    if(seam<.12&&dy<-.15) lv-=.22;                      // shadow under each clump
    vec3 bc=lv<.28?vec3(.66,.42,.54):lv<.5?vec3(.84,.60,.71):lv<.72?vec3(.95,.78,.85):vec3(1.,.92,.94);
    if(AUT){ // momiji: crimson to scarlet, with clumps already turned orange (more of them on the right tree)
      float og=v.x>0.?smoothstep(.25,.9,ch):smoothstep(.5,1.,ch);
      bc=lv<.28?mix(vec3(.40,.07,.08),vec3(.52,.18,.07),og):lv<.5?mix(vec3(.62,.11,.10),vec3(.76,.33,.09),og):
        lv<.72?mix(vec3(.82,.20,.12),vec3(.92,.52,.14),og):mix(vec3(.97,.42,.20),vec3(1.,.72,.30),og);
      cK=bestK; // at night the leaves don't glow like the pale blossoms: only the lanterns' wash lights them
      return vec4(bc*mix(L,vec3(1.),.02)+bc*vec3(1.,.6,.45)*yoz*.5*(1.-smoothstep(.4,.9,q.y)),1.);
    }
    if(SUM){ // summer: deep green leaf, the sunlit tops a brighter yellow-green; dark at night like the maples
      bc=lv<.28?vec3(.06,.15,.08):lv<.5?vec3(.11,.25,.12):lv<.72?vec3(.19,.37,.16):vec3(.33,.52,.22);
      cK=bestK;
      return vec4(bc*mix(L,vec3(1.),.02)+bc*vec3(1.,.75,.5)*yoz*.4*(1.-smoothstep(.4,.9,q.y)),1.);
    }
    // yozakura: at night the lit lanterns below wash the blossoms warm pink, most on the lower branches
    cK=bestK;
    return vec4(bc*mix(L,vec3(1.),.08)+bc*vec3(1.,.55,.5)*yoz*(1.-smoothstep(.45,1.05,q.y)),1.);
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
      if(WNT&&i>0&&h>.06&&h<.94){ // winter: snow along the upper side of the branches (not the trunk or the joints)
        vec2 nb=normalize(vec2(-ba.y,ba.x));if(nb.y<0.) nb=-nb;
        if(nb.y>.45&&dot(dd,nb)>w*.25) tc=vec3(.86,.88,.95); // only branches that lean: a vertical one holds none
      }
      cK=-1.;
      return vec4(tc*L,1.);
    }
  }
  // winter: the bare crown. Each upper branch forks into three, and each of those into two finer twigs, at hashed
  // angles, tapering to a pixel; a little snow on the upper side of the thicker ones
  if(WNT&&p.y>.26){
    float px1=.6/(H*fsJ);
    for(int i=1;i<7;i++){
      vec2 a=SA[i].xy,d=SA[i].zw-a;float len=length(d);d/=len;
      for(int j=0;j<3;j++){
        float h=hash21(vec2(float(i),float(j))+v*7.),an=(float(j)-1.)*.55+(h-.5)*.4;
        vec2 d1=vec2(d.x*cos(an)-d.y*sin(an),d.x*sin(an)+d.y*cos(an)),a1=SA[i].zw,b1=a1+d1*len*(.55+.25*h);
        vec2 pa=p-a1,ba=b1-a1;float u=clamp(dot(pa,ba)/dot(ba,ba),0.,1.);vec2 dd=pa-ba*u;
        float w=max(mix(SW[i].y*.8,SW[i].y*.45,u),px1);
        if(length(dd)<w){cK=-1.;return vec4((dd.y>w*.3&&w>px1*1.5?vec3(.86,.88,.95):vec3(.15,.11,.10))*L,1.);}
        for(int k=0;k<2;k++){
          float h2=hash21(vec2(float(i*3+j),float(k))+v*3.),an2=(float(k)-.5)*.9+(h2-.5)*.4;
          vec2 d2=vec2(d1.x*cos(an2)-d1.y*sin(an2),d1.x*sin(an2)+d1.y*cos(an2)),a2=mix(a1,b1,.5+.45*float(k)),b2=a2+d2*len*(.35+.25*h2);
          pa=p-a2;ba=b2-a2;u=clamp(dot(pa,ba)/dot(ba,ba),0.,1.);
          if(length(pa-ba*u)<px1){cK=-1.;return vec4(vec3(.17,.12,.11)*L,1.);}
        }
      }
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
vec2 bridgeLamp(float sd){return vec2(BX+sd*BW*.975,BY+.018*fsJ+BA*.09+.026*fsJ+.009*fsJ);}

// the garden's showers: the engine's rainFall with streaks twice as long and lighter. At 30 fps a streak falls 7-11
// canvas pixels per frame, more than the engine's 6 px streak, so short streaks strobe in exports; these overlap
// from one frame to the next and read as falling rain
vec3 showers(vec2 q,vec3 col){
  float xs=q.x+q.y*(.18+.12*uWind);
  float colr=floor(xs*H);
  float h=hash21(vec2(colr,11.)+uSeed);
  float yy=fract(q.y*1.3+cyc(1.6+h*.8,1.)+h*9.);
  if(h<uRain*.3&&yy<.09) col=mix(col,mix(vec3(.35,.4,.5),vec3(.8,.85,.9),dayAmt),.3+.06*yy/.09);
  return col;
}

vec3 biomeScene(vec2 q){
  dawnH=smoothstep(.20,.245,uTod)*(1.-smoothstep(.31,.40,uTod))*(1.-uRain)*(1.-smoothstep(.9,1.4,uWind));
  hazeC=mix(skyH*1.05+.04,vec3(.93,.86,.90)*L,.5);
  if(AUT){ // autumn: a whiter mist that lingers longer into the morning
    dawnH=smoothstep(.20,.245,uTod)*(1.-smoothstep(.34,.45,uTod))*(1.-uRain)*(1.-smoothstep(.9,1.4,uWind));
    hazeC=mix(skyH*1.02+.05,vec3(.90,.89,.88)*L,.6);
  }
  if(SUM) hazeC=mix(skyH*1.04+.04,vec3(.86,.90,.96)*L,.5); // summer: a cool, pale morning mist
  if(WNT) hazeC=mix(skyH*1.02+.05,vec3(.88,.90,.95)*L,.55); // winter: a grey-blue mist
  BX=aspect*.5; BW=.27*fsJ; BA=.085*fsJ; BY=hy-(.08+.04*fsJ);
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
    // a sun or moon hidden behind a cherry canopy leaves no reflection: dim them for the water only
    float su=sunUp,mu=moonUp;
    float off=.07*(1.-fyJ());
    for(int i=0;i<2;i++){
      vec2 lp=i==0?sunP:moonP;lp.x-=uPan;
      float k=max(canopyK(lp,aspect*.06-off,1.,vec2(0.)),canopyK(lp,aspect*.95+off,-1.,vec2(.03,-.04)));
      float vis=WNT?1.:1.-smoothstep(-.12,.12,k); // bare winter trees hide nothing
      if(i==0) sunUp=mix(-.3,su,vis); else moonUp=mix(-.3,mu,vis);
    }
    vec3 r=world(rq,true);
    float disp=rq.x-q.x,iy=IY();
    if(q.y<iy){
      vec2 m=vec2(q.x+disp,2.*iy-q.y+(wWav-.5)*(iy-q.y)*.04);
      vec4 b=islet(m,0.);if(b.a==0.)b=islet(m,1.);r=mix(r,b.rgb,b.a);
      b=bridge(m);r=mix(r,b.rgb*.85,b.a);
    }
    if(q.y<RY){vec4 t=toro(vec2(q.x+disp,2.*RY-q.y));r=mix(r,t.rgb,t.a);}
    vec3 wb=mix(vec3(.02,.05,.07),vec3(.11,.26,.26),dayAmt); // jade
    wb=mix(wb,vec3(.36,.22,.26),twi*.4);
    if(AUT) wb=mix(mix(vec3(.02,.05,.07),vec3(.11,.26,.26),dayAmt),vec3(.40,.27,.16),twi*.4); // autumn: amber at sunset
    col=waterShade(r,wb,q);
    sunUp=su;moonUp=mu;
    if(WNT) col=waterIce(col,r,q,(hy-shore)-(.09+.1*fbm1(q.x*3.3+7.))); // winter: ice out from the near bank
    if(uRain>0.&&!WNT) col=waterRain(col,q);
    if(wDepth<.004) col=mix(col,col+.05,.6);
    // the lit lanterns: mirrored halos of the stone lantern and the bridge lanterns; the paper lanterns hang in front
    // of the water, so their light shows as warm shimmer on the water nearest the bank
    if(night>0.||on0>0.){
      vec2 tw=toroWin(),b1=bridgeLamp(-1.),b2=bridgeLamp(1.);
      float iy2=2.*IY();
      col+=LAMP*(on0*glow(q,vec2(tw.x,2.*RY-tw.y),70.)+on1*glow(q,vec2(b1.x,iy2-b1.y),90.)+on2*glow(q,vec2(b2.x,iy2-b2.y),90.))*.35;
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
    if(WNT){} // winter: nothing floats on the open water
    else if(SUM){ // summer: lotus pads in a few patches, anchored, with pink flowers held above them. Rows are spaced in
      // log depth, so a row's height on screen scales like a pad's size; each pad is drawn as a screen-space ellipse
      // around its projected center, so it stays round and level at any depth
      float lz=log(wZf)*1.9,cz=floor(lz),zr=exp((cz+.5)/1.9);
      vec2 c2=vec2(floor((q.x-aspect*.5)*zr*.6),cz);
      // patches cluster by the islets and toward the frame's edges, leaving open water under the bridge; none in the
      // nearest rows
      float px2=(c2.x+.5)/(zr*.6)+aspect*.5,near=max(max(exp(-pow((px2-IX(0.))/(.16*fsJ),2.)),exp(-pow((px2-IX(1.))/(.16*fsJ),2.))),smoothstep(aspect*.3,aspect*.08,min(px2,aspect-px2)));
      near*=1.-smoothstep(.35,.1,abs(px2-BX)/max(BW,.01))*.9;
      if(zr>4.&&n2(c2*vec2(.35,.6)+7.)*.6+near*.75>.57&&hash21(c2+71.)<.85){
        float zp=exp((cz+.5+(hash21(c2+5.)-.5)*.3)/1.9);
        vec2 pc=vec2((c2.x+.5+(hash21(c2+9.)-.5)*.4)/(zp*.6)+aspect*.5,hy+.025-1./zp);
        float rx=min((.13+.3*pow(hash21(c2+13.),1.5))/(zp*.6),.08),ry=rx*.3; // small to large pads
        if(rx*H>4.){
          vec2 d=(q-pc)/vec2(rx,ry);
          float a=atan(d.y,d.x)-hash21(c2+2.)*TAU;
          if(length(d)<1.&&abs(mod(a,TAU)-.2)>.2){ // a pad with its notch, its far half catching more sky
            float lv=step(.5,hash21(floor(q*H)+c2))*.15+(d.y>0.?.15:0.)+(length(d)>.8?.12:0.);
            col=mix(vec3(.09,.22,.11),vec3(.24,.44,.19),lv+.3)*L*(.9+.3*wWav);
          }
          if(hash21(c2+29.)<.3&&rx*H>6.){ // a flower on the larger pads: a bright pink cup on a short stem
            float fr=max(1.8/H,rx*.24);vec2 fc=pc+vec2(0.,ry*.3+fr*1.5);
            vec2 e=(q-fc)/vec2(fr,fr*.85);
            if(length(e)<1.) col=(e.y>.25?vec3(1.,.88,.92):e.y>-.35?vec3(1.,.52,.70):vec3(.86,.30,.50))*mix(L,vec3(1.),.08);
            else if(abs(q.x-pc.x)<.5/H&&q.y>pc.y&&q.y<fc.y) col=vec3(.16,.30,.13)*L;
          }
        }
      }
    }else
    if(!AUT){
    if(H/(.9*wZf*wZf)>4.&&hash21(ci+51.)<.22){
      vec2 f=fract(P)-.5-.6*(vec2(hash21(ci+3.),hash21(ci+8.))-.5);
      if(length(f)<.1) col=mix(col,vec3(.97,.84,.88)*L*.9,.85);
    }
    }else if(H/(.9*wZf*wZf)>4.&&hash21(ci+51.)<.3){ // autumn: maple and ginkgo leaves, a little larger
      vec2 f=fract(P)-.5-.6*(vec2(hash21(ci+3.),hash21(ci+8.))-.5);
      float lh=hash21(ci+17.);
      vec3 lc=lh<.45?vec3(.78,.18,.11):lh<.72?vec3(.90,.44,.14):lh<.88?vec3(.93,.76,.24):vec3(.50,.16,.10);
      if(length(f*vec2(1.,1.2))<.115) col=mix(col,lc*L*.9,.9);
    }
    // the rock under the stone lantern
    vec2 rd=(q-vec2(RX,RY))/vec2(.05*fsJ,.014*fsJ);
    if(length(rd)<1.&&q.y>RY-.006) col=mix(vec3(.24,.25,.22),vec3(.36,.38,.32),step(.5,n2(q*90.)))*L;
  }
  vec4 b=islet(q,0.);col=mix(col,b.rgb,b.a);
  b=islet(q,1.);col=mix(col,b.rgb,b.a);
  b=bridge(q);col=mix(col,b.rgb,b.a);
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
      vec3 g0=gc;
      if(hash21(floor(q*H)+7.3)>.94) gc=vec3(.96,.80,.86);
      if(AUT){ // autumn: grass going straw-gold, and fallen maple and ginkgo leaves, thickest along the water
        gc=q.y<.058&&q.y>.022?g0:mix(g0,vec3(.46,.42,.18),.4);
        float lh=hash21(floor(q*H)+7.3),lk=hash21(floor(q*H)+2.9);
        if(lh>.93-.05*smoothstep(shore-.025,shore,q.y)) gc=lk<.45?vec3(.70,.16,.10):lk<.75?vec3(.84,.40,.13):vec3(.88,.70,.22);
      }
      if(WNT){ // winter: snow, with a trodden path along the bank
        float sn=hash21(floor(q*H)+.7);
        gc=q.y<.058&&q.y>.022?mix(vec3(.64,.67,.76),vec3(.73,.75,.84),step(.5,sn)):mix(vec3(.82,.86,.95),vec3(.95,.96,1.),step(.45,sn));
      }
      if(SUM) gc=hash21(floor(q*H)+7.3)>.985&&!(q.y<.058&&q.y>.022)?vec3(.92,.90,.70):g0*vec3(.85,1.,.85); // a few clover flowers
      col=gc*L*.95;
    }
  }
  // winter: a camellia (tsubaki) on the bank, the season's one color: dark glossy leaves, red flowers, a cap of snow
  if(WNT){
    vec2 e=(q-vec2(aspect*.68,shore-.004))/(vec2(.1,.075)*fsJ);
    float rr=length(e)+.25*(n2(q*vec2(120.,140.))-.5);
    if(e.y>0.&&rr<1.){
      float hh=hash21(floor(q*H*.5)+3.);
      vec3 cc=mix(vec3(.05,.13,.08),vec3(.11,.24,.14),step(.55,hh+.3*e.y));
      if(hash21(floor(q*H*.5)+9.)<.11) cc=hash21(floor(q*H)+1.)<.25?vec3(1.,.74,.40):vec3(.80,.08,.12);
      if(rr>.74&&e.y>.42) cc=vec3(.90,.92,.98);
      col=cc*L;
    }
  }
  // string of paper lanterns on posts along the path
  float seg=SEGW,ytop=YTOP;
  vec3 pl=paperLantern(q.x);
  float pon=lampOn(5.+pl.z)*flick(5.+pl.z);
  if(q.y<shore&&pon>0.) col+=LAMP*pon*exp(-pow((q.x-pl.x)/.05,2.))*exp(-pow((q.y-.04)/.035,2.))*(WNT?.55:.3); // light on the path (brighter on snow)
  if(q.y<ytop+.01&&q.y>.05){
    float k=floor(q.x/seg),tt=fract(q.x/seg);
    // posts
    float pdx=min(tt,1.-tt)*seg;
    if(pdx<.0035&&q.y<ytop) col=vec3(.22,.15,.11)*L;
    if(pdx<.005&&q.y>=ytop&&q.y<ytop+.006) col=vec3(.15,.10,.08)*L;
    if(WNT&&pdx<.005&&q.y>=ytop+.003&&q.y<ytop+.009) col=vec3(.90,.92,.98)*L; // snow caps on the posts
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
  float off=.07*(1.-fyJ()); // in portrait the trunks stand partly outside the frame
  // rim light: only near the outline (cK small) is the neighbor toward the light worth testing. canA: canopy and
  // trunk coverage, which blocks the lighting pass's shafts
  vec4 ct=cherry(q,aspect*.06-off,1.,vec2(0.));col=mix(col,ct.rgb,ct.a);
  float canA=ct.a;
  if(rimK>0.&&ct.a>0.&&cK<.35&&cherry(q+rimD(vec2(q.x+uPan,q.y)),aspect*.06-off,1.,vec2(0.)).a==0.) col=rimLit(col,1.5);
  ct=cherry(q,aspect*.95+off,-1.,vec2(.03,-.04));col=mix(col,ct.rgb,ct.a);
  canA=max(canA,ct.a);
  if(rimK>0.&&ct.a>0.&&cK<.35&&cherry(q+rimD(vec2(q.x+uPan,q.y)),aspect*.95+off,-1.,vec2(.03,-.04)).a==0.) col=rimLit(col,1.5);
  if(WNT){ // winter, heavy snow: the midground softens too, and a second, offset pass of flakes thickens the fall
    float fog=smoothstep(.4,.75,uRain);
    if(fog>0.&&q.y>shore+.02) col=mix(col,mix(vec3(.10,.11,.15),vec3(.80,.83,.90),dayAmt),fog*.22);
  }
  if(uRain>0.) col=WNT?snowFall(q,col):showers(q,col);
  if(WNT&&uRain>.4) col=snowFall(q*1.13+vec2(.31,.17),col);
  // falling petals everywhere; gusts (hanafubuki) send clouds of them across; fewer in rain
  float gst=smoothstep(.6,1.3,uWind);
  float cloud=smoothstep(.45,.8,n2(vec2((q.x+uPan)*1.3-dcyc(.12,289.),q.y*1.8+cyc(.03,289.))));
  float pd=((.004+.008*gst)+gst*gst*.3*cloud)*(1.-.7*uRain);
  if(AUT) pd=((.004+.008*gst)+gst*gst*.1*cloud)*(1.-.7*uRain)*.7; // leaves: fewer than the petals, larger, and a gust
                                                                      // sends a flurry, not a blizzard
  if(SUM||WNT) pd=0.; // summer and winter: no petals
  // at night the petals catch the light, so they read as pale flecks: faint moonlight everywhere, warm lantern light
  // near the string (strongest around its height and the nearest lantern) and the pond's lanterns
  vec3 plit=vec3(.5,.52,.64)*night*(1.-.5*uCov)*(.6+.4*smoothstep(0.,.15,moonUp))
    +LAMP*(yoz*.8*exp(-abs(q.y-YTOP)*4.)+pon*glow(q,pl.xy,14.)*.8+(on1+on2)*.25*exp(-abs(q.y-BY)*6.))
    +vec3(1.,.6,.55)*yoz*.75*(1.-smoothstep(.45,1.05,q.y)); // the same warm wash as the lower blossoms
  if(AUT) plit*=.4; // leaves are darker than petals: they catch less of it, so a night gust doesn't read as sparks
  for(int k=0;k<3;k++){
    float fk=float(k),h,hc,a;
    if(tumble(q,k,gst,pd*(fk<.5?.4:fk<1.5?.8:1.),AUT?vec2(1.35,1.5):vec2(1.1,1.25),h,hc,a)){
      vec3 pc=hc<.5?vec3(.98,.84,.88):hc<.85?vec3(1.,.93,.95):vec3(.93,.68,.78);
      if(AUT) pc=hc<.42?vec3(.86,.20,.12):hc<.68?vec3(.95,.47,.15):hc<.86?vec3(.97,.80,.26):vec3(.58,.17,.11);
      pc*=.85+.15*sin(a*2.);
      vec3 pf=pc*max(L,vec3(.22))*mix(.6,1.,dayAmt);
      if(AUT) pf=pc*max(L,vec3(.09))*mix(.6,1.,dayAmt); // dark leaves at night, unless the lanterns or the moon light them
      col=mix(col,max(pf,pc*plit),.95);
    }
  }
  // summer nights: fireflies (hotaru) over the pond and along the bank
  if(SUM&&night>.05&&uRain<.2) col=fireflies(q,col,shore+.02,.2);
  // the lighting pass: shafts only where the canopies don't cover, thicker in the dawn haze; motes rarer than the lake's
  return lightPass(q,col,1.-.85*canA,dawnH*my,.35,vec4(8.,.42,.9,.25));
}
