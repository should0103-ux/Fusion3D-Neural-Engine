#include "fusion3d/scene_render.hpp"
int main(){
 using namespace fusion3d;
 CinematicCamera c;auto p=c.project({0,0,0},640,480);if(p.x!=320||p.y!=240||p.z!=5)return 1;
 auto a=c.project({1,0,0},640,480);c.verticalFov=30;auto b=c.project({1,0,0},640,480);if(b.x<=a.x)return 2;
 c.position={5,0,0};p=c.project({0,0,0},640,480);if(p.x!=320||p.z!=5)return 3;
 Transform t;t.position={2,3,4};t.scale={2,2,2};auto v=transformed({1,1,1},t);if(v.x!=4||v.y!=5||v.z!=6)return 4;
 Mesh m{{{-1,-1,0},{0,1,0},{1,-1,0}},{{0,1,2}}};Solid img(64,64);c=CinematicCamera{};
 renderObject(img,m,Transform{},{{255,0,0}},c,{{0,0,-1},1,0},64,64);
 return img.at(32,32).r==255?0:5;
}
