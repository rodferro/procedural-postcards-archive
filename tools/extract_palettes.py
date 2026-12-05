"""Experimental: derive curated palettes from the scenes themselves and write src/engine/palettes.js.

For each biome and season it renders unquantized frames (palette mode raw) over a whole day in each weather, at
16:9 and portrait, bins their colors, and runs k-means in OKLab: one 32-color palette for the whole day ("fixed")
and a 32-color palette per key time of day ("tod": night, twilight, dawn, day, golden hour, dusk; see PAL_KEYS in
src/engine/palette.js). Bins are weighted by their pixel count to the power --weight (default .35), so small bright details
(lanterns, fire, the sun) keep colors of their own instead of losing them all to sky and water.
Anchors (ANCHORS below) keep small saturated details: the bridge, lanterns, cabin, greens and blossoms.
The result is a starting point to hand-tune: the file is plain hex colors."""
import argparse, asyncio, json, sys, time
from pathlib import Path
import build
from playwright.async_api import async_playwright
from scene import LAUNCH_ARGS, PAGE, BIOMES, ROOT

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--seed", type=int, default=1187, help="world to sample (default: 1187)")
ap.add_argument("--fixed", type=int, default=32, help="colors in the whole-day palette (default: 32)")
ap.add_argument("--tod", type=int, default=32, help="colors in each time-of-day palette (default: 32)")
ap.add_argument("--weight", type=float, default=.35, help="exponent on each color bin's pixel count: 1 weights by area, "
                "lower gives rare colors (greens, lanterns, fire) more say (default: .35)")
ap.add_argument("--only", help="just this biome-season, e.g. lake-winter (others keep their current palettes)")
args = ap.parse_args()

OUT = ROOT / "src" / "engine" / "palettes.js"
WEATHER = [("clear", 2), ("cloudy", 1), ("rain", 1), ("storm", 1)]  # (state, weight)
# key windows (time of day) for the tod palettes; 'all' (the whole day) feeds the fixed palette
WINDOWS = {"night": [(.82, 1.), (0., .18)], "twilight": [(.2, .236), (.764, .8)], "dawn": [(.238, .266)], "day": [(.3, .69)],
           "golden": [(.7, .73)], "dusk": [(.734, .762)]}

# Anchor colors k-means keeps, per biome: [name, [hue from, to] (OKLab degrees), [chroma min, max], [lightness min, max],
# how many]. Found again at every key time from the pixels in range (see anchors() below).
# (the lake's hills read teal-grey through the haze, hue 190-205, so its greens reach further toward blue)
ANCHORS = {
    "lake": [["cabin brown", [35, 70], [.025, .09], [.18, .55], 2], ["window gold", [60, 100], [.08, 1], [.62, 1], 1],
             ["green", [115, 210], [.025, 1], [0, 1], 3]],
    "japan": [["vermilion", [20, 45], [.05, 1], [0, .6], 1], ["lantern gold", [55, 95], [.08, 1], [.62, 1], 1],
              ["green", [115, 170], [.03, 1], [0, 1], 3], ["blossom pink", [340, 20], [.04, 1], [.6, 1], 2]],
}

JS = r"""
(() => {
const srgbLin=c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4, linSrgb=c=>c<=.0031308?12.92*c:1.055*c**(1/2.4)-.055;
const toLab=(r,g,b)=>{r=srgbLin(r);g=srgbLin(g);b=srgbLin(b);
  const l=Math.cbrt(.4122214708*r+.5363325363*g+.0514459929*b),m=Math.cbrt(.2119034982*r+.6806995451*g+.1073969566*b),
    s=Math.cbrt(.0883024619*r+.2817188376*g+.6299787005*b);
  return [.2104542553*l+.7936177850*m-.0040720468*s,1.9779984951*l-2.4285922050*m+.4505937099*s,.0259040371*l+.7827717662*m-.8086757660*s];};
const fromLab=([L,a,b])=>{const l=(L+.3963377774*a+.2158037573*b)**3,m=(L-.1055613458*a-.0638541728*b)**3,s=(L-.0894841775*a-1.2914855480*b)**3;
  return [4.0767416621*l-3.3077115913*m+.2309699292*s,-1.2684380046*l+2.6097574011*m-.3413193965*s,-.0041960863*l-.7034186147*m+1.7076147010*s]
    .map(c=>Math.round(255*Math.min(1,Math.max(0,linSrgb(Math.max(0,c))))));};
window.__P={hist:{},
  // render the samples [[t, w, h, [buckets]], ...] from V (raw mode) and add their 6-bit colors to the buckets
  sample(samples,weight){
    for(const [t,w,h,bks] of samples){
      const s=atob(V.frames(Math.round(t*10),Math.round(t*10)+1,10,w,h));
      for(const b of bks)this.hist[b]??=new Float64Array(1<<18);
      for(let i=0;i<s.length;i+=3){const k=(s.charCodeAt(i)>>2)<<12|(s.charCodeAt(i+1)>>2)<<6|s.charCodeAt(i+2)>>2;
        for(const b of bks)this.hist[b][k]+=weight;}
    }
  },
  // anchors: colors k-means must keep. Each spec [name, [hue from, to] (OKLab degrees, may wrap), [chroma min, max],
  // [lightness min, max], n] takes the bins in that range and splits them into n equal lightness spans; each
  // anchor is the mean of the more saturated half of its group, so it follows the light (the bridge at night is the
  // lantern-lit red, not the daytime vermilion). Ranges with almost no pixels give no anchor.
  anchors(P,R,specs){
    let tot=0;for(const r of R)tot+=r;
    const out=[],names=[];
    for(const [name,[h0,h1],[c0,c1],[l0,l1],n] of specs){
      const sel=[];
      for(let i=0;i<P.length;i++){const [L,a,b]=P[i],c=Math.hypot(a,b),h=(Math.atan2(b,a)*180/Math.PI+360)%360;
        if(c>=c0&&c<=c1&&L>=l0&&L<=l1&&(h0<=h1?h>=h0&&h<=h1:h>=h0||h<=h1))sel.push([L,c,i]);}
      let sw=0;for(const [,,i] of sel)sw+=R[i];
      if(sw<tot*2e-4)continue;
      sel.sort((x,y)=>x[0]-y[0]);
      // equal lightness spans between the 2nd and 98th percentile, so a few bright greens aren't outvoted by dark ones
      let acc=0,lo=sel[0][0],hi=sel[sel.length-1][0];
      for(const e of sel){const a=acc/sw;if(a<=.02)lo=e[0];if(a<=.98)hi=e[0];acc+=R[e[2]];}
      const groups=Array.from({length:n},()=>[]);
      for(const e of sel)groups[Math.max(0,Math.min(n-1,Math.floor((e[0]-lo)/Math.max(hi-lo,1e-6)*n)))].push(e);
      groups.forEach((grp,gi)=>{
        if(!grp.length)return;
        const bc=[...grp].sort((x,y)=>y[1]-x[1]);let gw=0;for(const e of bc)gw+=R[e[2]];
        let w=0;const m=[0,0,0];
        for(const e of bc){const r=R[e[2]],p=P[e[2]];m[0]+=p[0]*r;m[1]+=p[1]*r;m[2]+=p[2]*r;w+=r;if(w>=gw/2)break;}
        out.push(m.map(v=>v/w));names.push(n>1?name+' '+(gi+1):name);});
    }
    return [out,names];
  },
  // weighted k-means (k-means++ start, seeded) in OKLab, with the anchors held fixed; returns hex colors, anchors
  // first, the rest sorted by lightness
  kmeans(bucket,K,EXP,specs){
    const H=this.hist[bucket],P=[],W=[],R=[];
    for(let k=0;k<H.length;k++)if(H[k]>0){P.push(toLab(((k>>12)*4+2)/255,((k>>6&63)*4+2)/255,((k&63)*4+2)/255));W.push(H[k]**EXP);R.push(H[k]);}
    let s=12345;const rnd=()=>{s=s+0x6D2B79F5|0;let x=Math.imul(s^s>>>15,1|s);x=x+Math.imul(x^x>>>7,61|x)^x;return((x^x>>>14)>>>0)/4294967296;};
    const n=P.length,D=new Float64Array(n).fill(Infinity),d2=(a,b)=>(a[0]-b[0])**2+(a[1]-b[1])**2+(a[2]-b[2])**2;
    const [anc,names]=this.anchors(P,R,specs||[]),nA=anc.length,C=anc.map(c=>c.slice());
    if(!nA){let tw=0;for(const w of W)tw+=w;let r=rnd()*tw,i0=0;while(i0<n-1&&r>W[i0]){r-=W[i0];i0++;}C.push(P[i0].slice());}
    for(const c of C)for(let i=0;i<n;i++)D[i]=Math.min(D[i],d2(P[i],c));
    while(C.length<K){let tot=0;for(let i=0;i<n;i++)tot+=D[i]*W[i];
      let r=rnd()*tot,j=0;while(j<n-1&&r>D[j]*W[j]){r-=D[j]*W[j];j++;}const c=P[j].slice();C.push(c);
      for(let i=0;i<n;i++)D[i]=Math.min(D[i],d2(P[i],c));}
    for(let it=0;it<60;it++){
      const S=C.map(()=>[0,0,0,0]);
      for(let i=0;i<n;i++){let b=0,bd=Infinity;for(let k=0;k<K;k++){const d=d2(P[i],C[k]);if(d<bd){bd=d;b=k;}}
        const q=S[b];q[0]+=P[i][0]*W[i];q[1]+=P[i][1]*W[i];q[2]+=P[i][2]*W[i];q[3]+=W[i];}
      let moved=0;
      for(let k=nA;k<K;k++)if(S[k][3]>0){const c=[S[k][0]/S[k][3],S[k][1]/S[k][3],S[k][2]/S[k][3]];moved=Math.max(moved,d2(c,C[k]));C[k]=c;}
      if(moved<1e-10)break;
    }
    const hex=c=>'#'+fromLab(c).map(v=>v.toString(16).padStart(2,'0')).join('');
    return {colors:[...C.slice(0,nA),...C.slice(nA).sort((a,b)=>a[0]-b[0])].map(hex),anchors:names};
  }};
})()
"""


def buckets(tod, grid):
    b = [n for n, ws in WINDOWS.items() if any(a <= tod < z for a, z in ws)]
    return (["all"] if grid else []) + b


def samples():
    s = []
    for i in range(96):  # every 15 minutes: the whole day (fixed) and whichever key window it falls in
        tod = i / 96
        s.append([tod * 600, 320, 180, buckets(tod, True)])
        if i % 2 == 0:
            s.append([tod * 600, 169, 366, buckets(tod, True)])
    for a, z in (*WINDOWS["twilight"], WINDOWS["dawn"][0], WINDOWS["golden"][0], WINDOWS["dusk"][0]):  # extra samples in the short windows
        for j in range(12):
            tod = a + (z - a) * (j + .5) / 12
            s.append([tod * 600, 320, 180, buckets(tod, False)])
            if j % 2 == 0:
                s.append([tod * 600, 169, 366, buckets(tod, False)])
    return s


def write(pals):
    head = ["// ---------- engine: experimental palettes (written by tools/extract_palettes.py; hand-tune freely) ----------",
            "// Per biome-season: fixed is the whole day, tod the key times of day (see PAL_KEYS in palette.js). Each list starts with",
            "// its anchors (named in anchors, in order), then the k-means colors by lightness. JSON after the '='."]
    body = ",\n".join(f"{json.dumps(k)}:{{\"fixed\":{json.dumps(p['fixed'])},\"tod\":{{" +
                      ",".join(f"\n  {json.dumps(n)}:{json.dumps(v)}" for n, v in p["tod"].items()) + "}" +
                      (f",\n\"anchors\":{json.dumps(p['anchors'])}" if "anchors" in p else "") + "}" for k, p in pals.items())
    OUT.write_text("\n".join(head) + "\nconst PALETTES={\n" + body + "\n};\n")


def current():
    t = OUT.read_text()
    return json.loads(t[t.index("PALETTES=") + 9:t.rindex(";")])


async def main():
    keys = [f"{b}-{s}" for b, ss in BIOMES.items() for s in ss]
    if args.only and args.only not in keys:
        sys.exit(f"--only: one of {', '.join(keys)}")
    pals = current() if args.only else {}
    async with async_playwright() as p:
        br = await p.chromium.launch(args=LAUNCH_ARGS)
        pg = await br.new_page(viewport={"width": 320, "height": 180})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        await pg.goto(PAGE + f"#seed{args.seed}")
        await pg.wait_for_timeout(400)
        await pg.evaluate(JS)
        S = samples()
        for key in keys:
            if args.only and key != args.only:
                continue
            biome, season = key.split("-")
            t0 = time.time()
            await pg.evaluate("__P.hist={}")
            for wx, wt in WEATHER:
                opts = {"biome": biome, "season": season, "plan": [[0, wx]], "todStart": 0, "gusts": list(range(30, 600, 90))}
                await pg.evaluate(f"window.V=__video(600,{json.dumps(opts)});V.palette('raw')")
                await pg.evaluate(f"s=>__P.sample(s,{wt})", S)
            if errors:
                sys.exit("page error: " + "; ".join(errors))
            spec = json.dumps(ANCHORS.get(biome, []))
            res = {"fixed": await pg.evaluate(f"__P.kmeans('all',{args.fixed},{args.weight},{spec})")}
            for n in WINDOWS:
                res[n] = await pg.evaluate(f"__P.kmeans({json.dumps(n)},{args.tod},{args.weight},{spec})")
            pals[key] = {"fixed": res["fixed"]["colors"], "tod": {n: res[n]["colors"] for n in WINDOWS},
                         "anchors": {k: v["anchors"] for k, v in res.items()}}
            print(f"{key}: {len(S) * len(WEATHER)} frames, {time.time() - t0:.0f}s")
        await br.close()
    write(pals)
    build.write(build.build())
    print(f"wrote {OUT.relative_to(ROOT)}")

asyncio.run(main())
