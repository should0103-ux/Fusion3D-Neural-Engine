#include "fusion3d/scene_document.hpp"
int main(){
 using namespace fusion3d;
 auto doc=Json::parse(R"({"camera":{"position":[0,0,-5],"target":[0,0,0]},"objects":[{"type":"mesh","vertices":[[0,0,0],[1,0,0],[0,1,0]],"faces":[[0,1,2]],"morphs":[{"weight":{"keys":[{"time":0,"value":0},{"time":2,"value":1}]},"delta":[[0,0,0],[0,0,0],[0,2,0]]}],"rig":{"joints":[{"parent":-1,"bindTranslation":[0,0,0],"translation":{"keys":[{"time":0,"value":[0,0,0]},{"time":2,"value":[2,0,0]}]}}],"weights":[{"joints":[0],"values":[1]},{"joints":[0],"values":[1]},{"joints":[0],"values":[1]}]}}]})");
 auto f=documentFrame(doc,1);auto q=f.world.triangles.at(0);
 if(std::abs(q.a.x-1)>1e-5f||std::abs(q.c.y-2)>1e-5f)return 1;
 doc["camera"]["apertureRadius"]=.15;
 doc["camera"]["focusDistance"]={{"keys",Json::array({{{"time",0},{"value",4}},{{"time",2},{"value",6}}})}};
 f=documentFrame(doc,1);if(f.camera.apertureRadius!=.15f||f.camera.focusDistance!=5.f)return 2;
 auto p=rayImage(f.world,f.camera,24,24,2,2);if(p.size()!=576)return 3;
 f.camera.apertureRadius=-1;
 try{rayImage(f.world,f.camera,24,24,2,2);return 4;}catch(const std::invalid_argument&){}
 return 0;
}
