#pragma once
#include "fusion3d/pathtrace.hpp"
namespace fusion3d {
struct HairSettings {
 float radius=.012f,tipRatio=.15f,frequency=2.f;
 int sides=5;
 V3 wind{};
};
using HairStrand=std::vector<V3>;
inline Mesh hairMesh(const std::vector<HairStrand>& strands,const HairSettings& settings,float time){
 if(strands.empty()||strands.size()>20000||settings.sides<3||settings.sides>12||
    !std::isfinite(time)||!std::isfinite(settings.radius)||settings.radius<=0||settings.radius>1||
    !std::isfinite(settings.tipRatio)||settings.tipRatio<=0||settings.tipRatio>1||
    !std::isfinite(settings.frequency)||settings.frequency<0||settings.frequency>30||
    !std::isfinite(dot(settings.wind,settings.wind)))throw std::invalid_argument("Invalid hair settings");
 Mesh mesh;
 for(size_t strand=0;strand<strands.size();strand++){
  const auto& source=strands[strand];if(source.size()<2||source.size()>128)throw std::invalid_argument("Invalid hair guide length");
  size_t count=source.size(),start=mesh.vertices.size();
  if(start+count*settings.sides>1000000)throw std::invalid_argument("Hair geometry budget exceeded");
  std::vector<V3> points;points.reserve(count);
  float phase=float(strand%1024)*.61803399f;
  for(size_t i=0;i<count;i++){
   float t=float(i)/float(count-1);
   auto p=plus(source[i],times(settings.wind,t*t*std::sin(time*settings.frequency*6.2831853f+phase)));
   if(!std::isfinite(dot(p,p)))throw std::invalid_argument("Invalid hair point");
   points.push_back(p);
  }
  V3 previous{};
  for(size_t i=0;i<count;i++){
   auto tangent=sub(points[std::min(i+1,count-1)],points[i?i-1:0]);
   if(dot(tangent,tangent)<1e-12f)throw std::invalid_argument("Coincident hair guide points");
   tangent=unit(tangent);
   auto normal=sub(previous,times(tangent,dot(previous,tangent)));
   if(dot(normal,normal)<1e-8f)normal=cross(std::abs(tangent.y)<.9f?V3{0,1,0}:V3{1,0,0},tangent);
   normal=unit(normal);auto binormal=cross(tangent,normal);previous=normal;
   float t=float(i)/float(count-1),radius=settings.radius*std::lerp(1.f,settings.tipRatio,t);
   for(int j=0;j<settings.sides;j++){
    float angle=6.2831853f*j/settings.sides;
    mesh.vertices.push_back(plus(points[i],times(plus(times(normal,std::cos(angle)),times(binormal,std::sin(angle))),radius)));
    mesh.uv.push_back({float(j)/settings.sides,t});
   }
  }
  for(size_t i=0;i+1<count;i++)for(int j=0;j<settings.sides;j++){
   size_t a=start+i*settings.sides+j,b=start+i*settings.sides+(j+1)%settings.sides;
   size_t c=a+settings.sides,d=b+settings.sides;
   mesh.faces.push_back({a,b,c});mesh.faces.push_back({b,d,c});
  }
 }
 return mesh;
}
}
