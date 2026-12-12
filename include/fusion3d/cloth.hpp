#pragma once
#include "fusion3d/scene_render.hpp"
#include <set>
namespace fusion3d {
struct ClothSettings {
 float gravity=9.81f,damping=.02f,stiffness=.9f,ground=-1.f;
 V3 wind{};
 int iterations=8;
};
class ClothSimulation {
 Mesh mesh;
 std::vector<V3> previous;
 std::vector<bool> pinned;
 struct Link{size_t a,b;float length;};
 std::vector<Link> links;
 static V3 add(V3 a,V3 b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
 static V3 scale(V3 a,float s){return {a.x*s,a.y*s,a.z*s};}
public:
 ClothSimulation(const Mesh& source,const std::vector<size_t>& anchors):mesh(source),previous(source.vertices),pinned(source.vertices.size(),false){
  if(source.vertices.empty()||source.vertices.size()>10000||source.faces.empty())throw std::invalid_argument("Invalid cloth mesh");
  for(auto i:anchors)pinned.at(i)=true;
  std::set<std::pair<size_t,size_t>> edges;
  for(auto f:source.faces)for(int i=0;i<3;i++){
   auto a=f[i],b=f[(i+1)%3];if(a>b)std::swap(a,b);if(a==b)continue;
   auto d=sub(source.vertices.at(a),source.vertices.at(b));float length=std::sqrt(dot(d,d));
   if(!std::isfinite(length)||length<1e-6f)continue;
   if(edges.emplace(a,b).second)links.push_back({a,b,length});
  }
 }
 void step(float dt,const ClothSettings& cfg){
  if(!(dt>0&&dt<=.05f)||!std::isfinite(cfg.gravity)||!std::isfinite(cfg.damping)||!std::isfinite(cfg.stiffness)||!std::isfinite(cfg.ground)||cfg.damping<0||cfg.damping>1||cfg.stiffness<0||cfg.stiffness>1||cfg.iterations<1||cfg.iterations>64)throw std::invalid_argument("Invalid cloth settings");
  auto force=add(cfg.wind,{0,-cfg.gravity,0});if(!std::isfinite(force.x)||!std::isfinite(force.y)||!std::isfinite(force.z))throw std::invalid_argument("Invalid cloth force");
  for(size_t i=0;i<mesh.vertices.size();i++)if(!pinned[i]){
   auto p=mesh.vertices[i],velocity=scale(sub(p,previous[i]),1-cfg.damping);
   mesh.vertices[i]=add(add(p,velocity),scale(force,dt*dt));previous[i]=p;
  }
  for(int k=0;k<cfg.iterations;k++){
   for(auto l:links){
    auto& a=mesh.vertices[l.a];auto& b=mesh.vertices[l.b];auto d=sub(b,a);float len=std::sqrt(dot(d,d));
    float wa=pinned[l.a]?0.f:1.f,wb=pinned[l.b]?0.f:1.f;
    if(len<1e-7f||wa+wb==0)continue;
    auto correction=scale(d,cfg.stiffness*(len-l.length)/(len*(wa+wb)));
    a=add(a,scale(correction,wa));b=sub(b,scale(correction,wb));
   }
   for(size_t i=0;i<mesh.vertices.size();i++)if(!pinned[i])mesh.vertices[i].y=std::max(cfg.ground,mesh.vertices[i].y);
  }
 }
 const Mesh& result()const{return mesh;}
};
inline Mesh sampleCloth(const Mesh& base,const std::vector<size_t>& pins,const ClothSettings& settings,float time){
 if(!std::isfinite(time)||time<0||time>30)throw std::invalid_argument("Cloth simulation time must be 0–30 seconds");
 ClothSimulation sim(base,pins);
 constexpr float dt=1.f/120;
 int steps=int(std::floor(time*120));for(int i=0;i<steps;i++)sim.step(dt,settings);
 float alpha=std::clamp(time*120-steps,0.f,1.f);
 Mesh out=sim.result();
 if(alpha>1e-5f){sim.step(dt,settings);for(size_t i=0;i<out.vertices.size();i++){
  auto a=out.vertices[i],b=sim.result().vertices[i];
  out.vertices[i]={std::lerp(a.x,b.x,alpha),std::lerp(a.y,b.y,alpha),std::lerp(a.z,b.z,alpha)};
 }}
 return out;
}
}
