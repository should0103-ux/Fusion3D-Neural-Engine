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
// Sampled binary union of first-hit silhouettes over shutter times and lens samples.
// Independent ray samples: not an exact reconstruction of the color renderer's Monte Carlo paths.
inline std::vector<unsigned char> coverageMask(const std::vector<float>& shutter,int w,int h,size_t id,int samples,const std::function<DocumentFrame(float)>& evaluate){
 if(w<1||h<1||w>4096||h>4096||id==0||shutter.empty()||shutter.size()>64||samples<1||samples>64||double(w)*h*shutter.size()*samples>300000000.)throw std::invalid_argument("Coverage mask settings or ray budget");
 std::vector<unsigned char> result(size_t(w)*h);
 for(size_t t=0;t<shutter.size();t++){
  auto frame=evaluate(shutter[t]);const auto& camera=frame.camera;
  if(!(camera.verticalFov>1&&camera.verticalFov<179)||!std::isfinite(camera.apertureRadius)||camera.apertureRadius<0||camera.apertureRadius>10||!std::isfinite(camera.focusDistance)||camera.focusDistance<=0)throw std::invalid_argument("Invalid mask camera");
  frame.world.buildAcceleration();
  auto f=unit(sub(camera.target,camera.position)),r=unit(cross(camera.up,f)),u=cross(f,r);
  float scale=std::tan(camera.verticalFov*.00872664626f);
  std::atomic<int> nextRow{0};
  auto rows=[&]{
   for(int y=nextRow.fetch_add(1);y<h;y=nextRow.fetch_add(1))for(int x=0;x<w;x++){
    auto& pixel=result[size_t(y)*w+x];if(pixel)continue;
    std::mt19937 rng(unsigned(1042u+unsigned(t)*2654435761u+size_t(y)*w+x));
    for(int s=0;s<samples;s++){
     float dx=(s==0?.5f:random01(rng)),dy=(s==0?.5f:random01(rng));
     auto d=unit(plus(f,plus(times(r,(2*(x+dx)/w-1)*scale*w/h),times(u,(1-2*(y+dy)/h)*scale))));
     auto origin=camera.position;
     if(camera.apertureRadius>0&&s>0){
      float radius=camera.apertureRadius*std::sqrt(random01(rng)),angle=6.2831853f*random01(rng);
      auto focus=plus(origin,times(d,camera.focusDistance/dot(d,f)));
      origin=plus(origin,plus(times(r,radius*std::cos(angle)),times(u,radius*std::sin(angle))));
      d=unit(sub(focus,origin));
     }
     RayHit hit;
     if(frame.world.hit({origin,d},hit)&&hit.material.objectId==id){pixel=255;break;}
    }
   }
  };
  unsigned count=std::min(unsigned(h),std::clamp(std::thread::hardware_concurrency(),1u,16u));
  {std::vector<std::jthread> threads;for(unsigned i=1;i<count;i++)threads.emplace_back(rows);rows();}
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
