#include "fusion3d/scene_document.hpp"
int main(){
 using namespace fusion3d;
 auto normal=std::make_shared<Texture>(1,1,std::vector<RGB>{{192,128,255}});
 auto doc=Json::parse(R"({"camera":{"position":[0,0,-5],"target":[0,0,0]},"light":{"position":[-3,4,-4],"power":[0,0,0],"radius":0.5},"lights":[{"position":[3,4,-2],"power":[20,20,20],"radius":1}],"objects":[{"type":"mesh","vertices":[[-1,-1,0],[1,-1,0],[0,1,0]],"faces":[[0,1,2]],"uv":[[0,0],[1,0],[0.5,1]],"material":{"normalMap":"normal.png","normalStrength":1,"emission":[0.2,0,0]}}]})");
 auto f=documentFrame(doc,0,{},[&](const std::string&)->std::shared_ptr<const Texture>{return normal;});
 if(f.world.additionalLights.size()!=1||f.world.additionalLights[0].radius!=1||f.world.light.radius!=.5f)return 1;
 RayHit h;if(!f.world.hit({{0,0,-2},{0,0,1}},h))return 2;
 if(std::abs(h.normal.x)<.3f||h.geometricNormal.z>-.99f||std::abs(h.material.emission.x-.2f)>1e-5f)return 3;
 auto p=rayImage(f.world,f.camera,32,24,8,2);if(p.size()!=768)return 4;
 for(auto c:p)if(c.r>0)return 0;return 5;
}
