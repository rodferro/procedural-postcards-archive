float skyCl=0.; // how much cloud sky() drew over its last pixel (0 clear .. 1), for overlays such as the lake's rainbow
vec3 sky(vec2 q){
  skyCl=0.;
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
      cc=cc*(1.-uDark*.55)+uFlash*.45;c=mix(c,cc,m*(.75+.15*fk));skyCl=max(skyCl,m);
    }
  }
  // overcast blanket
  vec3 oc=mix(vec3(.07,.08,.11),vec3(.52,.55,.6),dayAmt)*(1.-uDark*.45)+uFlash*.5;
  c=mix(c,oc,smoothstep(.55,1.,uCov)*smoothstep(hy,hy+.4,q.y)*.8);
  skyCl=max(skyCl,smoothstep(.55,1.,uCov)*smoothstep(hy,hy+.4,q.y));
  return c;
}
