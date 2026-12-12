// winter: a snow-laden conifer, d from the middle of its base, h its height, w its half width at the base. Returns 0
// none, 1 dark needles, 2 snow lying on the upper side of a tier
float conifer(vec2 d,float h,float w){
  float t=d.y/h;
  if(t<0.||t>1.) return 0.;
  float ft=fract(t*3.+.2),wd=w*(1.-t)*(.6+.4*(1.-ft));
  if(abs(d.x)>wd) return 0.;
  return ft>.78?2.:1.;
}
// winter woods: rows of conifers in clumps (mask), dark masses with white tops; the snow color elsewhere
vec3 snowWood(vec2 q,float lf,vec3 snow,float mask){
  if(mask<.5) return snow;
  vec2 cs=vec2(.02,.026),cp=q/cs,ci=floor(cp);
  cp.x+=.5*mod(ci.y,2.);ci.x=floor(cp.x); // staggered rows
  for(int r=0;r<2;r++){
    vec2 c=vec2(floor(cp.x-.5*mod(ci.y-float(r),2.)+.5*mod(ci.y,2.)),ci.y-float(r));float hh=hash21(mod(c,289.)+3.);
    vec2 cq=vec2(cp.x-.5*mod(ci.y,2.)+.5*mod(c.y,2.),cp.y);
    float k=conifer((cq-c-vec2(.5+(hh-.5)*.3,0.))*cs,cs.y*(1.4+.5*hh),cs.x*.6);
    if(k>0.) return k>1.5?snow:mix(vec3(.05,.10,.08),vec3(.10,.17,.12),lf);
  }
  return mix(vec3(.10,.14,.13),vec3(.18,.22,.20),lf); // the shadowed floor between the trunks
}
vec3 world(vec2 q,bool refl){
  q.x+=uPan; // world coordinates
  vec3 c;
  float hh=hillJ(q.x),ch=cone(q.x);
  if(q.y<hh){
    // hills: fresh greens with pink drifts of distant cherry trees
    float g=fbm2(q*vec2(36.,54.));
    vec3 hill=mix(vec3(.25,.40,.25),vec3(.33,.49,.29),step(.5,g));
    if(.65*n2(q*vec2(16.,26.)+vec2(5.,2.))+.35*n2(q*vec2(41.,60.))>.58) hill=mix(vec3(.80,.58,.66),vec3(.92,.74,.80),step(.5,g));
    if(AUT){ // autumn: a patchwork of maple reds, oranges and ginkgo gold among the evergreens
      float pk=.65*n2(q*vec2(14.,22.)+vec2(3.,7.))+.35*n2(q*vec2(38.,55.)+1.);
      vec3 a=pk<.36?vec3(.20,.30,.20):pk<.5?vec3(.58,.17,.12):pk<.62?vec3(.72,.34,.13):pk<.7?vec3(.78,.62,.20):vec3(.55,.26,.14);
      hill=a*mix(.85,1.08,step(.5,g));
    }
    if(SUM){ // summer: deep, dense greens; sunlit slopes lighter, shaded ones and the forest at the foot darker
      float pk=n2(q*vec2(14.,22.)+vec2(3.,7.));
      hill=(pk<.45?vec3(.11,.24,.13):vec3(.16,.32,.16))*mix(.85,1.1,step(.5,g));
      float lf=litF(hillJ(q.x+lightSide*.03)<q.y+.006);
      hill*=mix(.72,1.3,lf)*mix(.7,1.,smoothstep(hy,hy+.03,q.y));
    }
    if(WNT){ // winter: snow-covered hills, lit by slope, with clumps of snow-laden conifers
      float lf=litF(hillJ(q.x+lightSide*.03)<q.y+.006);
      hill=snowWood(q,lf,mix(vec3(.66,.71,.82),vec3(.88,.91,.98),lf),step(.52,n2(q*vec2(3.5,6.)+vec2(5.,1.))));
    }
    c=mix(hill*L,skyH,SUM?.2+uDark*.3:.3+uDark*.3);
  }else if(q.y<ch){
    float lf=litF(cone(q.x+lightSide*.03)<q.y+.015);
    vec3 rock=mix(vec3(.34,.37,.52),vec3(.47,.50,.65),lf);
    float sl=hy+.19+.04*(fbm1(q.x*11.)-.5)-.06*pow(n1(q.x*34.+3.),3.); // ragged snowline, with streaks down the gullies
    if(AUT) sl+=.035; // only the first snow on the summit
    if(WNT){ // winter: snow all the way down, to a belt of snow-laden forest at the foot
      sl=-9.;
      if(q.y<hy+.06+.025*fbm1(q.x*6.+2.)) rock=snowWood(q,lf,mix(vec3(.72,.76,.88),vec3(.96,.96,1.),lf),1.);
    }
    if(SUM){ // no snow; forest climbing the lower slopes
      sl=9.;
      if(q.y<hy+.085+.03*fbm1(q.x*7.+5.)) rock=mix(vec3(.18,.29,.20),vec3(.26,.38,.25),lf);
    }
    if(q.y>sl) rock=mix(vec3(.72,.76,.88),vec3(.96,.96,1.),lf);
    c=mix(rock*L,skyH,SUM?.3+uDark*.4:.42+uDark*.4); // summer: less veiled, so it holds against the pale sky
    if(SUM&&q.y>ch-1.5/H) c=mix(c,rock*L*1.25,.5*dayAmt); // a lit skyline
  }else{c=sky(q);if(AUT) c=bigMoon(q,c);}
  // pagoda on the left hill
  float px=pagX();
  vec2 pp=q-vec2(px,hillJ(px)-.008);
  if(pp.y>0.&&pp.y<.18){
    float pm=pagoda(pp);
    if(pm>0.){
      vec3 pc=pm<1.5?vec3(.13,.11,.14):pm<2.5?vec3(.50,.20,.16)*mix(.7,1.,litF(pp.x*lightSide>0.)):pm<3.5?vec3(.80,.74,.62):
        pm<4.5?vec3(.42,.40,.38):pm<5.5?vec3(.27,.21,.13):pm<6.5?vec3(.12,.08,.07):vec3(.06,.05,.06);
      if(WNT&&pm<1.5) pc=mix(vec3(.70,.74,.84),vec3(.92,.94,1.),litF(pp.x*lightSide>0.)); // snow on the roofs
      c=mix(pc*L,skyH,.26+uDark*.3);
      if(pm>5.5&&pm<6.5) c+=LAMP*lampOn(4.5)*flick(4.5)*.9;             // the window lights with the torii lanterns
      if(rimK>0.&&!refl&&pagoda(pp+rimD(q))==0.) c=rimLit(c,1.4);           // lit edge
    }
  }
  // trees along the far bank, green and pink
  // winter: a dense row of snow-laden conifers instead
  if(WNT&&q.y<hy+.045&&q.y>hy-.003) for(int o=-1;o<=1;o++){
    float w=.014,ci=floor(q.x/w)+float(o);
    if(n1(ci*.17+8.)<.18) continue;
    float hh=hash21(vec2(ci,5.)),k=conifer(q-vec2((ci+.5+(hh-.5)*.4)*w,hy-.002),.022+.02*hh,.010+.004*hh);
    if(k>0.){c=mix((k>1.5?mix(vec3(.72,.76,.86),vec3(.92,.94,1.),litF((q.x-(ci+.5)*w)*lightSide>0.)):vec3(.06,.12,.09))*L,skyH,.1+uDark*.3);break;}
  }
  if(!WNT&&q.y<hy+.07&&q.y>hy-.003) for(int o=-1;o<=1;o++){
    float w=.024,ci=floor(q.x/w)+float(o);
    if(n1(ci*.17+8.)<.3) continue;
    float rr=(.009+.012*hash21(vec2(ci,5.)))*(.6+.4*smoothstep(.3,.7,n1(ci*.21+3.)));
    vec2 cc=vec2((ci+.5+(hash21(vec2(ci,4.))-.5)*.5)*w,hy+rr*.95+.004);
    vec2 dd=(q-cc)*vec2(1.,1.15);
    if(length(dd)<rr*(.85+.3*n2(q*160.+ci))){
      float lf=litF(dd.x*lightSide+dd.y*.5>0.);
      vec3 tc=hash21(vec2(ci,6.))<.45?mix(vec3(.80,.56,.64),vec3(.95,.77,.83),lf):mix(vec3(.18,.31,.20),vec3(.28,.45,.27),lf);
      if(AUT){ // maples, a few ginkgos (gold) and some evergreens
        float tk=hash21(vec2(ci,6.));
        tc=tk<.42?mix(vec3(.60,.13,.10),vec3(.84,.26,.14),lf):tk<.62?mix(vec3(.74,.34,.12),vec3(.93,.52,.18),lf):
          tk<.78?mix(vec3(.80,.64,.16),vec3(.97,.84,.30),lf):mix(vec3(.18,.31,.20),vec3(.28,.45,.27),lf);
      }
      if(SUM) tc=hash21(vec2(ci,6.))<.5?mix(vec3(.06,.15,.08),vec3(.13,.27,.13),lf):mix(vec3(.10,.22,.12),vec3(.20,.36,.18),lf);
      c=mix(tc*L,skyH,(SUM?.08:.16)+uDark*.3);
    }else if(abs(q.x-cc.x)<.0014&&q.y<cc.y) c=mix(vec3(.18,.13,.11)*L,skyH,.2);
  }
  // torii on the far bank, flanked by two small stone lanterns
  float tx=span*(aspect<1.?.78:.64);
  float tk=torii(q-vec2(tx,hy-.002),.95);
  if(tk>0.){
    c=mix((tk>1.5?(WNT?vec3(.90,.92,.98):vec3(.09,.08,.08)):vec3(.80,.23,.13))*L,skyH,.12); // winter: snow on the top beam
    if(rimK>0.&&!refl&&torii(q+rimD(q)-vec2(tx,hy-.002),.95)==0.) c=rimLit(c,.85);
  }
  for(int i=0;i<2;i++){
    vec2 lp=q-vec2(tx+(float(i)*2.-1.)*.05,hy-.002);
    if(abs(lp.x)<.0016&&lp.y>0.&&lp.y<.016) c=mix(vec3(.45,.44,.42)*L,skyH,.2);
    float on=lampOn(3.+float(i))*flick(3.+float(i));
    if(abs(lp.x)<.0032&&lp.y>=.016&&lp.y<.024){c=mix(vec3(.50,.49,.46)*L,skyH,.2);if(abs(lp.x)<.0018) c+=LAMP*on*.9;}
    if(abs(lp.x)<.0055-(lp.y-.024)*.4&&lp.y>=.024&&lp.y<.029) c=mix((WNT?vec3(.88,.90,.96):vec3(.38,.37,.36))*L,skyH,.2);
    if(on>0.) c+=LAMP*on*glow(lp,vec2(0.,.02),140.)*.45;
  }
  // pastel haze over the far bank, thicker at dawn
  c=mix(c,hazeC,exp(-pow((q.y-hy)/.06,2.))*((SUM?.12:.24)+.4*dawnH));
  // summer: heat haze, a pale veil over the distance that rises with the day and thins in rain
  if(SUM) c=mix(c,hazeC,exp(-(q.y-hy)/.18)*.12*dayAmt*(1.-.6*uRain));
  // autumn morning: banks of valley mist drifting across the foot of the hills and the massif's lower slopes
  if(AUT&&dawnH>0.) for(int k=0;k<2;k++){
    float fk=float(k),my=hy+.035+fk*.06+.012*(fbm1(q.x*2.3+fk*7.)-.5);
    float band=exp(-pow((q.y-my)/(.022+fk*.008),2.));
    if(band<.02) continue;
    float wn=.6*n2(vec2(q.x*(3.5+fk*2.)+dcyc(.012+fk*.008,289.)+fk*5.,q.y*24.))+.4*n2(vec2(q.x*9.+dcyc(.03,289.),q.y*50.+fk));
    c=mix(c,hazeC*1.04,dawnH*band*smoothstep(.3,.7,wn)*(.85-fk*.25));
  }
  // winter, heavy snow: the distance fades toward white
  if(WNT) c=mix(c,mix(vec3(.10,.11,.15),vec3(.80,.83,.90),dayAmt)*(1.-uDark*.3),smoothstep(.4,.75,uRain)*.6);
  return c;
}
