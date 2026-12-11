#include "fusion3d/physics.hpp"
#include "fusion3d/scene_render.hpp"
#include <filesystem>
#include <cstdio>
using namespace fusion3d;
int main(int argc,char** argv){
 std::filesystem::path dir=argc>1?argv[1]:"physics-frames";std::filesystem::create_directories(dir);
 Mesh cube;for(int i=0;i<8;i++)cube.vertices.push_back({i&1?1.f:-1.f,i&2?1.f:-1.f,i&4?1.f:-1.f});
 constexpr int q[6][4]={{0,2,3,1},{4,5,7,6},{0,4,6,2},{1,3,7,5},{0,1,5,4},{2,6,7,3}};
 for(auto& f:q){cube.faces.push_back({size_t(f[0]),size_t(f[1]),size_t(f[2])});cube.faces.push_back({size_t(f[0]),size_t(f[2]),size_t(f[3])});}
 PhysicsWorld physics;physics.box({3,.15f,3},{0,-.15f,0},0);
 auto id=physics.box({.5f,.5f,.5f},{0,3,0},1);
 Scene scene;auto box=scene.create("Falling cube"),floor=scene.create("Floor");
 auto& ground=scene.get(floor).transform;ground.scale={3,.15f,3};ground.position={0,-.15f,0};
 auto& t=scene.get(box).transform;t.scale={.5f,.5f,.5f};
 CinematicCamera c;c.position={5,3,-7};c.target={0,1,0};
 for(int i=0;i<48;i++){
  auto pose=physics.transform(id);auto p=pose.getOrigin();t.position={float(p.x()),float(p.y()),float(p.z())};
  btScalar yaw,pitch,roll;pose.getBasis().getEulerYPR(yaw,pitch,roll);
  t.rotation={float(roll),float(pitch),float(yaw)};
  Solid image(640,480);renderObject(image,cube,ground,{{130,140,150}},c,{},640,480);
  renderObject(image,cube,t,{{230,170,45}},c,{},640,480);
  char name[32];std::snprintf(name,sizeof name,"frame%04d.ppm",i);image.save((dir/name).string().c_str());
  for(int j=0;j<5;j++)physics.step(1.f/120);
 }
}
