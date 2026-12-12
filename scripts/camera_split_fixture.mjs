import {writeFileSync} from "node:fs";
import {splitCameraShot} from "../editor/scene.mjs";
const out=process.argv[2];
const camera={position:{keys:[{time:0,value:[0,1,-5],interpolation:"cubic",outTangent:[.6,0,0]},{time:1,value:[1,1,-5],inTangent:[.2,0,0]}]},target:{keys:[{time:0,value:[0,0,0],interpolation:"smooth"},{time:1,value:[.2,0,0]}]},fov:{keys:[{time:0,value:45,interpolation:"step"},{time:.5,value:50},{time:1,value:55}]},roll:{keys:[{time:0,value:0},{time:1,value:.1}]}};
const scene={render:{width:96,height:96,fps:16,frames:16,samples:4},camera:{position:[0,0,-5],target:[0,0,0]},shots:[{start:0,end:1,camera}],objects:[{type:"sphere",name:"Sphere",radius:.7,position:[0,0,0],material:{albedo:[.3,.5,.7]}}]};
writeFileSync(out+"/before.json",JSON.stringify(scene));
scene.shots=splitCameraShot(scene.shots,0,.375);
writeFileSync(out+"/after.json",JSON.stringify(scene));
