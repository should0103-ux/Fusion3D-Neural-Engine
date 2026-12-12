import assert from "node:assert/strict";
import {editMorphWeight,addCameraShot,splitCameraShot,editTrackKey,SceneHistory,clone,sample,setTrack,defaultScene,validate,hexLinear,linearHex,activeCamera,cameraPose,transformVertex,hairGuidePoints,vertexOffset,editedVertices,editVertex} from "./scene.mjs";
const scene=validate(defaultScene());assert.equal(scene.objects.length,2);
let track=setTrack([0,0,0],2,[2,4,6],true,[0,0,0]);assert.deepEqual(sample(track,1,[0,0,0]),[1,2,3]);
track=setTrack(track,2,[4,4,4],true,[0,0,0]);assert.equal(track.keys.length,2);assert.deepEqual(sample(track,1,[0,0,0]),[2,2,2]);
assert.equal(linearHex(hexLinear("#40a0ff")),"#40a0ff");
assert.throws(()=>validate({}));
console.log("Scene editor core tests passed");

assert.equal(sample({keys:[{time:0,value:2,interpolation:"step"},{time:1,value:4}]},.5,0),2);
assert.equal(sample({keys:[{time:0,value:0,interpolation:"smooth"},{time:2,value:2}]},.5,0),.3125);
scene.shots=[{start:1,end:2,camera:{position:[3,0,-5]}}];
assert.equal(activeCamera(scene,1.5).time,.5);
assert.equal(activeCamera(scene,2).camera,scene.camera);

assert.equal(sample({keys:[{time:0,value:0,interpolation:"cubic",outTangent:4},{time:2,value:2}]},1,0),2);
assert.deepEqual(sample({keys:[{time:0,value:[0,0,-5],interpolation:"cubic",outTangent:[4,0,0]},{time:2,value:[2,0,-5]}]},1,[0,0,0]),[2,0,-5]);

const tracked=defaultScene();tracked.camera.trackObject="Blue sphere";tracked.camera.followOffset=[0,1,-4];tracked.camera.trackOffset=[0,1,0];tracked.camera.autoFocus=true;
assert.equal(cameraPose(tracked,0).focusDistance,4);
assert.deepEqual(transformVertex([1,0,0],[2,0,0],[0,0,0],[2,1,1]),[4,0,0]);

const hair={type:"hair",strands:[[[0,0,0],[0,1,0]]],wind:[.2,0,0],frequency:2};
const points=hairGuidePoints(hair,.125,0);
assert.deepEqual(points[0],[0,0,0]);assert.ok(Math.abs(points[1][0]-.2)<1e-8);

const editable={vertices:[[0,0,0],[1,0,0]]};
editVertex(editable,0,1,[0,0,2],true);
assert.deepEqual(vertexOffset(editable,0,.5),[0,0,1]);
assert.deepEqual(editedVertices(editable,.5),[[0,0,1],[1,0,0]]);
assert.deepEqual(editable.vertices,[[0,0,0],[1,0,0]]);
assert.throws(()=>editVertex(editable,3,0,[0,0,0],false));

const history=new SceneHistory(2,1024*1024);
const a={scene:defaultScene(),selected:0,vertexIndex:0,time:0};
const b=clone(a);b.scene.objects[0].position=[2,1,0];b.selected=1;b.time=.5;
const c=clone(b);c.scene.objects[0].material.metallic=.9;
assert.equal(history.record(a,{...a,selected:1}),false);
assert.equal(history.record(a,b),true);history.record(b,c);
const undone=history.undo(c);assert.deepEqual(undone,b);
undone.scene.objects[0].position[0]=999;
assert.deepEqual(history.undo(b),a);
assert.deepEqual(history.redo(a),b);
assert.deepEqual(history.redo(b),c);
history.undo(c);
const branch=clone(b);branch.scene.render.frames=100;history.record(b,branch);
assert.equal(history.canRedo,false);
history.record(branch,c);history.record(c,a);
assert.equal(history.past.length,2);
const tiny=new SceneHistory(5,1024);tiny.record(a,b);assert.equal(tiny.canUndo,false);
history.clear();assert.equal(history.canUndo,false);assert.equal(history.canRedo,false);
console.log("Undo/redo isolation, branch, selection, capacity and byte budget verified");

const kf={keys:[{time:0,value:[0,0,0],interpolation:"linear"},{time:1,value:[2,4,6],outTangent:[1,2,3]},{time:2,value:[4,8,12]}]};
const moved=editTrackKey(kf,1,"move",3);
assert.deepEqual(moved.keys.map(k=>k.time),[0,2,3]);
assert.deepEqual(moved.keys[2].outTangent,[1,2,3]);
assert.equal(kf.keys[1].time,1);
assert.throws(()=>editTrackKey(kf,1,"move",2));
assert.throws(()=>editTrackKey(kf,1,"move",-1));
assert.throws(()=>editTrackKey(kf,1,"move",Infinity));
const stepped=editTrackKey(kf,0,"interpolation","step");
assert.deepEqual(sample(stepped,.5,[0,0,0]),[0,0,0]);
assert.throws(()=>editTrackKey(kf,0,"interpolation","invalid"));
assert.deepEqual(editTrackKey(kf,1,"remove").keys.map(k=>k.time),[0,2]);
assert.deepEqual(editTrackKey({keys:[{time:0,value:[1,2,3]}]},0,"remove"),[1,2,3]);
assert.throws(()=>editTrackKey(kf,9,"remove"));
console.log("Keyframe retiming, collision rejection, interpolation and deletion verified");

const shotCamera={position:[0,1,-5],target:[0,0,0],fov:45};
const shots=addCameraShot([],0,2,shotCamera);
assert.deepEqual(addCameraShot(shots,2,3,shotCamera).map(s=>s.start),[0,2]);
assert.throws(()=>addCameraShot(shots,1,3,shotCamera));
assert.throws(()=>addCameraShot(shots,-1,0,shotCamera));
const split=splitCameraShot(shots,0,1);
assert.deepEqual(split.map(s=>[s.start,s.end]),[[0,1],[1,2]]);
assert.equal(shots[0].end,2);split[1].camera.position[0]=99;assert.equal(split[0].camera.position[0],0);
assert.throws(()=>splitCameraShot(shots,0,2));

console.log("Non-overlapping shot insertion and static camera split verified");

const complexCamera={position:{keys:[{time:0,value:[0,1,-5],interpolation:"cubic",outTangent:[2,0,0]},{time:2,value:[2,1,-5],inTangent:[-.5,0,0]}]},target:{keys:[{time:0,value:[0,0,0],interpolation:"smooth"},{time:2,value:[1,0,0]}]},fov:{keys:[{time:0,value:45,interpolation:"step"},{time:1,value:50},{time:2,value:60}]},roll:{keys:[{time:0,value:0},{time:2,value:.1}]},trackOffset:{keys:[{time:0,value:[0,0,0]},{time:2,value:[0,1,0]}]}};
const animated=[{start:.25,end:2.25,camera:complexCamera}];
const after=splitCameraShot(animated,0,1.125);
assert.equal(after[1].camera.position.keys[0].time,-.875);
assert.deepEqual(after[1].camera.position.keys[0].outTangent,[2,0,0]);
for(let i=0;i<200;i++){
 const time=.25+i/100;
 const beforeCam=activeCamera({shots:animated},time),afterCam=activeCamera({shots:after},time);
 for(const name of Object.keys(complexCamera)){
  const x=[sample(beforeCam.camera[name],beforeCam.time,0)].flat(),y=[sample(afterCam.camera[name],afterCam.time,0)].flat();
  assert.ok(x.every((v,j)=>Math.abs(v-y[j])<1e-10),name+" at "+time);
 }
}
assert.equal(animated[0].camera.position.keys[0].time,0);
assert.throws(()=>splitCameraShot(Array.from({length:120},(_,i)=>({start:i,end:i+1,camera:shotCamera})),0,.5));
console.log("Animated camera splitting preserves linear, smooth, step and cubic tracks across both shots");

const morphObject={type:"mesh",vertices:[[0,0,0],[1,0,0]],morphs:[{name:"A",delta:[[1,0,0],[0,1,0]],weight:0},{name:"B",delta:[[0,2,0],[0,0,1]],weight:.5}]};
editVertex(morphObject,0,0,[0,0,1],false);
editMorphWeight(morphObject,0,1,1,true);
assert.deepEqual(editedVertices(morphObject,.5),[[.5,1,1],[1,.5,.5]]);
assert.deepEqual(morphObject.vertices,[[0,0,0],[1,0,0]]);
assert.throws(()=>editMorphWeight(morphObject,2,1,1,true));
assert.throws(()=>editMorphWeight(morphObject,0,1,NaN,true));
assert.throws(()=>editedVertices({...morphObject,morphs:[{delta:[],weight:1}]},0));
console.log("Editable morph animation and preview composition passed");
