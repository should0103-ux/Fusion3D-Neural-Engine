#include "fusion3d/scene_document.hpp"
int main(){
 using namespace fusion3d;
 auto scalarTrack=Json::parse(R"({"keys":[{"time":0,"value":0,"interpolation":"cubic","outTangent":4},{"time":2,"value":2,"inTangent":0}]})");
 if(std::abs(animatedScalar(scalarTrack,1)-2.f)>1e-6f)return 1;
 auto path=Json::parse(R"({"keys":[{"time":0,"value":[0,0,-5],"interpolation":"cubic","outTangent":[4,0,0]},{"time":2,"value":[2,0,-5]}]})");
 auto p=animatedVector(path,1);
 if(std::abs(p.x-2)>1e-6f||p.z!=-5)return 2;
 auto doc=Json::parse(R"({"camera":{"position":[0,0,-5],"target":[0,0,0],"roll":1.57079632679},"objects":[]})");
 auto f=documentFrame(doc,0);
 if(f.camera.up.x<.999f||std::abs(f.camera.up.y)>1e-5f)return 3;
 doc["camera"]["position"]={0,5,0};doc["camera"]["up"]={0,0,1};doc["camera"]["roll"]=0;
 auto vertical=documentFrame(doc,0);if(vertical.camera.up.z<.999f)return 4;
 return 0;
}
