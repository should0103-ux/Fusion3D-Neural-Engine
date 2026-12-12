#pragma once
#include "fusion3d/solid.hpp"
namespace fusion3d {
inline V3 sub(V3 a,V3 b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
inline float dot(V3 a,V3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline V3 cross(V3 a,V3 b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
inline V3 unit(V3 a){float n=std::sqrt(dot(a,a));if(!std::isfinite(n)||n<1e-6f)throw std::invalid_argument("Invalid direction");return {a.x/n,a.y/n,a.z/n};}
struct CinematicCamera {
 V3 position{0,0,-5},target{0,0,0},up{0,1,0};
 float verticalFov=60,nearPlane=.05f;
 float apertureRadius=0,focusDistance=5;
 ScreenVertex project(V3 p,int w,int h)const{
  if(w<=0||h<=0||!(verticalFov>1&&verticalFov<179)||!(nearPlane>0))throw std::invalid_argument("Camera settings");
  auto forward=unit(sub(target,position));auto right=unit(cross(up,forward));auto vertical=cross(forward,right);
  auto d=sub(p,position);float z=dot(d,forward);
  if(!std::isfinite(z)||z<nearPlane)throw std::runtime_error("Vertex behind near plane");
  float f=h*.5f/std::tan(verticalFov*.00872664626f);
  return {w*.5f+f*dot(d,right)/z,h*.5f-f*dot(d,vertical)/z,z};
 }
};
}
