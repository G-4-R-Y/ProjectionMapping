// Execute source in a mock WebGL2/DOM VM to smoke-check bootstrap and PLY parsers.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname,'../src/projection_mapping/studio_static/studio.js'),'utf8')
  .replace("  setMode('memory');requestAnimationFrame(frame);", "  globalThis.__test={parsePly,parseTextCloud,generateForest,state};setMode('memory');requestAnimationFrame(frame);");
const elements=new Map();
const modes=['memory','spectrum','human'].map(mode=>({dataset:{mode},classList:{toggle(){}},setAttribute(){},addEventListener(){}}));
const gl=new Proxy({}, {get(t,key){
  if(key==='getShaderParameter'||key==='getProgramParameter')return ()=>true;
  if(key==='getShaderInfoLog'||key==='getProgramInfoLog')return ()=>'';
  if(key==='createShader'||key==='createProgram'||key==='createVertexArray'||key==='createBuffer')return ()=>({});
  if(key==='getUniformLocation')return (_,name)=>name;
  if(typeof key==='string'&&key.toUpperCase()===key)return 1;
  return ()=>{};
}});
function el(id){if(!elements.has(id))elements.set(id, {value:'', textContent:'',innerHTML:'',hidden:false,
  getContext:()=>gl,addEventListener(){},classList:{add(){},remove(){},toggle(){}},
  setPointerCapture(){},requestFullscreen(){return Promise.resolve()},clientWidth:1280,clientHeight:750});
  return elements.get(id);
}
const document={getElementById:el,querySelectorAll:()=>modes,addEventListener(){}};
const window={addEventListener(){},devicePixelRatio:1};
const sandbox={document,window,console,navigator:{},Math,Uint8Array,Float32Array,TextDecoder,TextEncoder,DataView,
  ArrayBuffer,Number,setTimeout,clearTimeout,requestAnimationFrame(){},globalThis:null};
sandbox.globalThis=sandbox;
vm.runInNewContext(source,sandbox,{filename:'studio.js'});
const {parsePly,parseTextCloud,generateForest,state}=sandbox.__test;
assert(state.count>20000,'Forest must have spatial density');
const xyz=parseTextCloud('0 0 0\n1 1 1\n','xyz');
assert.equal(xyz.length,14);
assert.equal(xyz[2],-16);
const ply=`ply\nformat ascii 1.0\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n0 0 0 255 0 0\n0 1 0 0 255 0\n0 0 1 0 0 255\n`;
const ascii=parsePly(new TextEncoder().encode(ply).buffer);
assert.equal(ascii.length,21);
assert.equal(ascii[3],1);
const head=new TextEncoder().encode('ply\nformat binary_little_endian 1.0\nelement vertex 1\nproperty float x\nproperty float y\nproperty float z\nend_header\n');
const bytes=new Uint8Array(head.length+12);bytes.set(head);const view=new DataView(bytes.buffer);
view.setFloat32(head.length,2,true);view.setFloat32(head.length+4,3,true);view.setFloat32(head.length+8,4,true);
const binary=parsePly(bytes.buffer);
assert.equal(binary.length,7);
assert.equal(binary[2],-12);
assert.throws(()=>parsePly(new TextEncoder().encode('garbage').buffer),/header/i);

// Regression: header delimiter is not part of the binary payload; comments may mention it.
function binaryFixture(newline,firstByte) {
  const header=['ply','format binary_little_endian 1.0','comment end_header is a delimiter',
    'element vertex 2','property float x','property float y','property float z','end_header',''].join(newline);
  const h=new TextEncoder().encode(header);
  const bytes=new Uint8Array(h.length+24);bytes.set(h);
  const view=new DataView(bytes.buffer);
  view.setFloat32(h.length,1,true);
  bytes[h.length]=firstByte;
  view.setFloat32(h.length+4,2,true);view.setFloat32(h.length+8,3,true);
  view.setFloat32(h.length+12,5,true);view.setFloat32(h.length+16,6,true);
  view.setFloat32(h.length+20,7,true);
  return bytes.buffer;
}
for(const newline of ['\n','\r\n'])for(const byte of [0x0a,0x0d]){
  const fixture=binaryFixture(newline,byte);
  const points=parsePly(fixture);
  assert.equal(points.length,14);
  assert.equal(points[1],-4);
  assert.equal(points[9],-8);
  assert(points.every(Number.isFinite));
  assert.throws(()=>parsePly(fixture.slice(0,-1)),/truncated/i);
}
// One invalid point must not poison its neighbors; normalize before float32 narrowing.
const huge=parseTextCloud('1e308 0 0\nNaN 1 1\n-1e308 0 0\n','xyz');
assert.equal(huge.length,14);
assert(huge.every(Number.isFinite));
assert(Math.abs(huge[0]-4)<1e-6);
assert(Math.abs(huge[7]+4)<1e-6);
const precise=parseTextCloud('1000000000000 0 0\n1000000000001 0 0','xyz');
assert.equal(precise[0],-4);
assert.equal(precise[7],4);
assert.throws(()=>parseTextCloud('NaN 1 1','xyz'),/empty/i);
// Typed byte colors must not interpret the darkest byte value as full intensity.
const dark=parsePly(new TextEncoder().encode(ply.replace('255 0 0','1 0 0')).buffer);
assert(Math.abs(dark[3]-1/255)<1e-8);
// A single malformed floating color triplet gets the neutral fallback in binary and ASCII.
const floatHeader='ply\nformat binary_little_endian 1.0\nelement vertex 2\nproperty double x\nproperty double y\nproperty double z\nproperty float red\nproperty float green\nproperty float blue\nend_header\n';
const fh=new TextEncoder().encode(floatHeader);
const fb=new Uint8Array(fh.length+72);fb.set(fh);
const fv=new DataView(fb.buffer);
for(let i=0;i<2;i++){
  const off=fh.length+i*36;
  fv.setFloat64(off,i*2,true);
  fv.setFloat32(off+24,i?0.5:NaN,true);
  fv.setFloat32(off+28,0.25,true);fv.setFloat32(off+32,0.125,true);
}
const fc=parsePly(fb.buffer);
assert(fc.every(Number.isFinite));
assert(Math.abs(fc[3]-.86)<1e-6);
assert.equal(fc[10],.5);
const fa=parsePly(new TextEncoder().encode(floatHeader.replace('binary_little_endian','ascii')+'0 0 0 NaN .25 .125\n2 0 0 .5 .25 .125\n').buffer);
assert.equal(Array.from(fa).join(','),Array.from(fc).join(','));

console.log('Studio JS mock-WebGL bootstrap, forest and PLY parsers: PASS');
