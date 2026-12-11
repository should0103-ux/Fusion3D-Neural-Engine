#pragma once
#include "fusion3d/mesh.hpp"
#include "fusion3d/camera.hpp"
#include "fusion3d/scene.hpp"
namespace fusion3d {
struct DirectionalLight {V3 direction{-.3f,.8f,-.5f};float intensity=.8f,ambient=.2f;};
inline V3 transformed(V3 p,const Transform& t){
 p={p.x*t.scale[0],p.y*t.scale[1],p.z*t.scale[2]};
 float a=std::cos(t.rotation[0]),b=std::sin(t.rotation[0]);
 p={p.x,a*p.y-b*p.z,b*p.y+a*p.z};
 a=std::cos(t.rotation[1]);b=std::sin(t.rotation[1]);
 p={a*p.x+b*p.z,p.y,-b*p.x+a*p.z};
 a=std::cos(t.rotation[2]);b=std::sin(t.rotation[2]);
 p={a*p.x-b*p.y,b*p.x+a*p.y,p.z};
 return {p.x+t.position[0],p.y+t.position[1],p.z+t.position[2]};
}
inline void renderObject(Solid& image,const Mesh& mesh,const Transform& transform,Material material,const CinematicCamera& camera,const DirectionalLight& light,int width,int height){
 std::vector<V3> world;std::vector<ScreenVertex> screen;
 for(auto p:mesh.vertices){auto v=transformed(p,transform);world.push_back(v);screen.push_back(camera.project(v,width,height));}
 auto direction=unit(light.direction);
 for(auto f:mesh.faces){
  auto a=world.at(f[0]),b=world.at(f[1]),c=world.at(f[2]);auto n=cross(sub(b,a),sub(c,a));
  if(dot(n,n)<1e-10f)continue;
  float s=std::clamp(light.ambient+light.intensity*std::max(0.f,dot(unit(n),direction)),0.f,1.f);
  auto rgb=material.color;
  image.triangle(screen.at(f[0]),screen.at(f[1]),screen.at(f[2]),{static_cast<unsigned char>(rgb.r*s),static_cast<unsigned char>(rgb.g*s),static_cast<unsigned char>(rgb.b*s)});
 }
}
}
