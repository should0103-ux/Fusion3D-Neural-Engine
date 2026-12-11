#include "fusion3d/scene_document.hpp"
int main(){
 using namespace fusion3d;
 auto doc=Json::parse(R"({"camera":{"position":[0,0,-5],"target":[0,0,0]},"objects":[{"type":"sphere","radius":1,"position":{"keys":[{"time":0,"value":[0,0,0]},{"time":2,"value":[2,0,0]}]}}]})");
 auto f=documentFrame(doc,1);if(f.world.spheres.size()!=1||f.world.spheres[0].center.x!=1)return 1;
 auto p=rayImage(f.world,f.camera,32,24,2);return p.size()==768?0:2;
}
