import {editMorphWeight,addCameraShot,splitCameraShot,editTrackKey,SceneHistory,clone,sample,setTrack,defaultScene,validate,linearHex,hexLinear,activeCamera,cameraPose,transformVertex,hairGuidePoints,vertexOffset,editedVertices,editVertex} from "./scene.mjs";
const el=id=>document.getElementById(id),canvas=el("preview"),ctx=canvas.getContext("2d");
let scene=defaultScene(),selected=0,vertexIndex=0,playing=false,start=0,handle=0;
const history=new SceneHistory();
const time=()=>Number(el("time").value), duration=()=>Math.max(0,(scene.render.frames-1)/scene.render.fps);
const sceneTime=()=>time()*(scene.render.motionSpeed??1),current=()=>scene.objects[selected];
const message=t=>el("message").textContent=t;
const sub=(a,b)=>a.map((x,i)=>x-b[i]),dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const unit=a=>{let l=Math.hypot(...a);return l>1e-8?a.map(x=>x/l):[0,0,0];};
function draw(){
 const w=canvas.width,h=canvas.height,t=sceneTime(),{camera:c,time:ct}=activeCamera(scene,t);
 ctx.fillStyle="#252f42";ctx.fillRect(0,0,w,h);
 const {position:eye,target}=cameraPose(scene,t),forward=unit(sub(target,eye)),baseRight=unit(cross(sample(c.up,ct,[0,1,0]),forward)),baseUp=cross(forward,baseRight),roll=sample(c.roll,ct,0),
 right=baseRight.map((x,i)=>x*Math.cos(roll)-baseUp[i]*Math.sin(roll)),up=baseUp.map((x,i)=>x*Math.cos(roll)+baseRight[i]*Math.sin(roll));
 const focal=h/2/Math.tan(sample(c.fov,ct,55)*Math.PI/360);
 function project(p){let q=sub(p,eye),z=dot(q,forward);return z>.05?[w/2+focal*dot(q,right)/z,h/2-focal*dot(q,up)/z,z]:null;}
 const items=[];let selectedVertex=null;
 for(let i=0;i<scene.objects.length;i++){
  const ob=scene.objects[i],p=sample(ob.position,t,[0,0,0]),color=linearHex(sample(ob.material?.albedo,t,[.6,.6,.6]).map(v=>Math.max(0,Math.min(1,v))));
  if(ob.type==="sphere"){let q=project(p);if(q)items.push({q,rad:Math.max(2,focal*ob.radius/q[2]),i,color});}
  else if(ob.type==="quad"&&Array.isArray(ob.vertices)){const pts=ob.vertices.map(project);if(pts.every(Boolean))items.push({q:pts[0],pts,i,color});}
  else if(ob.type==="hair"&&Array.isArray(ob.strands)){
   const rotation=sample(ob.rotation,t,[0,0,0]),scale=sample(ob.scale,t,[1,1,1]);
   const stride=Math.max(1,Math.ceil(ob.strands.length/1000));
   for(let j=0;j<ob.strands.length;j+=stride){
    const pts=hairGuidePoints(ob,t,j).map(v=>project(transformVertex(v,p,rotation,scale)));
    for(let k=1;k<pts.length;k++)if(pts[k-1]&&pts[k])items.push({q:pts[k],line:[pts[k-1],pts[k]],i,color});
   }
  }
  else if(ob.type==="mesh"&&Array.isArray(ob.vertices)&&Array.isArray(ob.faces)&&ob.faces.length<=20000){
   const rotation=sample(ob.rotation,t,[0,0,0]),scale=sample(ob.scale,t,[1,1,1]);
   const world=editedVertices(ob,t).map(v=>transformVertex(v,p,rotation,scale)),projected=world.map(project);
   if(i===selected)selectedVertex=projected[vertexIndex];
   for(const face of ob.faces){
    const pts=face.map(j=>projected[j]);if(pts.length!==3||!pts.every(Boolean))continue;
    const q=[0,1,2].map(k=>pts.reduce((sum,v)=>sum+v[k],0)/3);
    const n=unit(cross(sub(world[face[1]],world[face[0]]),sub(world[face[2]],world[face[0]])));
    const shade=.3+.7*Math.abs(dot(n,unit([-.4,.8,-.5])));
    const rgb=sample(ob.material?.albedo,t,[.6,.6,.6]).map(v=>Math.max(0,Math.min(1,v*shade)));
    items.push({q,pts,i,color:linearHex(rgb)});
   }
  }else{let q=project(p);if(q)items.push({q,rad:25,i,color,placeholder:true});}
 }
 items.sort((a,b)=>b.q[2]-a.q[2]);
 for(const a of items){
  ctx.beginPath();ctx.strokeStyle=a.i===selected?"#e3f5ff":"#5e7087";ctx.lineWidth=a.i===selected?3:1;
  if(a.line){ctx.strokeStyle=a.i===selected?"#e3f5ff":a.color;ctx.lineWidth=1;ctx.moveTo(a.line[0][0],a.line[0][1]);ctx.lineTo(a.line[1][0],a.line[1][1]);}
  else if(a.pts){a.pts.forEach((p,i)=>i?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1]));ctx.closePath();ctx.fillStyle=a.color;ctx.fill();}
  else if(a.placeholder){ctx.rect(a.q[0]-a.rad,a.q[1]-a.rad,a.rad*2,a.rad*2);ctx.fillStyle=a.color;ctx.fill();}
  else{ctx.arc(a.q[0],a.q[1],Math.min(2000,a.rad),0,Math.PI*2);let g=ctx.createRadialGradient(a.q[0]-a.rad*.25,a.q[1]-a.rad*.3,0,a.q[0],a.q[1],a.rad);g.addColorStop(0,"#f4f7ff");g.addColorStop(.4,a.color);g.addColorStop(1,"#17212e");ctx.fillStyle=g;ctx.fill();}
  ctx.stroke();
 }
 if(selectedVertex){ctx.beginPath();ctx.arc(selectedVertex[0],selectedVertex[1],5,0,Math.PI*2);ctx.fillStyle="#fbbf24";ctx.fill();ctx.strokeStyle="#10131a";ctx.lineWidth=1;ctx.stroke();}
}
function setVec(id,v){[...el(id).querySelectorAll("input")].forEach((e,i)=>e.value=Number(v[i]).toFixed(3));}
function readVec(id){const v=[...el(id).querySelectorAll("input")].map(e=>Number(e.value));if(v.some(x=>!Number.isFinite(x)))throw Error("Invalid vector");return v;}
function sync(){
 const t=sceneTime(),ob=current(),mat=ob?.material??{},{camera:cam,time:ct}=activeCamera(scene,t);
 el("time").max=duration();el("timeLabel").textContent=time().toFixed(2)+" s";
 el("undo").disabled=!history.canUndo;el("redo").disabled=!history.canRedo;
 el("objects").replaceChildren(...scene.objects.map((o,i)=>new Option(o.name??o.type+" "+(i+1),i)));el("objects").value=String(selected);
 setVec("position",sample(ob?.position,t,[0,0,0]));el("radius").value=ob?.type==="hair"?sample(ob.radius,t,.012):ob?.radius??1;el("radius").disabled=!["sphere","hair"].includes(ob?.type);
 setVec("wind",sample(ob?.wind,t,[0,0,0]));el("wind").querySelectorAll("input").forEach(e=>e.disabled=ob?.type!=="hair");
 el("tipRatio").value=ob?.tipRatio??.15;el("hairFrequency").value=ob?.frequency??2;for(const id of ["tipRatio","hairFrequency"])el(id).disabled=ob?.type!=="hair";
 for(const [id,def] of [["rotation",[0,0,0]],["scale",[1,1,1]]]){
  setVec(id,sample(ob?.[id],t,def));el(id).querySelectorAll("input").forEach(e=>e.disabled=!["mesh","hair"].includes(ob?.type));
 }
 el("color").value=linearHex(sample(mat.albedo,t,[.8,.8,.8]).map(x=>Math.max(0,Math.min(1,x))));
 el("metal").value=sample(mat.metallic,t,0);el("rough").value=sample(mat.roughness,t,.5);
 for(const id of ["color","metal","rough","remove"])el(id).disabled=!ob;
 el("position").querySelectorAll("input").forEach(e=>e.disabled=!ob||ob.type==="quad");
 const inline=ob?.type==="mesh"&&Array.isArray(ob.vertices)&&ob.vertices.length>0;
 vertexIndex=inline?Math.min(vertexIndex,ob.vertices.length-1):0;
 el("vertexIndex").max=inline?ob.vertices.length-1:0;el("vertexIndex").value=vertexIndex;el("vertexIndex").disabled=!inline;
 setVec("vertexOffset",inline?vertexOffset(ob,vertexIndex,t):[0,0,0]);el("vertexOffset").querySelectorAll("input").forEach(e=>e.disabled=!inline);
 const morphs=ob?.type==="mesh"&&Array.isArray(ob.morphs)?ob.morphs:[];
 const morphSelect=el("morphSelect"),previous=morphSelect.value;
 morphSelect.replaceChildren(...morphs.map((m,i)=>new Option(m.name??("Morph "+(i+1)),String(i))));
 if([...morphSelect.options].some(o=>o.value===previous))morphSelect.value=previous;
 const morph=morphs[Number(morphSelect.value)];
 morphSelect.disabled=!morphs.length;el("morphWeight").disabled=!morph;
 el("morphWeight").value=morph?sample(morph.weight,t,0):0;
 el("modifierType").disabled=el("addModifier").disabled=ob?.type!=="mesh";
 el("removeModifier").disabled=!(ob?.modifiers?.length);el("modifierList").textContent=(ob?.modifiers??[]).map((m,i)=>(i+1)+". "+m.type).join(" → ")||"No modifiers";
 const pose=cameraPose(scene,t);setVec("camera",pose.position);
 el("camera").querySelectorAll("input").forEach(e=>e.disabled=cam.followOffset!==undefined);
 el("focus").disabled=!!cam.autoFocus;
 setVec("target",pose.target);el("target").querySelectorAll("input").forEach(e=>e.disabled=cam.trackObject!==undefined);
 el("roll").value=sample(cam.roll,ct,0);
 el("shutter").value=scene.render.shutter??0;el("temporalSteps").value=scene.render.temporalSteps??1;
 el("fov").value=sample(cam.fov,ct,55);el("focus").value=pose.focusDistance;el("aperture").value=sample(cam.apertureRadius,ct,0);
 for(const id of ["width","height","fps","frames","samples"])el(id).value=scene.render[id];
 syncTrackKeys();syncShots();draw();
}
const track=(o,key,value,fallback)=>{o[key]=setTrack(o[key],sceneTime(),value,el("key").checked,fallback);};
function snapshot(){return {scene:clone(scene),selected,vertexIndex,time:time()};}
function restore(s){scene=clone(s.scene);selected=Math.max(0,Math.min(s.selected,scene.objects.length-1));vertexIndex=s.vertexIndex;el("time").max=duration();el("time").value=Math.max(0,Math.min(s.time,duration()));}
function refreshHistory(){el("undo").disabled=!history.canUndo;el("redo").disabled=!history.canRedo;}
function transaction(fn){
 const before=snapshot();
 try{fn();validate(scene);sync();history.record(before,snapshot());refreshHistory();return true;}
 catch(e){restore(before);try{sync();}catch{}message(e.message);return false;}
}
function action(fn){return ()=>{if(transaction(fn))message("");};}
function navigateHistory(redo){
 stop();
 const next=redo?history.redo(snapshot()):history.undo(snapshot());
 if(next){restore(next);sync();message(redo?"Edit restored":"Edit undone");}
}
el("undo").onclick=()=>navigateHistory(false);
el("redo").onclick=()=>navigateHistory(true);
document.addEventListener("keydown",event=>{
 const tag=event.target?.tagName;
 if(["INPUT","TEXTAREA","SELECT"].includes(tag)||event.target?.isContentEditable)return;
 if((event.ctrlKey||event.metaKey)&&!event.altKey&&["z","y"].includes(event.key.toLowerCase())){
  event.preventDefault();navigateHistory(event.shiftKey||event.key.toLowerCase()==="y");
 }
});
function number(id,min,max){const n=Number(el(id).value);if(!Number.isFinite(n)||n<min||n>max)throw Error("Invalid "+id);return n;}
el("objects").onchange=action(()=>{selected=Number(el("objects").value);vertexIndex=0;});
el("add").onclick=action(()=>{scene.objects.push({type:"sphere",name:"Sphere "+(scene.objects.length+1),position:[0,0,0],radius:.7,material:{albedo:[.4,.5,.65],roughness:.5,metallic:0}});selected=scene.objects.length-1;});
el("addMesh").onclick=action(()=>{scene.objects.push({name:"Editable mesh",type:"mesh",vertices:[[-.7,-.7,0],[.7,-.7,0],[.7,.7,0],[-.7,.7,0],[0,0,-.5]],faces:[[0,1,4],[1,2,4],[2,3,4],[3,0,4]],material:{albedo:[.2,.5,.7],smooth:true}});selected=scene.objects.length-1;vertexIndex=0;});
el("vertexIndex").onchange=action(()=>{vertexIndex=Math.round(number("vertexIndex",0,current().vertices.length-1));});
el("vertexOffset").onchange=action(()=>editVertex(current(),vertexIndex,sceneTime(),readVec("vertexOffset"),el("key").checked));
el("morphSelect").onchange=()=>sync();
el("morphWeight").onchange=action(()=>editMorphWeight(current(),Number(el("morphSelect").value),sceneTime(),number("morphWeight",-10,10),el("key").checked));
el("addModifier").onclick=action(()=>{const o=current();if(o?.type!=="mesh")return;o.modifiers??=[];if(o.modifiers.length>=8)throw Error("Maximum eight modifiers");const type=el("modifierType").value;o.modifiers.push(type==="smooth"?{type,iterations:2,strength:.5}:type==="subdivide"?{type,levels:1}:{type:"cleanup"});});
el("removeModifier").onclick=action(()=>current()?.modifiers?.pop());
el("remove").onclick=action(()=>{if(current())scene.objects.splice(selected,1);selected=Math.max(0,Math.min(selected,scene.objects.length-1));});
el("position").onchange=action(()=>{if(current())track(current(),"position",readVec("position"),[0,0,0]);});
for(const [id,def] of [["rotation",[0,0,0]],["scale",[1,1,1]]])el(id).onchange=action(()=>{if(["mesh","hair"].includes(current()?.type))track(current(),id,readVec(id),def);});
el("radius").onchange=action(()=>{if(current()?.type==="sphere")current().radius=number("radius",.01,1000);else if(current()?.type==="hair")track(current(),"radius",number("radius",.0001,1),.012);});
el("wind").onchange=action(()=>{if(current()?.type==="hair")track(current(),"wind",readVec("wind"),[0,0,0]);});
el("tipRatio").onchange=action(()=>{if(current()?.type==="hair")current().tipRatio=number("tipRatio",.001,1);});
el("hairFrequency").onchange=action(()=>{if(current()?.type==="hair")current().frequency=number("hairFrequency",0,30);});
for(const [id,k,def,read] of [["color","albedo",[.8,.8,.8],()=>hexLinear(el("color").value)],["metal","metallic",0,()=>number("metal",0,1)],["rough","roughness",.5,()=>number("rough",0,1)]]){
 el(id).onchange=action(()=>{if(current()){current().material??={};track(current().material,k,read(),def);}});
}
function cameraTrack(key,value,fallback){const {camera,time}=activeCamera(scene,sceneTime());camera[key]=setTrack(camera[key],time,value,el("key").checked,fallback);}
el("camera").onchange=action(()=>cameraTrack("position",readVec("camera"),[0,1,-5]));
el("target").onchange=action(()=>cameraTrack("target",readVec("target"),[0,0,0]));
for(const [id,key,min,max,def] of [["roll","roll",-100,100,0],["fov","fov",10,120,55],["focus","focusDistance",.01,10000,5],["aperture","apertureRadius",0,10,0]])el(id).onchange=action(()=>cameraTrack(key,number(id,min,max),def));
for(const [id,min,max] of [["width",1,4096],["height",1,4096],["fps",1,120],["frames",1,10000],["samples",1,1024]])el(id).onchange=action(()=>{scene.render[id]=Math.round(number(id,min,max));});
el("shutter").onchange=action(()=>{scene.render.shutter=number("shutter",0,1);});
el("temporalSteps").onchange=action(()=>{scene.render.temporalSteps=Math.round(number("temporalSteps",1,Math.min(64,scene.render.samples)));});
el("samples").onchange=action(()=>{scene.render.samples=Math.round(number("samples",1,1024));if(scene.render.temporalSteps)scene.render.temporalSteps=Math.min(scene.render.temporalSteps,scene.render.samples);});
el("time").oninput=sync;
function stop(){playing=false;cancelAnimationFrame(handle);el("play").textContent="Play";}
el("play").onclick=()=>{if(playing){stop();return;}playing=true;el("play").textContent="Pause";start=performance.now()-1000*time();const loop=now=>{if(!playing)return;let t=(now-start)/1000;if(t>=duration()){el("time").value=duration();sync();stop();return;}el("time").value=t;sync();handle=requestAnimationFrame(loop);};handle=requestAnimationFrame(loop);};
el("open").onclick=()=>el("file").click();
el("file").onchange=async()=>{try{const f=el("file").files[0];if(!f)return;if(f.size>8*1024*1024)throw Error("Scene file too large");let d=validate(JSON.parse(await f.text()));stop();if(transaction(()=>{scene=d;selected=0;vertexIndex=0;el("time").value=0;}))message("Scene loaded (Undo restores previous scene)");}catch(e){message(e.message);}finally{el("file").value="";}};
el("save").onclick=()=>{try{validate(scene);const url=URL.createObjectURL(new Blob([JSON.stringify(scene,null,2)+"\n"],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="fusion-scene.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);message("Scene JSON exported. Keep its relative assets beside the file.");}catch(e){message(e.message);}};

function chosenTrack(){
 const [scope,key]=el("trackSelect").value.split(":");
 if(scope==="camera"){
  const t=sceneTime(),active=activeCamera(scene,t);
  return {owner:active.camera,key,offset:t-active.time,localTime:active.time};
 }
 const ob=current();
 if(!ob)return {owner:null,key,offset:0,localTime:sceneTime()};
 if(scope==="morph")return {owner:ob.type==="mesh"?ob.morphs?.[Number(el("morphSelect").value)]:null,key,offset:0,localTime:sceneTime()};
 if(scope==="object"&&(ob.type==="quad"||(["rotation","scale"].includes(key)&&!["mesh","hair"].includes(ob.type))))return {owner:null,key,offset:0,localTime:sceneTime()};
 return {owner:scope==="material"?ob.material:ob,key,offset:0,localTime:sceneTime()};
}
function syncTrackKeys(){
 const {owner,key}=chosenTrack(),keys=owner?.[key]?.keys;
 const select=el("trackKey"),prior=select.value;
 select.replaceChildren(...(Array.isArray(keys)?keys:[]).map((k,i)=>new Option(k.time.toFixed(4)+" s — "+JSON.stringify(k.value),String(i))));
 if([...select.options].some(o=>o.value===prior))select.value=prior;
 const valid=Array.isArray(keys)&&keys.length>0;
 for(const id of ["trackKey","keyJump","keyMove","keyDelete","keyInterp"])el(id).disabled=!valid;
 if(valid)el("keyInterp").value=keys[Number(select.value)]?.interpolation??"linear";
}
function mutateKey(op,value){
 const {owner,key}=chosenTrack();
 if(!owner)throw Error("Select a valid track");
 owner[key]=editTrackKey(owner[key],Number(el("trackKey").value),op,value);
}
el("trackSelect").onchange=syncTrackKeys;
el("trackKey").onchange=syncTrackKeys;
el("keyJump").onclick=()=>{const {owner,key,offset}=chosenTrack(),k=owner?.[key]?.keys?.[Number(el("trackKey").value)],speed=scene.render.motionSpeed??1;
 if(!k||speed<=0)return;
 const target=(k.time+offset)/speed;
 if(target<0||target>duration()){message("Key lies outside the visible timeline");return;}
 stop();el("time").value=target;sync();
};
el("keyMove").onclick=action(()=>{stop();mutateKey("move",chosenTrack().localTime);});
el("keyDelete").onclick=action(()=>{stop();mutateKey("remove");});
el("keyInterp").onchange=action(()=>mutateKey("interpolation",el("keyInterp").value));


function syncShots(){
 const select=el("shotSelect"),old=select.value,shots=scene.shots??[];
 select.replaceChildren(...shots.map((s,i)=>new Option((i+1)+": "+s.start.toFixed(3)+" – "+s.end.toFixed(3)+" s",String(i))));
 if([...select.options].some(o=>o.value===old))select.value=old;
 for(const id of ["shotSelect","shotSplit","shotRemove"])el(id).disabled=!shots.length;
}
el("shotAdd").onclick=action(()=>{
 stop();
 const max=scene.render.frames/scene.render.fps*(scene.render.motionSpeed??1),start=number("shotStart",0,max),end=number("shotEnd",0,max);
 const t=sceneTime(),{camera,time:local}=activeCamera(scene,t),pose=cameraPose(scene,t);
 const c={position:pose.position,target:pose.target,fov:sample(camera.fov,local,55),roll:sample(camera.roll,local,0),focusDistance:pose.focusDistance,apertureRadius:sample(camera.apertureRadius,local,0),up:sample(camera.up,local,[0,1,0])};
 scene.shots=addCameraShot(scene.shots??[],start,end,c);
});
el("shotSplit").onclick=action(()=>{stop();scene.shots=splitCameraShot(scene.shots??[],Number(el("shotSelect").value),sceneTime());});
el("shotRemove").onclick=action(()=>{stop();const i=Number(el("shotSelect").value);if(scene.shots?.[i])scene.shots.splice(i,1);});

let videoURL;
el("render").onclick=async()=>{
 const btn=el("render");btn.disabled=true;
 try{
  const doc=clone(validate(scene));let r=doc.render;
  const scale=Math.min(1,320/r.width,240/r.height);
  r.width=Math.max(16,Math.floor(r.width*scale/2)*2);r.height=Math.max(16,Math.floor(r.height*scale/2)*2);
  r.frames=Math.min(r.frames,24);r.samples=Math.min(r.samples,8);r.temporalSteps=Math.min(r.temporalSteps??1,r.samples);r.fps=Math.min(r.fps,60);
  message("Native CPU rendering preview...");
  const session=await fetch("/api/session",{cache:"no-store"});if(!session.ok)throw Error("Local render bridge unavailable");
  const {token}=await session.json();if(!token)throw Error("Local render bridge unavailable");
  const result=await fetch("/api/render",{method:"POST",headers:{"Content-Type":"application/json","X-Fusion-Token":token},body:JSON.stringify(doc)});
  if(!result.ok){const data=await result.json();throw Error(data.error||"Native render failed");}
  const blob=await result.blob();if(blob.type!=="video/mp4")throw Error("Expected MP4");
  if(videoURL)URL.revokeObjectURL(videoURL);videoURL=URL.createObjectURL(blob);
  el("video").src=videoURL;el("video").hidden=false;el("download").href=videoURL;el("download").hidden=false;
  message("Native MP4 ready: "+r.width+" × "+r.height+", "+r.frames+" frames.");
 }catch(e){message(e.message);}finally{btn.disabled=false;}
};
el("generate").onclick=async()=>{
 const btn=el("generate"),prompt=el("prompt").value.trim();if(!prompt){message("Enter a scene description");return;}
 if(!confirm("Replace current scene with generated scene? Save first if needed."))return;
 btn.disabled=true;
 try{
  message("Requesting a scene plan from the local model...");
  const session=await fetch("/api/session",{cache:"no-store"});if(!session.ok)throw Error("Local bridge unavailable");
  const {token}=await session.json();
  const res=await fetch("/api/generate",{method:"POST",headers:{"Content-Type":"application/json","X-Fusion-Token":token},body:JSON.stringify({prompt})});
  const data=await res.json();if(!res.ok)throw Error(data.error||"Generation failed");
  const next=validate(data);stop();if(transaction(()=>{scene=next;selected=0;vertexIndex=0;el("time").value=0;}))message("Editable scene generated (Undo restores previous scene)");
 }catch(e){message(e.message);}finally{btn.disabled=false;}
};
sync();
