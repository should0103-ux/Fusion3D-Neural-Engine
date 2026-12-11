#include "fusion3d/scene_render.hpp"
#include "fusion3d/timeline.hpp"
#include <filesystem>
#include <cstdio>
using namespace fusion3d;
int main(int argc,char** argv){
 std::filesystem::path dir=argc>1?argv[1]:"scene-frames";std::filesystem::create_directories(dir);
 Mesh cube;for(int i=0;i<8;i++)cube.vertices.push_back({i&1?1.f:-1.f,i&2?1.f:-1.f,i&4?1.f:-1.f});
 constexpr int q[6][4]={{0,2,3,1},{4,5,7,6},{0,4,6,2},{1,3,7,5},{0,1,5,4},{2,6,7,3}};
 for(auto& f:q){cube.faces.push_back({size_t(f[0]),size_t(f[1]),size_t(f[2])});cube.faces.push_back({size_t(f[0]),size_t(f[2]),size_t(f[3])});}
 Scene scene;auto a=scene.create("Blue"),b=scene.create("Amber");
 scene.get(a).transform.position={-1.25f,0,0};scene.get(b).transform.position={1.25f,0,0};scene.get(b).transform.scale={.6f,.6f,.6f};
 Track rotation;rotation.set(0,0);rotation.set(2,6.2831853f);
 for(int i=0;i<48;i++){
  Solid image(640,480);float angle=rotation.sample(i/24.0);CinematicCamera camera;camera.position={1.5f*std::sin(angle),1.4f,-7.f};
  scene.get(a).transform.rotation={.3f,angle,0};scene.get(b).transform.rotation={0,-angle,.3f};
  renderObject(image,cube,scene.get(a).transform,{{70,170,240}},camera,{},640,480);
  renderObject(image,cube,scene.get(b).transform,{{240,155,60}},camera,{},640,480);
  char name[32];std::snprintf(name,sizeof name,"frame%04d.ppm",i);image.save((dir/name).string().c_str());
 }
}
