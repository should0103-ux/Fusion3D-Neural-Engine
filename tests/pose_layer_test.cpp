#include "fusion3d/scene_document.hpp"
int main(){
 using namespace fusion3d;
 std::vector<Joint> a(2),b(2);a[1].parent=b[1].parent=0;
 b[0].translation={2,0,0};b[1].rotation=glm::angleAxis(1.f,glm::vec3(0,0,1));
 blendPose(a,b,.5f,{1,0});
 if(std::abs(a[0].translation.x-1)>1e-6f||std::abs(a[1].rotation.w-1)>1e-6f)return 1;
 a[1].limit.enabled=true;a[1].limit.minimum={0,0,-.2f};a[1].limit.maximum={0,0,.2f};
 blendPose(a,b,1,{0,1});
 if(std::abs(glm::eulerAngles(a[1].rotation).z-.2f)>1e-5f)return 2;
 auto track=Json::parse(R"({"keys":[{"time":0,"value":[1,0,0,0]},{"time":2,"value":[0.70710678,0,0,0.70710678]}]})");
 auto q=animatedQuaternion(track,1);auto p=q*glm::vec3(1,0,0);
 if(std::abs(p.x-.70710678f)>1e-5f||std::abs(p.y-.70710678f)>1e-5f)return 3;
 auto rig=Json::parse(R"({"rig":{"joints":[{"parent":-1},{"parent":0,"bindTranslation":[1,0,0],"limits":{"min":[0,0,-0.3],"max":[0,0,0.3]}}],"weights":[{"joints":[1],"values":[1]}],"layers":[{"weight":0.5,"channels":[{"joint":0,"translation":[2,0,0]},{"joint":1,"rotation":[0,0,1],"mask":1}]}]}})");
 Mesh mesh;mesh.vertices={{2,0,0}};auto out=documentDeform(mesh,rig,0);
 if(std::abs(out.vertices[0].x-(2+std::cos(.3f)))>1e-5f||std::abs(out.vertices[0].y-std::sin(.3f))>1e-5f)return 4;
 std::vector<Joint> ik(2);ik[1].parent=0;ik[1].translation={1,0,0};ik[0].limit.enabled=true;ik[0].limit.minimum={0,0,0};ik[0].limit.maximum={0,0,.2f};
 solveIK(ik,1,0,{0,1,0});
 if(std::abs(glm::eulerAngles(ik[0].rotation).z-.2f)>1e-4f)return 5;
 return 0;
}
