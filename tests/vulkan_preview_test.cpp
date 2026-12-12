#include "fusion3d/vulkan_preview.hpp"
#include <chrono>
int main(int argc,char** argv){
 using namespace fusion3d;
 if(argc!=2)return 1;
 VulkanPreview preview(argv[1]);RayWorld world;Surface red;red.albedo={1,0,0};
 world.spheres.push_back({{0,0,0},1,red});
 Surface green;green.albedo={0,1,0};world.triangles.push_back({{-2,-1,0},{-1,-1,0},{-1.5,1,0},green});
 CinematicCamera camera;camera.verticalFov=40;
 auto img=preview.render(world,camera,96,64);if(img.size()!=6144)return 2;
 auto c=img[32*96+48];if(c.r<80||c.r<2*c.g||c.r<2*c.b)return 3;
 bool found=false;for(auto p:img)if(p.g>60&&p.g>2*p.r&&p.g>2*p.b)found=true;if(!found)return 4;
 auto bg=img[0];if(bg.b<=bg.r)return 5;
 auto again=preview.render(world,camera,96,64);for(size_t i=0;i<img.size();i++)if(img[i].r!=again[i].r||img[i].g!=again[i].g||img[i].b!=again[i].b)return 6;
 auto multi=preview.render(world,camera,96,64,8,2);
 auto multiAgain=preview.render(world,camera,96,64,8,2);
 bool different=false;
 for(size_t i=0;i<img.size();i++){
  if(multi[i].r!=multiAgain[i].r||multi[i].g!=multiAgain[i].g||multi[i].b!=multiAgain[i].b)return 7;
  if(multi[i].r!=img[i].r||multi[i].g!=img[i].g||multi[i].b!=img[i].b)different=true;
 }
 if(!different)return 8;
 RayWorld empty;empty.environmentHorizon=empty.environmentZenith={0,0,0};empty.environmentStrength=0;
 empty.light.power={0,0,0};Surface glow;glow.albedo={0,0,0};glow.emission={1,0,0};empty.spheres.push_back({{0,0,0},1,glow});
 auto emit=preview.render(empty,camera,32,32,4,2);auto center=emit[16*32+16];if(center.r<170||center.g||center.b)return 9;
 try{preview.render(world,camera,96,64,65,1);return 10;}catch(const std::invalid_argument&){}
 RayWorld many;Surface blue;blue.albedo={.1f,.4f,.8f};
 for(int y=-8;y<=8;y++)for(int x=-8;x<=8;x++)many.spheres.push_back({{x*.35f,y*.35f,1},.12f,blue});
 many.triangles.push_back({{-3,-3,2},{3,-3,2},{0,3,2},red});
 ComputeBVH tree(many);
 if(tree.nodes.size()<2||tree.nodes[0].escape!=tree.nodes.size()||tree.order.size()!=290)return 11;
 for(size_t i=0;i<tree.nodes.size();i++)if(tree.nodes[i].escape<=i||tree.nodes[i].escape>tree.nodes.size())return 12;
 auto begin=std::chrono::steady_clock::now();auto brute=preview.render(many,camera,96,64,4,2,false);
 auto middle=std::chrono::steady_clock::now();auto fast=preview.render(many,camera,96,64,4,2,true);
 auto end=std::chrono::steady_clock::now();
 for(size_t i=0;i<brute.size();i++)if(brute[i].r!=fast[i].r||brute[i].g!=fast[i].g||brute[i].b!=fast[i].b)return 13;
 RayWorld mapped;mapped.light.power={0,0,0};Surface surface;
 surface.albedo={1,1,1};surface.colorMap=std::make_shared<Texture>(2,1,std::vector<RGB>{{255,0,0},{0,255,0}});
 Triangle left{{-2,-2,0},{0,-2,0},{0,2,0},surface};left.uv={{{.25f,.5f},{.25f,.5f},{.25f,.5f}}};
 Triangle right{{0,-2,0},{2,-2,0},{0,2,0},surface};right.uv={{{.75f,.5f},{.75f,.5f},{.75f,.5f}}};
 mapped.triangles={left,right};
 auto textured=preview.render(mapped,camera,96,64);
 auto l=textured[32*96+40],r=textured[32*96+55];
 if(l.r<60||l.r<2*l.g||r.g<60||r.g<2*r.r)return 14;
 auto packed=packPreview(mapped,camera,96,64);
 if(packed[16][2]<=0||packed[16][2]!=packed[27][2])return 15;
 RayWorld normalWorld;normalWorld.light.position={3,0,-2};normalWorld.light.power={45,45,45};
 Surface white;white.albedo={.6f,.6f,.6f};
 Triangle panel{{-2,-2,0},{2,-2,0},{0,2,0},white};panel.uv={{{0,0},{1,0},{.5f,1}}};
 normalWorld.triangles={panel};
 auto flat=preview.render(normalWorld,camera,64,64);
 normalWorld.triangles[0].material.normalMap=std::make_shared<Texture>(1,1,std::vector<RGB>{{220,128,220}});
 auto bumped=preview.render(normalWorld,camera,64,64);
 if(bumped[32*64+32].r<=flat[32*64+32].r)return 16;
 normalWorld.triangles[0].material.normalStrength=0;
 auto disabled=preview.render(normalWorld,camera,64,64);
 if(disabled[32*64+32].r!=flat[32*64+32].r)return 17;
 RayWorld lamps;lamps.light.power={0,0,0};Surface gray;gray.albedo={.5f,.5f,.5f};lamps.spheres.push_back({{0,0,0},1,gray});
 auto noLamp=preview.render(lamps,camera,32,32);
 lamps.additionalLights.push_back({{0,0,-3},{30,0,0},0});
 auto lit=preview.render(lamps,camera,32,32);size_t mid=16*32+16;
 if(lit[mid].r<=noLamp[mid].r||lit[mid].g!=noLamp[mid].g)return 18;
 RayWorld glass;glass.light.power={0,0,0};glass.environmentHorizon=glass.environmentZenith={.8f,.8f,.8f};glass.environmentStrength=1;
 Surface dielectric;dielectric.albedo={1,1,1};dielectric.transmission=1;dielectric.ior=1.5f;glass.spheres.push_back({{0,0,0},1,dielectric});
 auto transparent=preview.render(glass,camera,32,32,32,5);
 if(transparent[mid].r<150||transparent[mid].g<150||transparent[mid].b<150)return 19;
 glass.spheres[0].material.transmission=0;glass.spheres[0].material.albedo={0,0,0};
 auto opaque=preview.render(glass,camera,32,32,32,5);
 if(opaque[mid].r>=transparent[mid].r)return 20;
 std::cout<<"Compute brute ms: "<<std::chrono::duration<double,std::milli>(middle-begin).count()<<"; BVH ms: "<<std::chrono::duration<double,std::milli>(end-middle).count()<<"\n";
 std::cout<<preview.deviceName()<<" physical GPU type: "<<preview.hardwareGPU()<<"\n";
 return 0;
}
