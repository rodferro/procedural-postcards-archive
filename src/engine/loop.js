// ---------- engine: the live loop ----------
let last=performance.now(),t0=last;
let VIDEO=false;
const MOBILE=matchMedia('(pointer: coarse)').matches||!!navigator.userAgentData?.mobile;
function frame(now){
  if(VIDEO)return;
  requestAnimationFrame(frame);
  // 30 fps is plenty for this slow scene (and matches the video export). Falling rain moves about 9 canvas
  // pixels per frame at 30 fps, which strobes, so rain and lightning get 60 fps. The -4 ms absorbs rAF jitter.
  // On phones (coarse pointer) rain stays at 30 fps: 60 fps doubled the GPU load in exactly the scenes with the most
  // audio, and the main thread, which schedules the audio, fell behind.
  const fast=(cur.rain>.05&&!S.snow&&!MOBILE)||flash>.02;
  if(now-last<(fast?1000/60:1000/30)-4)return;
  const dt=Math.min(.1,(now-last)/1000);last=now;
  const t=(now-t0)/1000;
  if(live){const d=new Date();tod=(d.getHours()*3600+d.getMinutes()*60+d.getSeconds())/86400;dayCount=Math.floor(Date.now()/864e5);}
  else if(!reduce){tod+=dt/(lenIn.value*60);if(tod>=1){tod-=1;dayCount++;}}
  const tv=Math.round(tod*1440)%1440,ts=fmt(tod);
  if(document.activeElement!==todIn&&+todIn.value!==tv) todIn.value=tv;
  if(todOut.textContent!==ts) todOut.textContent=ts;
  stepWeather(dt,live?86400:lenIn.value*60);
  B.frame?.(t);
  const wind=windPin??windAt(reduce?0:t,cur.dark);
  sceneT=t;audioTick(dt,wind);
  drift+=wind*dt;
  if(glOK){
  gl.uniform2f(U.uRes,cv.width,cv.height);
  gl.uniform1f(U.uTime,reduce?0:t%TP);
  gl.uniform1f(U.uTod,tod);
  gl.uniform1f(U.uSeed,seedU());
  gl.uniform1f(U.uWind,wind);
  gl.uniform1f(U.uMoon,((dayCount%29.5)/29.5+.5)%1);
  B.setUniforms(t);
  gl.uniform1f(U.uSeason,S.id);gl.uniform1f(U.uDrift,reduce?0:drift%DP);gl.uniform1fv(U.uCO,cloudOff(reduce?0:drift));
  gl.uniform1f(U.uCov,cur.cov);gl.uniform1f(U.uRain,cur.rain);gl.uniform1f(U.uDark,cur.dark);gl.uniform1f(U.uFlash,Math.min(1,flash));gl.uniform1f(U.uLight,lightOn);
  gl.drawArrays(gl.TRIANGLES,0,3);
  }
}
requestAnimationFrame(frame);
window.__setTod=v=>{tod=v;};
window.__lighting=(on=true)=>{lightOn=on?1:0;};
