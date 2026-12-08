'use strict';
// Experimental renderer-independent camera path sampler. No runtime imports.
function cameraJourneyAPI() {
  const finite = (x) => typeof x === 'number' && Number.isFinite(x);
  function vector(v) {
    if (!Array.isArray(v) || v.length !== 3 || !v.every(x => finite(x) && Math.abs(x) <= 100000))
      throw new Error('Expected three finite coordinates within +/-100000');
    return v.slice();
  }
  function createJourney(spec) {
    if (!spec || spec.version !== 1 || !Number.isInteger(spec.durationSeconds) ||
        spec.durationSeconds < 1 || spec.durationSeconds > 300 ||
        !Array.isArray(spec.knots) || spec.knots.length < 4 || spec.knots.length > 128)
      throw new Error('Expected version 1, integer duration 1..300, and 4..128 knots');
    const duration = spec.durationSeconds;
    const knots = spec.knots.map(k => {
      if (!k) throw new Error('Missing knot');
      return {position:vector(k.position), target:vector(k.target)};
    });
    const n = knots.length;
    function sample(seconds) {
      if (!finite(seconds)) throw new Error('Time must be finite');
      const wrapped = ((seconds % duration) + duration) % duration;
      const phase = wrapped / duration * n;
      const i = Math.floor(phase) % n;
      const u = phase - Math.floor(phase);
      const u2 = u*u, u3 = u2*u;
      // Periodic uniform cubic B-spline: C2 position and target continuity.
      const weights = [(1-u)**3/6,(3*u3-6*u2+4)/6,(-3*u3+3*u2+3*u+1)/6,u3/6];
      const indices = [(i+n-1)%n,i,(i+1)%n,(i+2)%n];
      const blend = key => [0,1,2].map(axis =>
        weights.reduce((acc,w,j)=>acc+w*knots[indices[j]][key][axis],0));
      const position = blend('position'), target = blend('target');
      const d = target.map((v,j)=>v-position[j]);
      const distance = Math.hypot(...d);
      // With a fixed +Y up vector, vertical look directions are singular.
      if (distance < 1e-6 || Math.hypot(d[0],d[2]) / distance < 1e-5)
        throw new Error('Degenerate camera look direction at time '+wrapped);
      return {position,target};
    }
    return Object.freeze({durationSeconds:duration,sample});
  }
  function sampleFrames(journey,fps) {
    if (!Number.isInteger(fps) || fps < 1 || fps > 120)
      throw new Error('FPS must be an integer 1..120');
    const count = journey.durationSeconds * fps;
    return {version:1, durationSeconds:journey.durationSeconds, fps,
      coordinateSystem:'right-handed, +Y up; position and target in scene units',
      frames:Array.from({length:count},(_,i)=>({timeSeconds:i/fps,...journey.sample(i/fps)}))};
  }
  return {createJourney,sampleFrames};
}
const api = cameraJourneyAPI();
module.exports = api;
if (require.main === module) {
  try {
    const [file, fpsArg='60', ...extra] = process.argv.slice(2);
    if (!file || extra.length) throw new Error('Usage: node scripts/camera_journey.cjs preset.json [fps]');
    const fs = require('node:fs');
    if (!fs.statSync(file).isFile() || fs.statSync(file).size > 128*1024) throw new Error('Expected local JSON file <= 128 KiB');
    const spec = JSON.parse(fs.readFileSync(file,'utf8'));
    const result = api.sampleFrames(api.createJourney(spec),Number(fpsArg));
    process.stdout.write(JSON.stringify(result)+'\n');
  } catch (err) {
    console.error(err.message);
    process.exitCode = 1;
  }
}
