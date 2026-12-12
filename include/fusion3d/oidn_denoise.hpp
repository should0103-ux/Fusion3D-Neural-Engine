#pragma once
#include "fusion3d/denoise.hpp"
#ifdef FUSION_USE_OIDN
#include <OpenImageDenoise/oidn.hpp>
#include <memory>
namespace fusion3d {
// Keep one filter/device per render thread and resolution; avoid rebuilding the network per frame.
class NeuralDenoiser {
 int width,height;
 bool auxiliary;
 oidn::DeviceRef device;
 oidn::BufferRef color,output,albedo,normal;
 oidn::FilterRef filter;
 void check(){
  const char* message=nullptr;
  if(device.getError(message)!=oidn::Error::None)throw std::runtime_error(message?message:"OIDN error");
 }
public:
 NeuralDenoiser(int w,int h,bool guides):width(w),height(h),auxiliary(guides){
  if(w<1||h<1||w>4096||h>4096)throw std::invalid_argument("OIDN dimensions");
  device=oidn::newDevice(oidn::DeviceType::CPU);
  device.commit();check();
  const size_t bytes=size_t(w)*h*3*sizeof(float);
  color=device.newBuffer(bytes);output=device.newBuffer(bytes);
  filter=device.newFilter("RT");
  filter.setImage("color",color,oidn::Format::Float3,w,h);
  filter.setImage("output",output,oidn::Format::Float3,w,h);
  if(auxiliary){
   albedo=device.newBuffer(bytes);normal=device.newBuffer(bytes);
   filter.setImage("albedo",albedo,oidn::Format::Float3,w,h);
   filter.setImage("normal",normal,oidn::Format::Float3,w,h);
   filter.set("cleanAux",false);
  }
  filter.set("hdr",true);filter.commit();check();
 }
 bool matches(int w,int h,bool guides)const{return w==width&&h==height&&guides==auxiliary;}
 std::vector<V3> execute(const std::vector<V3>& input,const std::vector<DenoiseGuide>& guides){
  if(input.size()!=size_t(width)*height||(auxiliary?guides.size()!=input.size():!guides.empty()))throw std::invalid_argument("OIDN input mismatch");
  auto put=[](float* p,size_t i,V3 v){p[3*i]=v.x;p[3*i+1]=v.y;p[3*i+2]=v.z;};
  auto* c=static_cast<float*>(color.getData());
  for(size_t i=0;i<input.size();i++){
   auto v=input[i];
   if(!std::isfinite(v.x)||!std::isfinite(v.y)||!std::isfinite(v.z))throw std::invalid_argument("Nonfinite radiance");
   put(c,i,{std::max(0.f,v.x),std::max(0.f,v.y),std::max(0.f,v.z)});
  }
  if(auxiliary){
   auto* a=static_cast<float*>(albedo.getData());auto* n=static_cast<float*>(normal.getData());
   for(size_t i=0;i<guides.size();i++){put(a,i,guides[i].hit?guides[i].albedo:V3{});put(n,i,guides[i].hit?guides[i].normal:V3{});}
  }
  filter.execute();check();
  const auto* p=static_cast<const float*>(output.getData());std::vector<V3> result(input.size());
  for(size_t i=0;i<result.size();i++){
   if(!std::isfinite(p[3*i])||!std::isfinite(p[3*i+1])||!std::isfinite(p[3*i+2]))throw std::runtime_error("Nonfinite OIDN result");
   result[i]={std::max(0.f,p[3*i]),std::max(0.f,p[3*i+1]),std::max(0.f,p[3*i+2])};
  }
  return result;
 }
};
inline std::vector<V3> neuralDenoise(const std::vector<V3>& input,int w,int h,const std::vector<DenoiseGuide>& guides={}){
 thread_local std::unique_ptr<NeuralDenoiser> denoiser;
 if(!denoiser||!denoiser->matches(w,h,!guides.empty()))denoiser=std::make_unique<NeuralDenoiser>(w,h,!guides.empty());
 return denoiser->execute(input,guides);
}
}
#else
namespace fusion3d {
inline std::vector<V3> neuralDenoise(const std::vector<V3>&,int,int,const std::vector<DenoiseGuide>& ={}){
 throw std::runtime_error("Build with FUSION3D_REQUIRE_OIDN=ON for neural denoising");
}
}
#endif
