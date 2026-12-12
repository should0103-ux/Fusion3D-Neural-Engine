#pragma once
#include "fusion3d/scene_document.hpp"
#include <iomanip>
#include <sstream>
#include <locale>
#include <map>
namespace fusion3d {
// Original bridge to the standalone Cycles XML interchange interface.
// Deliberately reject unsupported material maps rather than silently discard them.
using CyclesTextureWriter=std::function<std::string(const std::shared_ptr<const Texture>&)>;
inline void writeCyclesXML(std::ostream& os,const DocumentFrame& frame,int w,int h,const CyclesTextureWriter& textureWriter={}){
 if(w<16||h<16||w>4096||h>4096)throw std::invalid_argument("Cycles image dimensions");
 const auto& world=frame.world;const auto& camera=frame.camera;
 if(world.environmentMap)throw std::invalid_argument("Cycles bridge: environment texture not supported yet");
 if(world.triangles.size()>200000||world.spheres.size()>128)throw std::invalid_argument("Cycles bridge geometry budget");
 auto validate=[&](const Surface& m){
  if((m.colorMap||m.roughnessMap||m.metallicMap||m.normalMap)&&!textureWriter)throw std::invalid_argument("Cycles texture writer required");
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
 // The upstream XML reader otherwise binds default_surface to lamps, which emits no light.
 os<<"<shader name=\"fusion_lamp\"><emission name=\"emit\" color=\"1 1 1\" strength=\"1\"/><connect from=\"emit emission\" to=\"output surface\"/></shader>\n";
 auto light=[&](const PointLight& l){os<<"<transform translate=\""<<vec(l.position)<<"\"><state shader=\"fusion_lamp\"><light light_type=\"point\" strength=\""<<vec(l.power)<<"\" radius=\""<<l.radius<<"\"/></state></transform>\n";};
 light(world.light);for(auto& l:world.additionalLights)light(l);
 // Group triangle soup by material, with identical vertex coordinates retained.
 struct Group{Surface material;std::vector<V3> vertices,normals;std::vector<std::array<float,2>> uv;std::array<std::string,4> maps;bool smooth=false;};
 std::map<std::string,Group> groups;
 auto add=[&](const Surface& m,V3 a,V3 b,V3 c,bool smooth=false,std::array<V3,3> normals={},std::array<std::array<float,2>,3> uv={}){
  std::ostringstream k;k.imbue(std::locale::classic());k<<std::setprecision(9)<<vec(m.albedo)<<' '<<m.metallic<<' '<<m.roughness<<' '<<m.transmission<<' '<<m.ior<<' '<<vec(m.emission)<<' '<<smooth<<' '<<m.objectId<<' '<<m.normalStrength<<' '<<m.subsurface<<' '<<m.scatterDistance<<' '<<vec(m.scatterColor);
  std::array<std::string,4> maps;
  std::array<std::shared_ptr<const Texture>,4> textures{m.colorMap,m.roughnessMap,m.metallicMap,m.normalMap};
  for(int i=0;i<4;i++){if(textures[i])maps[i]=textureWriter(textures[i]);k<<' '<<maps[i];}
  auto& g=groups[k.str()];g.material=m;g.smooth=smooth;g.maps=maps;g.vertices.insert(g.vertices.end(),{a,b,c});
  if(m.colorMap||m.roughnessMap||m.metallicMap||m.normalMap)g.uv.insert(g.uv.end(),uv.begin(),uv.end());
  if(smooth){auto face=cross(sub(b,a),sub(c,a));if(dot(face,face)>1e-12f)face=unit(face);else face={0,1,0};for(auto n:normals)g.normals.push_back(dot(n,n)>1e-12f?unit(n):face);}
 };
 for(auto& t:world.triangles)add(t.material,t.a,t.b,t.c,t.smooth,t.normals,t.uv);
 for(auto& s:world.spheres){
  constexpr int rings=16,sides=32;constexpr float pi=3.14159265358979323846f;
  auto p=[&](int i,int j){float a=pi*i/rings,b=2*pi*j/sides-pi;return plus(s.center,times({std::sin(a)*std::cos(b),std::cos(a),std::sin(a)*std::sin(b)},s.radius));};
  for(int i=0;i<rings;i++)for(int j=0;j<sides;j++){
   auto a=p(i,j),b=p(i+1,j),c=p(i+1,j+1),d=p(i,j+1);
   auto n=[&](V3 v){return unit(sub(v,s.center));};
   auto uv=[](int i,int j){return std::array<float,2>{float(j)/sides,1.f-float(i)/rings};};
   auto ua=uv(i,j),ub=uv(i+1,j),uc=uv(i+1,j+1),ud=uv(i,j+1);
   if(i!=rings-1)add(s.material,a,c,b,true,{n(a),n(c),n(b)},{ua,uc,ub});
   if(i!=0)add(s.material,a,d,c,true,{n(a),n(d),n(c)},{ua,ud,uc});
  }
 }
 size_t id=0;
 for(auto& [key,g]:groups){
  const auto& m=g.material;auto name="fusion"+std::to_string(id++);
  os<<"<shader name=\""<<name<<"\"><principled_bsdf name=\"p\" base_color=\""<<vec(m.albedo)<<"\" metallic=\""<<m.metallic<<"\" roughness=\""<<m.roughness<<"\" transmission_weight=\""<<m.transmission<<"\" ior=\""<<m.ior<<"\" emission_color=\""<<vec(m.emission)<<"\" emission_strength=\"1\"";
  if(m.subsurface>0){
   // Translate the native approximate scattering controls to Cycles random-walk parameters.
   // Per-channel distances are relative, not an exact match for the native thin-surface probe.
   V3 radii{std::max(.001f,m.scatterColor.x),std::max(.001f,m.scatterColor.y),std::max(.001f,m.scatterColor.z)};
   os<<" subsurface_method=\"random_walk\" subsurface_weight=\""<<m.subsurface<<"\" subsurface_scale=\""<<m.scatterDistance<<"\" subsurface_radius=\""<<vec(radii)<<"\"";
  }
  os<<"/>\n";
  if(!g.uv.empty()){
   os<<"<texture_coordinate name=\"uvcoords\"/>\n";
   for(int i=0;i<4;i++)if(!g.maps[i].empty()){
    auto n="tex"+std::to_string(i);
    os<<"<image_texture name=\""<<n<<"\" filename=\""<<g.maps[i]<<"\" colorspace=\""<<(i==0?"__builtin_srgb":"data")<<"\" interpolation=\"closest\" extension=\"periodic\" alpha_type=\"ignore\"/>\n";
    os<<"<connect from=\"uvcoords UV\" to=\""<<n<<" vector\"/>\n";
    if(i==0){
     os<<"<mix_color name=\"tint\" blend_type=\"multiply\" fac=\"1\" b=\""<<vec(m.albedo)<<"\"/>\n";
     os<<"<connect from=\""<<n<<" color\" to=\"tint a\"/><connect from=\"tint result\" to=\"p base_color\"/>\n";
    }else if(i==3){
     os<<"<normal_map name=\"normal\" space=\"tangent\" convention=\"opengl\" base=\"displaced\" strength=\""<<m.normalStrength<<"\"/>\n";
     os<<"<connect from=\""<<n<<" color\" to=\"normal color\"/><connect from=\"normal normal\" to=\"p normal\"/>\n";
    }else{
     auto sep="sep"+std::to_string(i),mul="scale"+std::to_string(i);
     os<<"<separate_color name=\""<<sep<<"\" color_type=\"rgb\"/><math name=\""<<mul<<"\" math_type=\"multiply\" value2=\""<<(i==1?m.roughness:m.metallic)<<"\"/>\n";
     os<<"<connect from=\""<<n<<" color\" to=\""<<sep<<" color\"/><connect from=\""<<sep<<" r\" to=\""<<mul<<" value1\"/><connect from=\""<<mul<<" value\" to=\"p "<<(i==1?"roughness":"metallic")<<"\"/>\n";
    }
   }
  }
  os<<"<connect from=\"p bsdf\" to=\"output surface\"/></shader>\n";
  os<<"<state shader=\""<<name<<"\" interpolation=\""<<(g.smooth?"smooth":"flat")<<"\"><mesh P=\"";
  for(auto v:g.vertices)os<<vec(v)<<' ';
  if(g.smooth){os<<"\" N=\"";for(auto n:g.normals)os<<vec(n)<<' ';}
  if(!g.uv.empty()){os<<"\" UV=\"";for(auto uv:g.uv)os<<uv[0]<<' '<<uv[1]<<' ';}
  os<<"\" nverts=\"";for(size_t i=0;i<g.vertices.size()/3;i++)os<<"3 ";
  os<<"\" verts=\"";for(size_t i=0;i<g.vertices.size();i++)os<<i<<' ';
  os<<"\"/></state>\n";
 }
 os<<"</cycles>\n";if(!os)throw std::runtime_error("Cycles XML write failed");
}
}
