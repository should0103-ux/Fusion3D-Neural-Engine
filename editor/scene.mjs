export const clone = v => JSON.parse(JSON.stringify(v));
export function sample(value,t,fallback){
 if(value===undefined)return clone(fallback);
 if(!Array.isArray(value?.keys))return clone(value);
 const keys=value.keys;
 if(!keys.length)return clone(fallback);
 if(t<=keys[0].time)return clone(keys[0].value);
 for(let i=1;i<keys.length;i++)if(t<=keys[i].time){
  const a=keys[i-1],b=keys[i];let u=(t-a.time)/(b.time-a.time);
  if(a.interpolation==="cubic"){
   const dt=b.time-a.time,u2=u*u,u3=u2*u;
   const h=(p,q,m,n)=>(2*u3-3*u2+1)*p+(u3-2*u2+u)*dt*m+(-2*u3+3*u2)*q+(u3-u2)*dt*n;
   return Array.isArray(a.value)?a.value.map((p,j)=>h(p,b.value[j],a.outTangent?.[j]??0,b.inTangent?.[j]??0)):h(a.value,b.value,a.outTangent??0,b.inTangent??0);
  }
  if(a.interpolation==="step")u=u>=1?1:0;
  else if(a.interpolation==="smooth")u=u*u*(3-2*u);
  return Array.isArray(a.value)?a.value.map((x,j)=>x+(b.value[j]-x)*u):a.value+(b.value-a.value)*u;
 }
 return clone(keys.at(-1).value);
}
export function setTrack(old,t,value,animate,fallback){
 if(!animate)return clone(value);
 const keys=Array.isArray(old?.keys)?clone(old.keys):[{time:0,value:sample(old,0,fallback)}];
 const time=Math.round(t*10000)/10000;
 const i=keys.findIndex(k=>Math.abs(k.time-time)<1e-8);
 if(i>=0)keys[i]={...keys[i],time,value:clone(value)};else keys.push({time,value:clone(value)});
 keys.sort((a,b)=>a.time-b.time);return {keys};
}
export function defaultScene(){return {
 render:{width:640,height:480,fps:24,frames:48,samples:16,motionSpeed:1},
 camera:{position:[0,1,-5],target:[0,0,0],fov:55,focusDistance:5,apertureRadius:0},
 light:{position:[-3,5,-4],power:[60,55,50],radius:.5},
 objects:[{name:"Blue sphere",type:"sphere",position:[-.9,0,0],radius:.8,material:{albedo:[.08,.32,.7],metallic:.15,roughness:.4}},{name:"Gold sphere",type:"sphere",position:[1,0,0],radius:.7,material:{albedo:[.8,.4,.06],metallic:.8,roughness:.22}}]
};}
export function validate(doc){
 if(!doc||typeof doc!=="object"||!Array.isArray(doc.objects)||!doc.camera||!doc.render)throw Error("Expected Fusion3D scene JSON");
 const r=doc.render;
 for(const [k,min,max] of [["width",1,4096],["height",1,4096],["fps",1,120],["frames",1,10000],["samples",1,1024]])if(!Number.isInteger(r[k])||r[k]<min||r[k]>max)throw Error("Invalid render setting: "+k);
 for(const ob of doc.objects)if(!ob||!["sphere","mesh","quad","hair"].includes(ob.type))throw Error("Unknown object type");
 return doc;
}
export function linearHex(a){return "#"+a.map(v=>Math.round(255*(v<=.0031308?12.92*v:1.055*Math.pow(Math.max(0,v),1/2.4)-.055)).toString(16).padStart(2,"0")).join("");}
export function hexLinear(h){return [1,3,5].map(i=>{const v=parseInt(h.slice(i,i+2),16)/255;return v<=.04045?v/12.92:Math.pow((v+.055)/1.055,2.4);});}

export function activeCamera(scene,t){
 const shot=scene.shots?.find(s=>t>=s.start&&t<s.end);
 return shot?{camera:shot.camera,time:t-shot.start}:{camera:scene.camera,time:t};
}

export function cameraPose(scene,t){
 const {camera:c,time:ct}=activeCamera(scene,t);
 let position=sample(c.position,ct,[0,1,-5]),target=sample(c.target,ct,[0,0,0]);
 if(c.trackObject!==undefined){
  const matches=scene.objects.filter(o=>o.name===c.trackObject&&o.type!=="quad");
  if(matches.length!==1)throw Error("Missing or ambiguous tracking subject");
  const center=sample(matches[0].position,t,[0,0,0]);
  target=center.map((x,i)=>x+sample(c.trackOffset,ct,[0,0,0])[i]);
  if(c.followOffset!==undefined)position=center.map((x,i)=>x+sample(c.followOffset,ct,[0,0,0])[i]);
 }
 return {position,target,focusDistance:c.autoFocus?Math.hypot(...target.map((x,i)=>x-position[i])):sample(c.focusDistance,ct,5)};
}
export function transformVertex(v,position,rotation,scale){
 let [x,y,z]=v.map((a,i)=>a*scale[i]);
 let c=Math.cos(rotation[0]),s=Math.sin(rotation[0]);[y,z]=[c*y-s*z,s*y+c*z];
 c=Math.cos(rotation[1]);s=Math.sin(rotation[1]);[x,z]=[c*x+s*z,-s*x+c*z];
 c=Math.cos(rotation[2]);s=Math.sin(rotation[2]);[x,y]=[c*x-s*y,s*x+c*y];
 return [x+position[0],y+position[1],z+position[2]];
}

export function hairGuidePoints(ob,t,index){
 const guide=ob.strands[index],wind=sample(ob.wind,t,[0,0,0]),frequency=ob.frequency??2;
 return guide.map((p,i)=>{const u=i/(guide.length-1),motion=u*u*Math.sin(t*frequency*2*Math.PI+(index%1024)*.61803399);
 return p.map((v,j)=>v+wind[j]*motion);});
}

export function vertexOffset(ob,index,t){
 return (ob.vertexEdits??[]).filter(e=>e.index===index).reduce((sum,e)=>sum.map((v,i)=>v+sample(e.offset,t,[0,0,0])[i]),[0,0,0]);
}
export function editedVertices(ob,t){
 const vertices=ob.vertices.map(v=>v.slice());
 for(const e of ob.vertexEdits??[]){
  if(!Number.isInteger(e.index)||e.index<0||e.index>=vertices.length)throw Error("Invalid vertex index");
  const delta=sample(e.offset,t,[0,0,0]);
  vertices[e.index]=vertices[e.index].map((v,i)=>v+delta[i]);
 }
 for(const m of ob.morphs??[]){
  if(!Array.isArray(m.delta)||m.delta.length!==vertices.length)throw Error("Invalid morph delta count");
  const w=sample(m.weight,t,0);
  if(!Number.isFinite(w))throw Error("Invalid morph weight");
  for(let i=0;i<vertices.length;i++){
   const d=m.delta[i];if(!Array.isArray(d)||d.length!==3||d.some(v=>!Number.isFinite(v)))throw Error("Invalid morph delta");
   vertices[i]=vertices[i].map((v,j)=>v+w*d[j]);
  }
 }
 return vertices;
}
export function editMorphWeight(ob,index,t,weight,animate){
 if(ob?.type!=="mesh"||!Number.isInteger(index)||!ob.morphs?.[index]||!Number.isFinite(t)||t<0||!Number.isFinite(weight)||Math.abs(weight)>10)throw Error("Invalid morph edit");
 const m=ob.morphs[index];m.weight=setTrack(m.weight,t,weight,animate,0);
}
export function editVertex(ob,index,t,offset,animate){
 if(!Array.isArray(ob.vertices)||!Number.isInteger(index)||index<0||index>=ob.vertices.length||!Array.isArray(offset)||offset.length!==3||offset.some(v=>!Number.isFinite(v)))throw Error("Invalid vertex edit");
 ob.vertexEdits??=[];
 const matches=ob.vertexEdits.filter(e=>e.index===index);
 if(matches.length>1)throw Error("Multiple existing edits for this vertex; consolidate in JSON first");
 if(!matches.length)ob.vertexEdits.push({index,offset:setTrack([0,0,0],t,offset,animate,[0,0,0])});
 else matches[0].offset=setTrack(matches[0].offset,t,offset,animate,[0,0,0]);
}

/** Bounded, isolated snapshots. Entries include UI context, but only scene changes make history. */
export class SceneHistory {
 constructor(maxEntries=40,maxBytes=32*1024*1024){
  if(!Number.isInteger(maxEntries)||maxEntries<1||!Number.isInteger(maxBytes)||maxBytes<1024)throw Error("Invalid history budget");
  this.maxEntries=maxEntries;this.maxBytes=maxBytes;this.past=[];this.future=[];
 }
 encode(state){return JSON.stringify(state);}
 size(stack){return stack.reduce((sum,s)=>sum+2*s.length,0);}
 trim(stack){while(stack.length>this.maxEntries||this.size(stack)>this.maxBytes)stack.shift();}
 get canUndo(){return this.past.length>0;}
 get canRedo(){return this.future.length>0;}
 record(before,after){
  if(JSON.stringify(before.scene)===JSON.stringify(after.scene))return false;
  this.future=[];this.past.push(this.encode(before));this.trim(this.past);return true;
 }
 undo(current){
  if(!this.canUndo)return null;
  const previous=this.past.pop();this.future.push(this.encode(current));this.trim(this.future);
  return JSON.parse(previous);
 }
 redo(current){
  if(!this.canRedo)return null;
  const next=this.future.pop();this.past.push(this.encode(current));this.trim(this.past);
  return JSON.parse(next);
 }
 clear(){this.past=[];this.future=[];}
}

/** Return a new track. Retiming never silently overwrites an existing key. */
export function editTrackKey(track,index,operation,value){
 if(!Array.isArray(track?.keys)||!Number.isInteger(index)||index<0||index>=track.keys.length)throw Error("Select an existing keyframe");
 const next=clone(track),keys=next.keys,key=keys[index];
 if(operation==="remove"){
  if(keys.length===1)return clone(key.value);
  keys.splice(index,1);
 }else if(operation==="move"){
  if(!Number.isFinite(value)||value<0)throw Error("Invalid keyframe time");
  const t=Math.round(value*10000)/10000;
  if(keys.some((k,i)=>i!==index&&Math.abs(k.time-t)<1e-8))throw Error("A keyframe already exists at this time");
  key.time=t;keys.sort((a,b)=>a.time-b.time);
 }else if(operation==="interpolation"){
  if(!["linear","step","smooth","cubic"].includes(value))throw Error("Unknown interpolation");
  key.interpolation=value;
 }else throw Error("Unknown keyframe operation");
 return next;
}

/** Split a shot without reinterpolating: native tracks accept negative local key times.
 * Both copies retain all keys and tangents. Keys outside a shot remain editable data.
 */
export function splitCameraShot(shots,index,time){
 if(!Array.isArray(shots)||shots.length>=120||!Number.isInteger(index)||index<0||index>=shots.length||!Number.isFinite(time))throw Error("Select a valid shot (maximum 120)");
 const next=clone(shots),s=next[index];
 if(!(time>s.start+1e-6&&time<s.end-1e-6))throw Error("Split must be inside the shot");
 const delta=time-s.start,right=clone(s);
 for(const [name,track] of Object.entries(right.camera)){
  if(!Array.isArray(track?.keys))continue;
  if(!track.keys.length)throw Error("Empty camera track: "+name);
  let prev=-Infinity;
  for(const key of track.keys){
   const shifted=key.time-delta;
   if(!Number.isFinite(shifted)||Math.fround(shifted)<=prev)throw Error("Camera key times cannot be represented after split");
   prev=Math.fround(shifted);key.time=shifted;
  }
 }
 right.start=time;s.end=time;next.splice(index+1,0,right);
 return next;
}
export function addCameraShot(shots,start,end,camera){
 if(!Array.isArray(shots)||!Number.isFinite(start)||!Number.isFinite(end)||start<0||end<=start||!camera||typeof camera!=="object")throw Error("Invalid shot");
 if(shots.length>=120||shots.some(s=>start<s.end&&end>s.start))throw Error("Shot overlaps another shot or exceeds limit");
 return [...clone(shots),{start,end,camera:clone(camera)}].sort((a,b)=>a.start-b.start);
}
