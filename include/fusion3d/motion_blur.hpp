#pragma once
#include "fusion3d/scene_document.hpp"
#include "fusion3d/denoise.hpp"
#include "fusion3d/oidn_denoise.hpp"
namespace fusion3d {
inline std::vector<float> shutterTimes(const Json& doc,int frame,int fps,float speed,float shutter,int steps){
 if(frame<0||fps<1||!std::isfinite(speed)||speed<0||!std::isfinite(shutter)||shutter<0||shutter>1||steps<1||steps>64)throw std::invalid_argument("Invalid shutter settings");
 float center=float(frame)/fps*speed;
 if(shutter==0||steps==1||speed==0)return {center};
 float lo=std::max(0.f,center-shutter*speed/(2*fps)),hi=center+shutter*speed/(2*fps);
 if(doc.contains("shots"))for(const auto& shot:doc.at("shots"))for(const char* key:{"start","end"}){
  float cut=scalar(shot.at(key));if(cut<=center)lo=std::max(lo,cut);else hi=std::min(hi,cut);
 }
 if(hi<=lo)return {center};
 std::vector<float> times;
 for(int i=0;i<steps;i++)times.push_back(std::lerp(lo,hi,(i+.5f)/steps));
 return times;
}
inline std::vector<RGB> renderTemporal(const std::vector<float>& times,int w,int h,int samples,const std::function<DocumentFrame(float)>& evaluate,unsigned workers=0,int denoiseRadius=0,bool useOIDN=false){
 if(times.empty()||times.size()>64||samples<1||samples>1024)throw std::invalid_argument("Invalid temporal render");
 if(denoiseRadius<0||denoiseRadius>4)throw std::invalid_argument("Invalid denoise radius");
 if(times.size()==1){auto f=evaluate(times.front());
  if(!denoiseRadius&&!useOIDN)return rayImage(f.world,f.camera,w,h,samples,workers);
  auto linear=rayImageLinear(f.world,f.camera,w,h,samples,workers);
  auto guides=f.camera.apertureRadius==0?primaryGuides(f.world,f.camera,w,h):std::vector<DenoiseGuide>{};
  return toneMap(useOIDN?neuralDenoise(linear,w,h,guides):denoiseLinear(linear,w,h,denoiseRadius,guides));
 }
 if(size_t(samples)<times.size())throw std::invalid_argument("Temporal steps cannot exceed samples");
 std::vector<V3> sum;
 for(size_t i=0;i<times.size();i++){
  auto f=evaluate(times[i]);int n=samples/int(times.size())+(i<size_t(samples%int(times.size()))?1:0);
  auto p=rayImageLinear(f.world,f.camera,w,h,n,workers,1042u+unsigned(i)*2654435761u);
  if(sum.empty())sum.resize(p.size());
  for(size_t j=0;j<p.size();j++)sum[j]=plus(sum[j],fusion3d::times(p[j],float(n)/samples));
 }
 return toneMap(useOIDN?neuralDenoise(sum,w,h):denoiseRadius?denoiseLinear(sum,w,h,denoiseRadius):sum);
}
}
