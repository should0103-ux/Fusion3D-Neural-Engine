#pragma once
#include "fusion3d/scene_document.hpp"
#include <iomanip>
#include <sstream>
#include <locale>
#include <map>
namespace fusion3d {
// Original bridge to the standalone Cycles XML interchange interface.
// Deliberately reject unsupported material maps rather than silently discard them.
inline void writeCyclesXML(std::ostream& os,const DocumentFrame& frame,int w,int h){
 if(w<16||h<16||w>4096||h>4096)throw std::invalid_argument("Cycles image dimensions");
 const auto& world=frame.world;const auto& camera=frame.camera;
 if(world.environmentMap)throw std::invalid_argument("Cycles bridge: environment texture not supported yet");
 if(world.triangles.size()>200000||world.spheres.size()>128)throw std::invalid_argument("Cycles bridge geometry budget");
 auto validate=[](const Surface& m){
  if(m.colorMap||m.roughnessMap||m.metallicMap||m.normalMap||m.subsurface>0)throw std::invalid_argument("Cycles bridge: texture maps and subsurface not supported yet");
 };
 for(auto& t:world.triangles)validate(t.material);
 for(auto& s:world.spheres)validate(s.material);
 auto vec=[](V3 v){std::ostringstream s;s.imbue(std::locale::classic());s<<std::setprecision(9)<<v.x<<' '<<v.y<<' '<<v.z;return s.str();};
 os.imbue(std::locale::classic());os<<std::setprecision(9);
 const auto f=unit(sub(camera.target,camera.position)),r=unit(cross(camera.up,f)),u=cross(f,r);
 const float fov=2*std::atan(std::tan(camera.verticalFov*.00872664626f)*std::max(1.f,float(w)/h));
 os<<"<cycles>\n<transform matrix=\""<<vec(r)<<" 0 "<<vec(u)<<" 0 "<<vec(f)<<" 0 "<<vec(camera.position)<<" 1\">\n";
 os<<"<camera width=\""<<w<<"\" height=\""<<h<<"\" type=\"perspective\" fov=\""<<fov<<"\" aperturesize=\""<<camera.apertureRadius<<"\" focaldistance=\""<<camera.focusDistance<<"\" />\n</transform>\n";
 auto ambient=times(plus(world.environmentHorizon,world.environmentZenith),.5f*world.environmentStrength);
 os<<"<background><background name=\"bg\" color=\""<<vec(ambient)<<"\" strength=\"1\"/><connect from=\"bg background\" to=\"output surface\"/></background>\n";
 auto light=[&](const PointLight& l){os<<"<transform translate=\""<<vec(l.position)<<"\"><light light_type=\"point\" strength=\""<<vec(l.power)<<"\" radius=\""<<l.radius<<"\"/></transform>\n";};
 light(world.light);for(auto& l:world.additionalLights)light(l);
 // Group triangle soup by material, with identical vertex coordinates retained.
 struct Group{Surface material;std::vector<V3> vertices,normals;bool smooth=false;};
 std::map<std::string,Group> groups;
 auto add=[&](const Surface& m,V3 a,V3 b,V3 c,bool smooth=false,std::array<V3,3> normals={}){
  std::ostringstream k;k.imbue(std::locale::classic());k<<std::setprecision(9)<<vec(m.albedo)<<' '<<m.metallic<<' '<<m.roughness<<' '<<m.transmission<<' '<<m.ior<<' '<<vec(m.emission)<<' '<<smooth<<' '<<m.objectId;
  auto& g=groups[k.str()];g.material=m;g.smooth=smooth;g.vertices.insert(g.vertices.end(),{a,b,c});
  if(smooth){auto face=cross(sub(b,a),sub(c,a));if(dot(face,face)>1e-12f)face=unit(face);else face={0,1,0};for(auto n:normals)g.normals.push_back(dot(n,n)>1e-12f?unit(n):face);}
 };
 for(auto& t:world.triangles)add(t.material,t.a,t.b,t.c,t.smooth,t.normals);
 for(auto& s:world.spheres){
  constexpr int rings=16,sides=32;constexpr float pi=3.14159265358979323846f;
  auto p=[&](int i,int j){float a=pi*i/rings,b=2*pi*j/sides;return plus(s.center,times({std::sin(a)*std::cos(b),std::cos(a),std::sin(a)*std::sin(b)},s.radius));};
  for(int i=0;i<rings;i++)for(int j=0;j<sides;j++){
   auto a=p(i,j),b=p(i+1,j),c=p(i+1,j+1),d=p(i,j+1);
   auto n=[&](V3 v){return unit(sub(v,s.center));};
   if(i!=rings-1)add(s.material,a,c,b,true,{n(a),n(c),n(b)});
   if(i!=0)add(s.material,a,d,c,true,{n(a),n(d),n(c)});
  }
 }
 size_t id=0;
 for(auto& [key,g]:groups){
  const auto& m=g.material;auto name="fusion"+std::to_string(id++);
  os<<"<shader name=\""<<name<<"\"><principled_bsdf name=\"p\" base_color=\""<<vec(m.albedo)<<"\" metallic=\""<<m.metallic<<"\" roughness=\""<<m.roughness<<"\" transmission_weight=\""<<m.transmission<<"\" ior=\""<<m.ior<<"\" emission_color=\""<<vec(m.emission)<<"\" emission_strength=\"1\"/><connect from=\"p bsdf\" to=\"output surface\"/></shader>\n";
  os<<"<state shader=\""<<name<<"\" interpolation=\""<<(g.smooth?"smooth":"flat")<<"\"><mesh P=\"";
  for(auto v:g.vertices)os<<vec(v)<<' ';
  if(g.smooth){os<<"\" N=\"";for(auto n:g.normals)os<<vec(n)<<' ';}
  os<<"\" nverts=\"";for(size_t i=0;i<g.vertices.size()/3;i++)os<<"3 ";
  os<<"\" verts=\"";for(size_t i=0;i<g.vertices.size();i++)os<<i<<' ';
  os<<"\"/></state>\n";
 }
 os<<"</cycles>\n";if(!os)throw std::runtime_error("Cycles XML write failed");
}
}
