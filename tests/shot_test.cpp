#include "fusion3d/scene_document.hpp"
int main(){
 using namespace fusion3d;
 auto doc=Json::parse(R"({"camera":{"position":[0,0,-5],"target":[0,0,0]},"shots":[{"start":1,"end":2,"camera":{"position":[3,0,-5],"target":[0,0,0],"fov":{"keys":[{"time":0,"value":40,"interpolation":"step"},{"time":0.5,"value":60}]}}}],"objects":[{"type":"sphere","radius":1,"position":{"keys":[{"time":0,"value":[0,0,0],"interpolation":"smooth"},{"time":2,"value":[2,0,0]}]}}]})");
 auto a=documentFrame(doc,.5f),b=documentFrame(doc,1.25f),c=documentFrame(doc,1.5f),d=documentFrame(doc,2.f);
 if(a.camera.position.x!=0||b.camera.position.x!=3||b.camera.verticalFov!=40||c.camera.verticalFov!=60||d.camera.position.x!=0)return 1;
 if(std::abs(a.world.spheres[0].center.x-.3125f)>1e-6f)return 2;
 doc["shots"].push_back(doc["shots"][0]);
 try{documentFrame(doc,1);return 3;}catch(const std::invalid_argument&){}
 return 0;
}
