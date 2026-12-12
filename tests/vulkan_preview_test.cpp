#include "fusion3d/vulkan_preview.hpp"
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
 std::cout<<preview.deviceName()<<" physical GPU type: "<<preview.hardwareGPU()<<"\n";
 return 0;
}
