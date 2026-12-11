#include "fusion3d/pathtrace.hpp"
int main(int argc,char** argv){
 using namespace fusion3d;
 RayWorld world;
 world.spheres={{{-1.1f,0,0},1,{{.9f,.53f,.15f},.95f,.12f}},{{1.15f,-.15f,.25f},.85f,{{.14f,.48f,.8f},0,.55f}}};
 Surface ground{{.62f,.65f,.68f},0,.8f};
 world.triangles={{{-20,-1,-20},{20,-1,-20},{20,-1,20},ground},{{-20,-1,-20},{20,-1,20},{-20,-1,20},ground}};
 CinematicCamera camera;camera.position={0,1.6f,-6.5f};camera.target={0,-.1f,0};camera.verticalFov=40;
 auto p=rayImage(world,camera,400,300,32);saveRayImage(argc>1?argv[1]:"ray-demo.ppm",400,300,p);
}
