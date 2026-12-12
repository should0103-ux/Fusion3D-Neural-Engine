#include "fusion3d/scene_document.hpp"
int main(){
 using namespace fusion3d;
 auto tex=std::make_shared<Texture>(2,1,std::vector<RGB>{{255,0,0},{0,255,0}});
 auto doc=Json::parse(R"({"camera":{"position":[0,0,-5],"target":[0,0,0]},"objects":[{"type":"mesh","vertices":[[-1,-1,0],[1,-1,0],[0,1,0]],"faces":[[0,1,2]],"uv":[[0,0],[1,0],[0.5,1]],"material":{"albedo":[1,1,1],"colorMap":"color.png","roughness":0.8,"roughnessMap":"rough.png","metallic":1,"metallicMap":"rough.png"}}]})");
 auto rough=std::make_shared<Texture>(1,1,std::vector<RGB>{{128,128,128}});
 auto f=documentFrame(doc,0,{},[&](const std::string& name)->std::shared_ptr<const Texture>{return name=="color.png"?tex:rough;});
 f.world.buildAcceleration();RayHit l,r;
 if(!f.world.hit({{-.4f,0,-2},{0,0,1}},l)||!f.world.hit({{.4f,0,-2},{0,0,1}},r))return 1;
 if(l.material.albedo.x!=1||l.material.albedo.y!=0||r.material.albedo.x!=0||r.material.albedo.y!=1)return 2;
 if(std::abs(l.material.roughness-.8f*128/255)>1e-5f||std::abs(l.material.metallic-128.f/255)>1e-5f)return 3;
 auto p=rayImage(f.world,f.camera,32,24,4,2);return p.size()==768?0:4;
}
