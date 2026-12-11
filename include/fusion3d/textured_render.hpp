#pragma once
#include "fusion3d/scene_render.hpp"
#include "fusion3d/texture.hpp"
namespace fusion3d {
inline void renderTextured(Solid& image,const Mesh& mesh,const Transform& transform,const Texture& texture,Material material,const CinematicCamera& camera,const DirectionalLight& light,int w,int h){
 if(mesh.uv.size()!=mesh.vertices.size())throw std::invalid_argument("Mesh requires per-vertex UVs");
 std::vector<V3> world;std::vector<ScreenVertex> screen;
 for(auto p:mesh.vertices){auto v=transformed(p,transform);world.push_back(v);screen.push_back(camera.project(v,w,h));}
 auto direction=unit(light.direction);
 for(auto f:mesh.faces){
  auto a=world.at(f[0]),b=world.at(f[1]),c=world.at(f[2]);auto n=cross(sub(b,a),sub(c,a));
  if(dot(n,n)<1e-10f)continue;
  float s=std::clamp(light.ambient+light.intensity*std::max(0.f,dot(unit(n),direction)),0.f,1.f);
  auto ua=mesh.uv.at(f[0]),ub=mesh.uv.at(f[1]),uc=mesh.uv.at(f[2]);auto tint=material.color;
  image.shadeTriangle(screen.at(f[0]),screen.at(f[1]),screen.at(f[2]),[&](float x,float y,float z){
   auto p=texture.sample(x*ua[0]+y*ub[0]+z*uc[0],x*ua[1]+y*ub[1]+z*uc[1]);
   return RGB{static_cast<unsigned char>(p.r*tint.r*s/255),static_cast<unsigned char>(p.g*tint.g*s/255),static_cast<unsigned char>(p.b*tint.b*s/255)};
  });
 }
}
}
