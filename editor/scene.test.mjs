import assert from "node:assert/strict";
import {sample,setTrack,defaultScene,validate,hexLinear,linearHex} from "./scene.mjs";
const scene=validate(defaultScene());assert.equal(scene.objects.length,2);
let track=setTrack([0,0,0],2,[2,4,6],true,[0,0,0]);assert.deepEqual(sample(track,1,[0,0,0]),[1,2,3]);
track=setTrack(track,2,[4,4,4],true,[0,0,0]);assert.equal(track.keys.length,2);assert.deepEqual(sample(track,1,[0,0,0]),[2,2,2]);
assert.equal(linearHex(hexLinear("#40a0ff")),"#40a0ff");
assert.throws(()=>validate({}));
console.log("Scene editor core tests passed");
