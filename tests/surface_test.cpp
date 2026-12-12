#include "fusion3d/scene_document.hpp"
int main(){
 using namespace fusion3d;
 V3 out;
 if(!refractDielectric({0,0,1},{0,0,-1},1.f/1.5f,out)||std::abs(out.z-1)>1e-6f)return 1;
 if(std::abs(dielectricFresnel(1,1.f/1.5f)-.04f)>1e-5f)return 2;
 if(refractDielectric({.8660254f,0,.5f},{0,0,-1},1.5f,out))return 3;
 RayWorld world;Surface glass;glass.transmission=1;glass.ior=1.5f;glass.albedo={1,1,1};
 world.spheres.push_back({{0,0,0},1,glass});
 RayHit a,b;
 if(!world.hit({{0,0,-3},{0,0,1}},a)||!a.frontFace)return 4;
 if(!world.hit({{0,0,0},{0,0,1}},b)||b.frontFace)return 5;
 Mesh mesh;mesh.vertices={{0,0,0},{1,0,0},{0,1,0},{0,0,1}};mesh.faces={{0,1,2},{0,3,1}};
 Surface smooth;smooth.smooth=true;RayWorld soft;soft.addMesh(mesh,Transform{},smooth);
 RayHit h;if(!soft.hit({{.1f,.1f,-2},{0,0,1}},h)||std::abs(h.normal.y)<.1f||std::abs(h.geometricNormal.z)<.99f)return 6;
 auto material=documentMaterial(Json::parse(R"({"transmission":0.9,"ior":1.33,"smooth":true})"));
 if(std::abs(material.transmission-.9f)>1e-6f||std::abs(material.ior-1.33f)>1e-6f||!material.smooth)return 7;
 auto img=rayImage(world,CinematicCamera{},32,24,8,2);if(img.size()!=768)return 8;
 auto doc=Json::parse(R"({"camera":{"position":[0,0,-5],"target":[0,0,0]},"objects":[],"environment":{"horizon":[1,0,0],"zenith":[0,0,1],"strength":{"keys":[{"time":0,"value":1},{"time":2,"value":3}]}}})");
 auto frame=documentFrame(doc,1);
 auto e=frame.world.environment({0,0,1});
 if(std::abs(e.x-1)>1e-6f||std::abs(e.z-1)>1e-6f||e.y!=0)return 9;
 auto rgb=rayImage(frame.world,frame.camera,16,16,2);
 if(rgb.size()!=256||rgb[128].g!=0)return 10;
 return 0;
}
