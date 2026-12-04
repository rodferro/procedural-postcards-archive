// precipitation drawn over a biome's foreground: col is the color so far
// falling rain: slanted streaks, more of them the heavier the rain
vec3 rainFall(vec2 q,vec3 col){
  float xs=q.x+q.y*(.18+.12*uWind);
  float colr=floor(xs*H);
  float h=hash21(vec2(colr,11.)+uSeed);
  float yy=fract(q.y*1.3+cyc(1.6+h*.8,1.)+h*9.);
  if(h<uRain*.3&&yy<.045) col=mix(col,mix(vec3(.35,.4,.5),vec3(.8,.85,.9),dayAmt),.45);
  return col;
}
// falling snow: three depth layers drifting with the wind
vec3 snowFall(vec2 q,vec3 col){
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
  return col;
}
