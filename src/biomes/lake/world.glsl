vec3 world(vec2 q,bool refl){
  float sx=q.x; q.x+=uPan; // world coordinates from here on; birds stay in screen space (sx)
  // terrain first; the sky is only computed where neither the hills nor the far range cover it
  vec3 c;
  float fh=farH(q.x),mh=midH(q.x);
  if(q.y<mh){
    float g=fbm2(q*vec2(40.,60.));
    vec3 hill=mix(vec3(.14,.24,.22),vec3(.19,.30,.25),step(.5,g));
    if(WIN&&g>.33) hill=mix(vec3(.74,.79,.88),vec3(.86,.9,.97),step(.5,g));
    if(SPR) hill=mix(vec3(.17,.30,.20),vec3(.24,.38,.24),step(.5,g)); // spring: fresh green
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
    if(SPR) snowL=hy+.19+.03*n1(q.x*9.)-.05*pow(n1(q.x*31.+2.),3.); // spring: halfway, streaking down the gullies as it melts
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
        // spring: the same larches in fresh light-green needles
        if(SPR&&hash21(vec2(ci,fr+9.))<.35){
          if(hash21(floor(q*H)+ci*.37)<.25) continue;
          tc=mix(vec3(.36,.52,.20),vec3(.56,.74,.30),lf);
        }
        c=mix(tc*L,skyH,fr<.5?.2:.08);
        if(rimK>0.&&!refl&&pine(q+rimD(q),vec2(cx,hy-.002),th,th*.32,ci+fr*99.,.0025)==0.) c=rimLit(c,fr<.5?.3:.4); // lit edge (faint: these trees are only a few pixels wide)
      }
    }
  }
  // spring: a rainbow while a shower starts or ends in sunshine, on the far side from the sun (drawn in the world, so
  // the lake reflects it)
  // spring: a rainbow opposite the sun as a shower clears (uBow, from JS), mixed over the sky band by band, red outermost
  if(SPR&&!refl&&uBow>0.&&sunUp>.04&&q.y>hy){
    float bk=uBow*smoothstep(.04,.2,sunUp)*(1.-smoothstep(.55,.8,sunUp));
    vec2 bc=vec2(span*.5+(span*.5-sunP.x)*.35,hy-.1-sunUp*.3);
    float br=min(.6,span*.75),bw=br*.13,d=length(q-bc)-br; // narrower in portrait, clear of the sun; 7 bands over bw
    float el=clamp((q.y-bc.y)/(br+.001),0.,1.); // 1 at the apex, toward 0 at the ends
    float k=bk*smoothstep(.45,1.,el)*smoothstep(hy,hy+.08,q.y)*(1.-skyCl); // fades toward its ends and over clouds
    if(d>0.&&d<bw){
      int i=int(floor((1.-d/bw)*7.)); // 0 red (outer) .. 6 violet (inner)
      vec3 bcol=i==0?vec3(1.,.06,.04):i==1?vec3(1.,.48,.02):i==2?vec3(1.,.86,.0):i==3?vec3(.15,.85,.20):i==4?vec3(.15,.40,1.):i==5?vec3(.30,.15,.70):vec3(.65,.20,.90);
      c=mix(c,bcol*L,.6*k); // a mix, not an add: red stays red over the blue sky
    }else if(d<0.&&d>-.08) c+=vec3(.035)*k*(1.+d/.08); // a slightly brighter sky inside the arc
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
