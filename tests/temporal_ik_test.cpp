#include "fusion3d/motion_blur.hpp"
int main(){
 using namespace fusion3d;
 auto doc=Json::parse(R"({"camera":{"position":[0,0,-5],"target":[0,0,0]},"objects":[],"shots":[{"start":1,"end":2,"camera":{"position":[0,0,-5],"target":[0,0,0]}}]})");
 auto ts=shutterTimes(doc,24,24,1,1,4);
 if(ts.size()!=4||ts.front()<1||ts.back()>=1+1.f/48)return 1;
 auto eval=[&](float t){auto f=documentFrame(doc,t);f.world.spheres.push_back({{(t-1)*30,0,0},.5f,{}});return f;};
 auto single=renderTemporal({1},32,24,8,eval,1);auto f=eval(1);
 auto sharp=rayImage(f.world,f.camera,32,24,8,1);
 for(size_t i=0;i<single.size();i++)if(single[i].r!=sharp[i].r||single[i].g!=sharp[i].g||single[i].b!=sharp[i].b)return 2;
 auto blurred=renderTemporal(ts,32,24,8,eval,2);
 bool different=false;for(size_t i=0;i<sharp.size();i++)if(blurred[i].r!=sharp[i].r||blurred[i].g!=sharp[i].g||blurred[i].b!=sharp[i].b)different=true;
 if(!different)return 3;
 std::vector<Joint> joints(3);joints[1].parent=0;joints[1].translation={1,0,0};joints[2].parent=1;joints[2].translation={1,0,0};
 if(solveIK(joints,2,0,{1,1,0},64)>.01f)return 4;
 if(std::abs(glm::length(glm::vec3(poseMatrices(joints)[2][3])-glm::vec3(poseMatrices(joints)[1][3]))-1)>.001f)return 5;
 auto rig=Json::parse(R"({"rig":{"joints":[{"parent":-1},{"parent":0,"bindTranslation":[1,0,0]},{"parent":1,"bindTranslation":[1,0,0]}],"weights":[{"joints":[2],"values":[1]}],"ik":[{"root":0,"tip":2,"target":[1,1,0]}]}})");
 Mesh mesh;mesh.vertices={{2,0,0}};auto out=documentDeform(mesh,rig,0);auto p=out.vertices[0];
 if(std::hypot(p.x-1,p.y-1)>.02f)return 6;
 return 0;
}
