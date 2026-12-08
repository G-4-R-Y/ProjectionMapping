'use strict';
const api = require('../scripts/camera_journey.cjs');
const preset = require('../configs/camera_journeys/observatory.json');
function verify(api,preset) {
  let checks=0;
  function check(ok,why){if(!ok)throw new Error(why);checks++;}
  const close=(a,b,t=1e-8)=>a.every((v,i)=>Math.abs(v-b[i])<=t);
  function rejects(f,match){let error;try{f()}catch(e){error=e}check(error&&match.test(error.message),'Expected '+match);}
  const j=api.createJourney(preset), T=j.durationSeconds;
  const a=j.sample(0), b=j.sample(T);
  check(close(a.position,b.position),'position loop');check(close(a.target,b.target),'target loop');
  check(close(j.sample(-.25).position,j.sample(T-.25).position),'negative wrap');
  check(close(j.sample(2*T+.3).target,j.sample(.3).target),'positive wrap');
  const dt=1e-4;
  // Check C1 and C2 across each knot, including wrap.
  for(let k=0;k<preset.knots.length;k++){
    const t=k*T/preset.knots.length;
    for(const key of ['position','target']){
      const x=j.sample(t)[key], l=j.sample(t-dt)[key], ll=j.sample(t-2*dt)[key],
        r=j.sample(t+dt)[key], rr=j.sample(t+2*dt)[key];
      const left=x.map((v,i)=>(v-l[i])/dt),right=x.map((v,i)=>(r[i]-v)/dt);
      check(close(left,right,1e-3),'velocity continuity '+key);
      const la=x.map((v,i)=>(v-2*l[i]+ll[i])/dt**2),ra=x.map((v,i)=>(rr[i]-2*r[i]+v)/dt**2);
      check(close(la,ra,1e-3),'acceleration continuity '+key);
    }
  }
  const out=api.sampleFrames(j,60);
  check(out.frames.length===1440,'frame count');
  check(out.frames[0].timeSeconds===0,'first time');
  check(out.frames.at(-1).timeSeconds===1439/60,'no duplicate closing frame');
  check(out.frames.every(f=>[...f.position,...f.target].every(Number.isFinite)),'finite poses');
  check(JSON.stringify(out)===JSON.stringify(api.sampleFrames(j,60)),'determinism');
  const copy=JSON.parse(JSON.stringify(preset)), isolated=api.createJourney(copy);
  copy.knots[0].position[0]=999;
  check(close(isolated.sample(0).position,a.position),'no caller mutation');
  rejects(()=>api.createJourney({...preset,version:2}),/version/);
  rejects(()=>api.createJourney({...preset,durationSeconds:0}),/duration/);
  rejects(()=>api.createJourney({...preset,knots:preset.knots.slice(0,3)}),/knots/);
  rejects(()=>api.createJourney({...preset,knots:preset.knots.map(()=>({position:[Infinity,0,0],target:[0,0,0]}))}),/finite/);
  rejects(()=>j.sample(NaN),/finite/);
  rejects(()=>api.sampleFrames(j,0),/FPS/);
  rejects(()=>api.sampleFrames(j,121),/FPS/);
  rejects(()=>api.createJourney({...preset,knots:preset.knots.map(()=>({position:[0,0,0],target:[0,0,0]}))}).sample(0),/Degenerate/);
  rejects(()=>api.createJourney({...preset,knots:preset.knots.map(()=>({position:[0,0,0],target:[0,1,0]}))}).sample(0),/Degenerate/);
  return checks;
}
console.log('Camera journey checks passed: '+verify(api,preset));
