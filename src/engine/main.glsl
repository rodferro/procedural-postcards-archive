void main(){
  H=uRes.y; aspect=uRes.x/uRes.y;
  SO=floor(fract(vec2(uSeed*.1234,uSeed*.5678))*40.)+.5;
  vec2 q=gl_FragCoord.xy/H;
  biomeSetup(); // the biome's season flags and horizon height hy

  float a=(uTod-.25)*6.2831853;
  sunUp=sin(a); moonUp=-sunUp;
  span=uSpan>0.?uSpan:aspect;
  sunP=vec2(span*(.5-.42*cos(a)),hy+sunUp*.55*(1.-hy)*1.25);
  moonP=vec2(span*(.5+.42*cos(a)),hy+moonUp*.5*(1.-hy)*1.2);
  dayAmt=smoothstep(-.12,.28,sunUp);
  twi=exp(-pow((sunUp-.02)/.16,2.));
  night=1.-smoothstep(-.22,.02,sunUp);
  twi*=1.-uDark*.8;
  // Light comes from the sun by day and the moon (always opposite it) by night. Strength fades to 0 at that
  // handoff and as the light passes overhead, so shading crossfades instead of flipping sides in one frame.
  // The shadow test itself stays a diagonal cast toward the light.
  float lx=clamp((sunP.x-span*.5)/(span*.1),-1.,1.)*(2.*smoothstep(.03,.3,dayAmt)-1.);
  lightSide=lx<0.?-1.:1.; lightK=abs(lx);

  skyZ=mix(vec3(.02,.03,.09),vec3(.22,.46,.84),dayAmt);
  skyZ=mix(skyZ,vec3(.27,.24,.48),twi*.55);
  skyH=mix(vec3(.07,.09,.19),vec3(.66,.82,.95),dayAmt);
  skyH=mix(skyH,vec3(1.,.56,.32),twi*.85);
  L=mix(vec3(.20,.25,.42),vec3(1.),dayAmt);
  L=mix(L,vec3(1.05,.72,.55),twi*.5);
  biomeLight(); // the biome's seasonal tint of sky and light, before the weather greys it
  vec3 grey=mix(vec3(.05,.06,.08),vec3(.46,.5,.56),dayAmt);
  skyZ=mix(skyZ,grey*.85,uDark);skyH=mix(skyH,grey*1.1,uDark);
  L*=1.-uDark*.4;
  skyZ+=uFlash*vec3(.5,.55,.7);skyH+=uFlash*vec3(.6,.65,.8);L+=uFlash*.6;

  lightSetup(); // the lighting pass's per-frame values (all 0 with uLight off)
  vec3 col=biomeScene(q);

  // pixel-art palette: per-channel quantize with ordered dither
  const float B[16]=float[16](0.,8.,2.,10.,12.,4.,14.,6.,3.,11.,1.,9.,15.,7.,13.,5.);
  ivec2 ip=ivec2(mod(gl_FragCoord.xy,4.));
  float d=(B[ip.x+ip.y*4]+.5)/16.;
  col=pow(clamp(col,0.,1.),vec3(1./1.1));
  float lv=13.;
  col=floor(col*lv+d)/lv;
  outColor=vec4(col,1.);
}
