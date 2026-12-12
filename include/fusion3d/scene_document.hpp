#pragma once
#include "fusion3d/pathtrace.hpp"
#include <nlohmann/json.hpp>
#include <functional>
namespace fusion3d {
using Json=nlohmann::json;
inline float scalar(const Json& value){
 float f=value.get<float>();if(!std::isfinite(f))throw std::invalid_argument("Nonfinite number");return f;
}
inline V3 vector3(const Json& j){
 if(!j.is_array()||j.size()!=3)throw std::invalid_argument("Expected vector3");
 return {scalar(j[0]),scalar(j[1]),scalar(j[2])};
}
inline V3 animatedVector(const Json& j,float time){
 if(j.is_array())return vector3(j);
 const auto& keys=j.at("keys");
 if(!keys.is_array()||keys.empty())throw std::invalid_argument("Missing animation keys");
 float previous=-std::numeric_limits<float>::infinity();
 for(const auto& k:keys){float t=scalar(k.at("time"));if(t<=previous)throw std::invalid_argument("Key times must increase");previous=t;vector3(k.at("value"));}
 if(time<=scalar(keys.front().at("time")))return vector3(keys.front().at("value"));
 for(size_t i=1;i<keys.size();i++){
  float b=scalar(keys[i].at("time"));if(time<=b){float a=scalar(keys[i-1].at("time")),u=(time-a)/(b-a);return plus(times(vector3(keys[i-1].at("value")),1-u),times(vector3(keys[i].at("value")),u));}
 }
 return vector3(keys.back().at("value"));
}
inline float animatedScalar(const Json& j,float time){
 if(j.is_number())return scalar(j);
 const auto& keys=j.at("keys");if(!keys.is_array()||keys.empty())throw std::invalid_argument("Missing scalar keys");
 float previous=-std::numeric_limits<float>::infinity();
 for(const auto& k:keys){float t=scalar(k.at("time"));if(t<=previous)throw std::invalid_argument("Key times must increase");previous=t;scalar(k.at("value"));}
 if(time<=scalar(keys.front().at("time")))return scalar(keys.front().at("value"));
 for(size_t i=1;i<keys.size();i++){float b=scalar(keys[i].at("time"));if(time<=b){float a=scalar(keys[i-1].at("time"));return std::lerp(scalar(keys[i-1].at("value")),scalar(keys[i].at("value")),(time-a)/(b-a));}}
 return scalar(keys.back().at("value"));
}
inline Surface documentMaterial(const Json& j,float time=0){
 Surface s;s.albedo=animatedVector(j.value("albedo",Json::array({.8,.8,.8})),time);s.metallic=animatedScalar(j.value("metallic",Json(0)),time);s.roughness=animatedScalar(j.value("roughness",Json(.5)),time);
 if(s.metallic<0||s.metallic>1||s.roughness<0||s.roughness>1||s.albedo.x<0||s.albedo.y<0||s.albedo.z<0||s.albedo.x>1||s.albedo.y>1||s.albedo.z>1)throw std::invalid_argument("Material values must be in [0,1]");
 return s;
}
struct DocumentFrame{RayWorld world;CinematicCamera camera;};
struct DocumentMeshPart{Mesh mesh;V3 albedo{.8f,.8f,.8f};};
using MeshResolver=std::function<const std::vector<DocumentMeshPart>&(const std::string&)>;
inline DocumentFrame documentFrame(const Json& doc,float time,const MeshResolver& resolve={}){
 if(!std::isfinite(time))throw std::invalid_argument("Invalid time");

 DocumentFrame frame;const auto& cam=doc.at("camera");
 frame.camera.position=animatedVector(cam.at("position"),time);frame.camera.target=animatedVector(cam.at("target"),time);frame.camera.verticalFov=animatedScalar(cam.value("fov",Json(60)),time);
 if(doc.contains("light")){const auto& l=doc.at("light");frame.world.light.position=animatedVector(l.at("position"),time);frame.world.light.power=animatedVector(l.at("power"),time);}
 for(const auto& obj:doc.at("objects")){
  auto kind=obj.at("type").get<std::string>();auto material=documentMaterial(obj.value("material",Json::object()),time);
  if(kind=="sphere"){
   float r=scalar(obj.at("radius"));if(!(r>0))throw std::invalid_argument("Radius must be positive");
   frame.world.spheres.push_back({animatedVector(obj.at("position"),time),r,material});
  }else if(kind=="mesh"){
   if(!resolve)throw std::invalid_argument("No asset resolver");
   Transform transform;
   auto p=animatedVector(obj.value("position",Json::array({0,0,0})),time),r=animatedVector(obj.value("rotation",Json::array({0,0,0})),time),s=animatedVector(obj.value("scale",Json::array({1,1,1})),time);
   transform.position={p.x,p.y,p.z};transform.rotation={r.x,r.y,r.z};transform.scale={s.x,s.y,s.z};
   for(const auto& part:resolve(obj.at("asset").get<std::string>())){
    auto surface=material;if(!obj.contains("material")||!obj.at("material").contains("albedo"))surface.albedo=part.albedo;
    frame.world.addMesh(part.mesh,transform,surface);
   }
  }else if(kind=="quad"){
   const auto& v=obj.at("vertices");if(v.size()!=4)throw std::invalid_argument("Quad needs four vertices");
   auto a=vector3(v[0]),b=vector3(v[1]),c=vector3(v[2]),d=vector3(v[3]);
   frame.world.triangles.push_back({a,b,c,material});frame.world.triangles.push_back({a,c,d,material});
  }else throw std::invalid_argument("Unsupported object type");
 }
 return frame;
}
}
