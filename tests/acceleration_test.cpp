#include "fusion3d/scene_document.hpp"
int main(){
 using namespace fusion3d;
 RayWorld world;
 for(int i=0;i<20;i++){float x=float(i)*3;world.triangles.push_back({{x-1,-1,0},{x+1,-1,0},{x,1,0},{}});}
 auto original=world;world.buildAcceleration();
 for(int i=-1;i<=20;i++){
  Ray r{{float(i)*3,0,-5},{0,0,1}};RayHit a,b;bool hit=world.hit(r,a);
  if(hit!=original.hit(r,b)||(hit&&std::abs(a.t-b.t)>1e-6f))return 1;
 }
 auto a=rayImage(world,CinematicCamera{},32,24,2,1),b=rayImage(world,CinematicCamera{},32,24,2,4);
 for(size_t i=0;i<a.size();i++)if(a[i].r!=b[i].r||a[i].g!=b[i].g||a[i].b!=b[i].b)return 2;
 auto doc=Json::parse(R"({"camera":{"position":[0,0,-5],"target":[0,0,0],"fov":{"keys":[{"time":0,"value":60},{"time":2,"value":40}]}},"objects":[{"type":"mesh","asset":"demo","position":[2,0,0],"material":{"metallic":{"keys":[{"time":0,"value":0},{"time":2,"value":1}]}}}]})");
 std::vector<DocumentMeshPart> parts={{{{{-1,-1,0},{1,-1,0},{0,1,0}},{{0,1,2}}},{1,0,0}}};
 auto f=documentFrame(doc,1,[&](const std::string&)->const std::vector<DocumentMeshPart>&{return parts;});
 if(f.world.triangles.size()!=1||f.world.triangles[0].a.x!=1||f.camera.verticalFov!=50||f.world.triangles[0].material.metallic!=.5f||f.world.triangles[0].material.albedo.x!=1)return 3;
 return 0;
}
