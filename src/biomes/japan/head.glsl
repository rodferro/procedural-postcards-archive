// Japanese garden biome. Seasons: uSeason 0 spring.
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

// five-story pagoda, p relative to the center of its base. Returns 0 none, 1 roof, 2 wall, 3 trim under a roof,
// 4 stone base, 5 spire, 6 window. Every story is a wall section under a roof with deep, upturned eaves, each
// narrower and a little lower than the one below; a stone platform under it, a ringed spire (sorin) on top.
const float PB=.008; // height of the stone platform
float pagH(float i){return .031-.0018*i;}                  // story height
float pagY(float i){return PB+.031*i-.0009*i*(i-1.);}       // story bottom (sum of the heights below)
float pagoda(vec2 p){
  float ax=abs(p.x);
  if(p.y<0.||ax>.042||p.y>.24) return 0.;
  if(p.y<PB) return ax<(p.y<PB*.5?.032:.027)?4.:0.;
  float top=pagY(5.);
  if(p.y<top){
    float i=min(floor((p.y-PB)/.031),4.);
    if(p.y<pagY(i)) i-=1.;                                 // stories shrink, so step back when below this one
    float h=pagH(i),ly=p.y-pagY(i);
    float bw=.0155-.0019*i,rw=.036-.0036*i,u=ax/rw;          // wall and eave half widths
    // roof: concave slope from the next wall out to the eave, whose underside curls up into a tip at the corners
    float yb=h*(.52+.34*pow(max(u-.72,0.)/.3,2.)),yt=max(h*(.64+.36*pow(max(1.-u,0.),1.7)),h*(.6+.3*smoothstep(.8,1.,u)));
    if(u<1.06&&ly>=yb&&ly<=yt) return 1.;
    if(u<1.&&ly>=yb-1.1/H&&ly<yb) return 3.;              // light trim along the eave
    if(ax<bw&&ly<yb){
      if(i==1.&&ax<.0035&&ly>h*.12&&ly<h*.4) return 6.;    // one window
      return 2.;
    }
    return 0.;
  }
  float ys=p.y-top; // spire: a mast with nine rings and a jewel
  if(ys<.004) return ax<.006?1.:0.;
  if(ys<.062) return ax<.0012+.4/H||(ys>.008&&ys<.05&&ax<.0034&&fract((ys-.008)/.0047)<.4)?5.:0.;
  return length(vec2(ax,ys-.065))<.0032?5.:0.;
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
  hy=aspect<1.?.50:.44;
  fsJ=clamp(aspect/1.6,.5,1.);
}
// spring: a pastel lavender-pink horizon and softer, slightly warm light
void biomeLight(){
  skyH=mix(skyH,vec3(.95,.82,.88)*(.25+.75*dayAmt),.28*dayAmt+.12*twi);
  skyZ=mix(skyZ,skyZ*vec3(1.03,.97,1.03)+.025,.6*dayAmt);
  L*=vec3(1.02,.98,1.);
}
