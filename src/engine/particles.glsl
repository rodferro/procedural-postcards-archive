// ---- tumbling flakes (leaves, petals): layer k (0 far, 2 near) of a field that falls, flutters and swirls with the
// gusts gst and drifts with the wind (wrapped offsets, like the snow). A cell holds a flake when its hash h < dens;
// sz scales its length and width. On a hit returns true with h, a color hash hc and the tumbling angle a.
bool tumble(vec2 q,int k,float gst,float dens,vec2 sz,out float h,out float hc,out float a){
  float fk=float(k),sc=120.-fk*35.;
  vec2 sp=q*sc;
  sp.y+=cyc((.035+fk*.025)*sc,289.);
  sp.x+=dcyc((.07+fk*.05)*sc,289.)+sin(cyc(1.3,TAU)+sp.y*(TAU*8./289.)+fk*2.)*.35
       +sin(cyc(.37,TAU)+sp.y*(TAU*3./289.)+fk)*(.3+1.2*gst);
  vec2 ci=mod(floor(sp),289.);
  h=hash21(ci+fk*23.+uSeed+.5);
  hc=0.; a=0.;
  if(h>=dens) return false;
  vec2 d=(fract(sp)-.5-.3*(vec2(hash21(ci+5.),hash21(ci+11.))-.5))*H/sc; // canvas pixels from the flake
  a=cyc(1.+floor(hash21(ci+13.)*4.)*.5,TAU)+h*977.; // tumbling angle; four speeds, picked per flake
  vec2 r=vec2(cos(a),sin(a));
  if(abs(dot(d,r))<(fk<1.5?.9:1.5)*sz.x&&abs(dot(d,vec2(-r.y,r.x)))<.55*sz.y){hc=hash21(ci+fk*7.+2.);return true;}
  return false;
}
