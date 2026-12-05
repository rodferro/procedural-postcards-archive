#version 300 es
precision highp float;
uniform vec2 uRes;
uniform float uTime, uTod, uSeed, uWind, uMoon, uCov, uRain, uDark, uFlash, uSeason, uDrift; // uSeason: the season, numbered by each biome
uniform float uCO[10]; // cloud drift offset per layer and fbm octave, already wrapped mod 289 in JS
// Export-only framing (both 0 on the live page): uPan shifts the distant scenery left by that many screen heights,
// uSpan is the width of the world the sun and moon cross (0 = this frame's width). A portrait Short uses the 16:9
// episode's world (uSpan 16/9) and pans to the peak, so sky, sun and light match the episode.
uniform float uPan, uSpan;
// Experimental curated palette (0 on the live page and in exports unless asked for): uPalette 0 is the per-channel
// quantize, 1 dithers between the two nearest of the uPalN palette colors, 2 takes the nearest, 3 is unquantized
// (for extracting palettes). The palette comes in OKLab (matching) and sRGB (output).
uniform float uPalette, uPalN;
uniform vec3 uPalLab[32], uPalRGB[32];
out vec4 outColor;

float H, hy, aspect, span, dayAmt, twi, night;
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

