#pragma once
#include "fusion3d/pathtrace.hpp"
namespace fusion3d {
struct DenoiseGuide{bool hit=false;float depth=0;V3 normal{},albedo{};};
inline std::vector<DenoiseGuide> primaryGuides(const RayWorld& input,const CinematicCamera& camera,int w,int h){
 if(w<1||h<1||w>4096||h>4096)throw std::invalid_argument("Guide dimensions");
 RayWorld world=input;world.buildAcceleration();
 auto f=unit(sub(camera.target,camera.position)),r=unit(cross(camera.up,f)),u=cross(f,r);
 float scale=std::tan(camera.verticalFov*.00872664626f);
 std::vector<DenoiseGuide> guides(size_t(w)*h);
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  auto d=unit(plus(f,plus(times(r,(2*(x+.5f)/w-1)*scale*w/h),times(u,(1-2*(y+.5f)/h)*scale))));
  RayHit hit;if(world.hit({camera.position,d},hit))guides[size_t(y)*w+x]={true,hit.t,hit.normal,hit.material.albedo};
 }
 return guides;
}
inline std::vector<V3> denoiseLinear(const std::vector<V3>& input,int w,int h,int radius,const std::vector<DenoiseGuide>& guides={}){
 if(w<1||h<1||w>4096||h>4096||input.size()!=size_t(w)*h||radius<0||radius>4||(!guides.empty()&&guides.size()!=input.size()))throw std::invalid_argument("Denoise settings");
 if(radius==0)return input;
 std::vector<V3> output(input.size());
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  size_t idx=size_t(y)*w+x;V3 center=input[idx],sum{};float weights=0;
  for(int dy=-radius;dy<=radius;dy++)for(int dx=-radius;dx<=radius;dx++){
   int xx=x+dx,yy=y+dy;if(xx<0||xx>=w||yy<0||yy>=h)continue;
   size_t j=size_t(yy)*w+xx;auto p=input[j];
   auto difference=sub(center,p);float norm=1+std::max({center.x,center.y,center.z,p.x,p.y,p.z,0.f});
   float weight=std::exp(-float(dx*dx+dy*dy)/(radius*radius)-dot(difference,difference)/(norm*norm*.12f));
   if(!guides.empty()){
    const auto& a=guides[idx];const auto& b=guides[j];if(a.hit!=b.hit)continue;
    if(a.hit){
     float z=std::abs(a.depth-b.depth)/std::max(.01f,std::min(a.depth,b.depth));
     auto c=sub(a.albedo,b.albedo);
     weight*=std::exp(-z*z/.0025f-dot(c,c)/.04f)*std::pow(std::max(0.f,dot(a.normal,b.normal)),16.f);
    }
   }
   sum=plus(sum,times(p,weight));weights+=weight;
  }
  output[idx]=weights>1e-8f?times(sum,1/weights):center;
 }
 return output;
}
}
