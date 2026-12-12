#include "fusion3d/scene_document.hpp"
int main(){
 using namespace fusion3d;
 auto rig=Json::parse(R"({"joints":[{"parent":-1},{"parent":0,"bindTranslation":[0,2,0]}],"retarget":{"channels":[{"joint":0,"sourceBind":[1,0,0,0],"sourceRotation":{"keys":[{"time":0,"value":[1,0,0,0]},{"time":1,"value":[0.70710678,0,0,0.70710678]}]}}]}})");
 auto pose=evaluateRig(rig,1);auto p=glm::vec3(poseMatrices(pose.joints)[1][3]);
 if(std::abs(p.x+2)>1e-5f||std::abs(p.y)>1e-5f)return 1;
 Mesh mesh;mesh.vertices={{0,0,0}};
 Json doc={{"objects",Json::array({Json{{"name","Character"},{"type","mesh"},{"position",Json::array({3,0,0})},{"rig",rig}}})}};
 auto attached=attachMesh(mesh,Transform{},Json{{"object","Character"},{"joint",1}},doc,1);
 if(std::abs(attached.vertices[0].x-1)>1e-5f||std::abs(attached.vertices[0].y)>1e-5f)return 2;
 auto scene=Json::parse(R"({"camera":{"position":[0,0,-5],"target":[0,0,0]},"objects":[{"type":"mesh","name":"Character","vertices":[[0,0,0],[1,0,0],[0,1,0]],"faces":[[0,1,2]],"rig":{"autoWeights":true,"joints":[{"parent":-1,"translation":[1,0,0]}]}},{"type":"hair","strands":[[[0,0,0],[0,1,0]]],"radius":0.05,"attachment":{"object":"Character","joint":0}}]})");
 auto frame=documentFrame(scene,0);
 if(frame.world.triangles.size()!=11||frame.world.triangles[1].a.x<.94f)return 3;
 try{attachMesh(mesh,Transform{},Json{{"object","Character"},{"joint",9}},doc,0);return 4;}catch(const std::invalid_argument&){}
 return 0;
}
