#pragma once
#include "fusion3d/scene_document.hpp"
namespace fusion3d {
// Pixel-center first-hit selection. Reflections and transmitted objects are not selected.
inline std::vector<unsigned char> selectionMask(DocumentFrame& frame,int w,int h,size_t objectId){
 if(w<1||h<1||w>4096||h>4096||objectId==0)throw std::invalid_argument("Mask settings");
 const auto& camera=frame.camera;
 if(camera.apertureRadius!=0)throw std::invalid_argument("Selection mask requires sharp pinhole camera");
 frame.world.buildAcceleration();
 auto f=unit(sub(camera.target,camera.position)),r=unit(cross(camera.up,f)),u=cross(f,r);
 const float scale=std::tan(camera.verticalFov*.00872664626f);
 std::vector<unsigned char> result(size_t(w)*h);
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  auto d=unit(plus(f,plus(times(r,(2*(x+.5f)/w-1)*scale*w/h),times(u,(1-2*(y+.5f)/h)*scale))));
  RayHit hit;
  if(frame.world.hit({camera.position,d},hit)&&hit.material.objectId==objectId)result[size_t(y)*w+x]=255;
 }
 return result;
}
inline void saveSelectionPNG(const std::string& path,int w,int h,const std::vector<unsigned char>& mask){
 if(w<1||h<1||mask.size()!=size_t(w)*h)throw std::invalid_argument("Mask dimensions");
 png_image image{};image.version=PNG_IMAGE_VERSION;image.width=w;image.height=h;image.format=PNG_FORMAT_GRAY;
 if(!png_image_write_to_file(&image,path.c_str(),0,mask.data(),0,nullptr)){
  std::string message=image.message;png_image_free(&image);throw std::runtime_error("Mask PNG write failed: "+message);
 }
 png_image_free(&image);
}
}
