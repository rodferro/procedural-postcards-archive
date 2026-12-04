// ---------- biome: Japanese garden (spring) ----------
// Everything Japan-specific lives inside this function; the engine only sees the descriptor it returns.
BIOMES.japan=(()=>{
// engine traits as in the lake (see src/biomes/lake/biome.js); wx: gentler spring showers, and heavy rain without
// lightning in place of a storm
const seasons={
  spring:{id:0,menu:'Spring',label:'Cherry blossom pond',names:{rain:'Showers',storm:'Heavy rain',flurries:'Drizzle'},
    snow:false,lightning:false,windPitch:1.05,windBoost:0,
    wx:{rain:{cov:.9,rain:.42,dark:.26},storm:{cov:1,rain:.8,dark:.44},flurries:{cov:.7,rain:.18,dark:.1}}}};

return {
  id:'japan',name:'Japanese garden',
  seasons,defaultSeason:'spring',
  uniformNames:[],
  setUniforms(){},
  setRandom(){},
  buses:[],
  lifeBuses:[],
  audioInit:[],
  audioTick:[]
};
})();
