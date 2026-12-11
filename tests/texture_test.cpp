#include "fusion3d/textured_render.hpp"
int main(){
 using namespace fusion3d;
 Texture tex(2,2,{{255,0,0},{0,255,0},{0,0,255},{255,255,255}});
 if(tex.sample(.25f,.75f).r!=255||tex.sample(.75f,.75f).g!=255||tex.sample(.25f,.25f).b!=255)return 1;
 Mesh m{{{-1,-1,0},{0,1,0},{1,-1,0}},{{0,1,2}},{{.25f,.75f},{.25f,.75f},{.25f,.75f}}};
 Solid image(64,64);renderTextured(image,m,Transform{},tex,{{255,255,255}},CinematicCamera{},{{0,0,-1},1,0},64,64);
 if(image.at(32,32).r!=255||image.at(32,32).g!=0)return 2;
 png_image out{};out.version=PNG_IMAGE_VERSION;out.width=1;out.height=1;out.format=PNG_FORMAT_RGB;
 unsigned char rgb[]={12,34,56};if(!png_image_write_to_file(&out,"test-texture.png",0,rgb,0,nullptr))return 3;
 auto decoded=Texture::loadPNG("test-texture.png").sample(.5f,.5f);
 return decoded.r==12&&decoded.g==34&&decoded.b==56?0:4;
}
