#pragma once
#include "fusion3d/camera.hpp"
#include <memory>
#include <limits>
#if __has_include(<embree4/rtcore.h>)
#include <embree4/rtcore.h>
#define FUSION_EMBREE_VERSION 4
#else
#include <embree3/rtcore.h>
#define FUSION_EMBREE_VERSION 3
#endif
namespace fusion3d {
class EmbreeAcceleration {
 RTCDevice device=nullptr;
 RTCScene scene=nullptr;
 unsigned geometry=RTC_INVALID_GEOMETRY_ID;
 void check(){if(rtcGetDeviceError(device)!=RTC_ERROR_NONE)throw std::runtime_error("Embree device error");}
public:
 struct Intersection{size_t primitive;float t,u,v;};
 template<class Triangles> explicit EmbreeAcceleration(const Triangles& triangles){
  if(triangles.empty()||triangles.size()>std::numeric_limits<unsigned>::max()/3)throw std::invalid_argument("Invalid Embree triangle count");
  device=rtcNewDevice(nullptr);
  if(!device)throw std::runtime_error("Embree device creation failed");
  RTCGeometry mesh=nullptr;
  try{
   scene=rtcNewScene(device);if(!scene)throw std::runtime_error("Embree scene creation failed");
   rtcSetSceneFlags(scene,RTC_SCENE_FLAG_ROBUST);
   mesh=rtcNewGeometry(device,RTC_GEOMETRY_TYPE_TRIANGLE);if(!mesh)throw std::runtime_error("Embree geometry creation failed");
   auto* positions=static_cast<float*>(rtcSetNewGeometryBuffer(mesh,RTC_BUFFER_TYPE_VERTEX,0,RTC_FORMAT_FLOAT3,3*sizeof(float),triangles.size()*3));
   auto* indices=static_cast<unsigned*>(rtcSetNewGeometryBuffer(mesh,RTC_BUFFER_TYPE_INDEX,0,RTC_FORMAT_UINT3,3*sizeof(unsigned),triangles.size()));
   if(!positions||!indices)throw std::runtime_error("Embree buffer allocation failed");
   for(size_t i=0;i<triangles.size();i++){
    const auto& q=triangles[i];V3 vertices[]={q.a,q.b,q.c};
    for(int j=0;j<3;j++){
     auto p=vertices[j];if(!std::isfinite(p.x)||!std::isfinite(p.y)||!std::isfinite(p.z))throw std::invalid_argument("Nonfinite Embree vertex");
     size_t k=i*3+j;positions[k*3]=p.x;positions[k*3+1]=p.y;positions[k*3+2]=p.z;indices[k]=unsigned(k);
    }
   }
   rtcCommitGeometry(mesh);check();geometry=rtcAttachGeometry(scene,mesh);check();
   rtcReleaseGeometry(mesh);mesh=nullptr;
   rtcCommitScene(scene);check();
  }catch(...){if(mesh)rtcReleaseGeometry(mesh);if(scene)rtcReleaseScene(scene);rtcReleaseDevice(device);throw;}
 }
 ~EmbreeAcceleration(){if(scene)rtcReleaseScene(scene);if(device)rtcReleaseDevice(device);}
 EmbreeAcceleration(const EmbreeAcceleration&)=delete;
 EmbreeAcceleration& operator=(const EmbreeAcceleration&)=delete;
 bool intersect(V3 origin,V3 direction,float maxT,Intersection& out)const{
  if(maxT<=.001f)return false;
  RTCRayHit hit{};
  hit.ray.org_x=origin.x;hit.ray.org_y=origin.y;hit.ray.org_z=origin.z;
  hit.ray.dir_x=direction.x;hit.ray.dir_y=direction.y;hit.ray.dir_z=direction.z;
  hit.ray.tnear=.001f;hit.ray.tfar=maxT;hit.ray.mask=0xffffffffu;
  hit.hit.geomID=RTC_INVALID_GEOMETRY_ID;
  for(auto& id:hit.hit.instID)id=RTC_INVALID_GEOMETRY_ID;
#if FUSION_EMBREE_VERSION == 4
  RTCIntersectArguments args;rtcInitIntersectArguments(&args);rtcIntersect1(scene,&hit,&args);
#else
  RTCIntersectContext context;rtcInitIntersectContext(&context);rtcIntersect1(scene,&context,&hit);
#endif
  if(hit.hit.geomID!=geometry||hit.ray.tfar>=maxT)return false;
  out={hit.hit.primID,hit.ray.tfar,hit.hit.u,hit.hit.v};return true;
 }
};
}
