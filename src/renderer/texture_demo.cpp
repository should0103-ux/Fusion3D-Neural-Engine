#include "fusion3d/scene_document.hpp"
int main(int argc,char** argv){
 using namespace fusion3d;
 std::vector<RGB> colors;for(int y=0;y<128;y++)for(int x=0;x<128;x++)colors.push_back(((x/16+y/16)%2)?RGB{210,170,95}:RGB{35,65,95});
 auto tex=std::make_shared<Texture>(128,128,std::move(colors));
 RayWorld world;Surface s{{1,1,1},.25f,.4f};s.colorMap=tex;
 world.spheres.push_back({{0,0,0},1,s});
 Surface floor{{.55f,.58f,.62f},0,.7f};world.triangles={{{-20,-1,-20},{20,-1,-20},{20,-1,20},floor},{{-20,-1,-20},{20,-1,20},{-20,-1,20},floor}};
 CinematicCamera camera;camera.position={0,1,-4};camera.target={0,0,0};camera.verticalFov=42;
 saveRayImage(argc>1?argv[1]:"ray-texture.ppm",320,240,rayImage(world,camera,320,240,24));
}
