// Mountain lake biome. Seasons: uSeason 0 summer, 1 autumn, 2 winter, 3 spring.
// autumn geese: (progress 0..1 across the screen, height above the horizon, direction +1 = to the right, birds; 0 = none)
uniform vec4 uGeese;
uniform float uBow; // spring: rainbow strength, 0..1, from JS (only as a shower clears)
bool WIN, AUT, SPR; // season, set from uSeason in biomeSetup()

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

void biomeSetup(){
  WIN=uSeason>1.5&&uSeason<2.5; AUT=uSeason>.5&&uSeason<1.5; SPR=uSeason>2.5;
  hy=aspect<1.?.42:.36;
}
void biomeLight(){
  if(AUT){L*=vec3(1.03,1.,.94);L=mix(L,vec3(1.12,.74,.5),twi*.2);} // autumn: warmer light, richer golden hour
  if(WIN){skyH=mix(skyH,vec3(dot(skyH,vec3(.33)))*vec3(.92,.97,1.08),.35);L*=vec3(.96,.98,1.04);}
  if(SPR){skyH=mix(skyH,vec3(.84,.90,.96)*(.3+.7*dayAmt),.2*dayAmt);L*=vec3(.99,1.01,.99);} // spring: soft, fresh light
}
