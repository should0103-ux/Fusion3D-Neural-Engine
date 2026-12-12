#pragma once
#include "fusion3d/pathtrace.hpp"
#include <nlohmann/json.hpp>
#include <functional>
#include <optional>
#include "fusion3d/rig.hpp"
#include "fusion3d/cloth.hpp"
#include "fusion3d/hair.hpp"
#include "fusion3d/mesh_edit.hpp"
namespace fusion3d {
using Json=nlohmann::json;
inline float scalar(const Json& value){
 float f=value.get<float>();if(!std::isfinite(f))throw std::invalid_argument("Nonfinite number");return f;
}
inline V3 vector3(const Json& j){
 if(!j.is_array()||j.size()!=3)throw std::invalid_argument("Expected vector3");
 return {scalar(j[0]),scalar(j[1]),scalar(j[2])};
}
inline float segmentFraction(const Json& key,float u){
 auto mode=key.value("interpolation",std::string("linear"));
 if(mode=="step")return u>=1?1.f:0.f;
 if(mode=="smooth")return u*u*(3-2*u);
 if(mode=="linear")return u;
 throw std::invalid_argument("Unknown interpolation mode");
}
inline float cubicHermite(float a,float b,float out,float in,float dt,float u){
 float u2=u*u,u3=u2*u;
 return (2*u3-3*u2+1)*a+(u3-2*u2+u)*dt*out+(-2*u3+3*u2)*b+(u3-u2)*dt*in;
}
inline V3 animatedVector(const Json& j,float time){
 if(j.is_array())return vector3(j);
 const auto& keys=j.at("keys");
 if(!keys.is_array()||keys.empty())throw std::invalid_argument("Missing animation keys");
 float previous=-std::numeric_limits<float>::infinity();
 for(const auto& k:keys){float t=scalar(k.at("time"));if(t<=previous)throw std::invalid_argument("Key times must increase");previous=t;vector3(k.at("value"));}
 if(time<=scalar(keys.front().at("time")))return vector3(keys.front().at("value"));
 for(size_t i=1;i<keys.size();i++){
  float b=scalar(keys[i].at("time"));if(time<=b){float a=scalar(keys[i-1].at("time")),u=(time-a)/(b-a);
   auto p=vector3(keys[i-1].at("value")),q=vector3(keys[i].at("value"));
   if(keys[i-1].value("interpolation",std::string("linear"))=="cubic"){
    auto m=vector3(keys[i-1].value("outTangent",Json::array({0,0,0}))),n=vector3(keys[i].value("inTangent",Json::array({0,0,0})));
    return {cubicHermite(p.x,q.x,m.x,n.x,b-a,u),cubicHermite(p.y,q.y,m.y,n.y,b-a,u),cubicHermite(p.z,q.z,m.z,n.z,b-a,u)};
   }
   u=segmentFraction(keys[i-1],u);return plus(times(p,1-u),times(q,u));}
 }
 return vector3(keys.back().at("value"));
}
inline float animatedScalar(const Json& j,float time){
 if(j.is_number())return scalar(j);
 const auto& keys=j.at("keys");if(!keys.is_array()||keys.empty())throw std::invalid_argument("Missing scalar keys");
 float previous=-std::numeric_limits<float>::infinity();
 for(const auto& k:keys){float t=scalar(k.at("time"));if(t<=previous)throw std::invalid_argument("Key times must increase");previous=t;scalar(k.at("value"));}
 if(time<=scalar(keys.front().at("time")))return scalar(keys.front().at("value"));
 for(size_t i=1;i<keys.size();i++){float b=scalar(keys[i].at("time"));if(time<=b){float a=scalar(keys[i-1].at("time"));float u=(time-a)/(b-a),p=scalar(keys[i-1].at("value")),q=scalar(keys[i].at("value"));
   if(keys[i-1].value("interpolation",std::string("linear"))=="cubic")return cubicHermite(p,q,scalar(keys[i-1].value("outTangent",Json(0))),scalar(keys[i].value("inTangent",Json(0))),b-a,u);
   return std::lerp(p,q,segmentFraction(keys[i-1],u));}}
 return scalar(keys.back().at("value"));
}
using TextureResolver=std::function<std::shared_ptr<const Texture>(const std::string&)>;
inline Surface documentMaterial(const Json& j,float time=0,const TextureResolver& textures={}){
 Surface s;s.albedo=animatedVector(j.value("albedo",Json::array({.8,.8,.8})),time);s.metallic=animatedScalar(j.value("metallic",Json(0)),time);s.roughness=animatedScalar(j.value("roughness",Json(.5)),time);
 if(s.metallic<0||s.metallic>1||s.roughness<0||s.roughness>1||s.albedo.x<0||s.albedo.y<0||s.albedo.z<0||s.albedo.x>1||s.albedo.y>1||s.albedo.z>1)throw std::invalid_argument("Material values must be in [0,1]");
 for(auto [key,map]:{std::pair{"colorMap",&s.colorMap},std::pair{"roughnessMap",&s.roughnessMap},std::pair{"metallicMap",&s.metallicMap},std::pair{"normalMap",&s.normalMap}}){
  if(j.contains(key)){if(!textures)throw std::invalid_argument("Texture resolver missing");*map=textures(j.at(key).get<std::string>());if(!*map)throw std::runtime_error("Texture not loaded");}
 }
 s.transmission=animatedScalar(j.value("transmission",Json(0)),time);
 s.ior=animatedScalar(j.value("ior",Json(1.5)),time);
 s.smooth=j.value("smooth",false);
 s.subsurface=animatedScalar(j.value("subsurface",Json(0)),time);
 s.scatterDistance=animatedScalar(j.value("scatterDistance",Json(.08)),time);
 s.scatterColor=animatedVector(j.value("scatterColor",Json::array({1,.45,.25})),time);
 if(s.subsurface<0||s.subsurface>1||s.scatterDistance<=0||s.scatterDistance>100||s.scatterColor.x<0||s.scatterColor.y<0||s.scatterColor.z<0||s.scatterColor.x>1||s.scatterColor.y>1||s.scatterColor.z>1)throw std::invalid_argument("Invalid scattering material settings");
 if(s.transmission<0||s.transmission>1||s.ior<1.001f||s.ior>3)throw std::invalid_argument("Invalid dielectric material settings");
 s.normalStrength=animatedScalar(j.value("normalStrength",Json(1)),time);
 s.emission=animatedVector(j.value("emission",Json::array({0,0,0})),time);
 if(s.normalStrength<0||s.normalStrength>4||s.emission.x<0||s.emission.y<0||s.emission.z<0)throw std::invalid_argument("Invalid emission or normal strength");
 return s;
}
inline glm::vec3 glmVector(V3 v){return {v.x,v.y,v.z};}
inline glm::quat quaternion4(const Json& j){
 if(!j.is_array()||j.size()!=4)throw std::invalid_argument("Expected quaternion [w,x,y,z]");
 glm::quat q(scalar(j[0]),scalar(j[1]),scalar(j[2]),scalar(j[3]));
 if(glm::length(q)<1e-6f)throw std::invalid_argument("Zero quaternion");
 return glm::normalize(q);
}
inline glm::quat animatedQuaternion(const Json& j,float time){
 if(j.is_array())return quaternion4(j);
 const auto& keys=j.at("keys");if(!keys.is_array()||keys.empty())throw std::invalid_argument("Missing quaternion keys");
 float previous=-std::numeric_limits<float>::infinity();
 for(const auto& k:keys){float t=scalar(k.at("time"));if(t<=previous)throw std::invalid_argument("Key times must increase");previous=t;quaternion4(k.at("value"));}
 if(time<=scalar(keys.front().at("time")))return quaternion4(keys.front().at("value"));
 for(size_t i=1;i<keys.size();i++){
  float b=scalar(keys[i].at("time"));if(time<=b){
   float a=scalar(keys[i-1].at("time")),u=segmentFraction(keys[i-1],(time-a)/(b-a));
   return glm::normalize(glm::slerp(quaternion4(keys[i-1].at("value")),quaternion4(keys[i].at("value")),u));
  }
 }
 return quaternion4(keys.back().at("value"));
}
inline glm::mat4 bindMatrix(const Json& j){
 if(!j.is_array()||j.size()!=16)throw std::invalid_argument("Expected 16 inverse bind values, column-major");
 glm::mat4 m(1);
 for(int c=0;c<4;c++)for(int r=0;r<4;r++)m[c][r]=scalar(j[c*4+r]);
 return m;
}
struct EvaluatedRig {std::vector<Joint> joints,rest;};
inline EvaluatedRig evaluateRig(const Json& rig,float time){
  std::vector<Joint> joints,rest;
  for(const auto& j:rig.at("joints")){
   Joint bind;bind.parent=j.value("parent",-1);
   bind.translation=glmVector(vector3(j.value("bindTranslation",Json::array({0,0,0}))));
   bind.rotation=glm::quat(glmVector(vector3(j.value("bindRotation",Json::array({0,0,0})))));
   bind.scale=glmVector(vector3(j.value("bindScale",Json::array({1,1,1}))));
   if(j.contains("bindQuaternion"))bind.rotation=quaternion4(j.at("bindQuaternion"));
   if(j.contains("limits")){
    bind.limit.enabled=true;bind.limit.reference=bind.rotation;
    bind.limit.minimum=glmVector(vector3(j.at("limits").at("min")));
    bind.limit.maximum=glmVector(vector3(j.at("limits").at("max")));
   }
   rest.push_back(bind);
   Joint pose=bind;
   if(j.contains("translation"))pose.translation=glmVector(animatedVector(j.at("translation"),time));
   if(j.contains("rotation"))pose.rotation=glm::quat(glmVector(animatedVector(j.at("rotation"),time)));
   if(j.contains("scale"))pose.scale=glmVector(animatedVector(j.at("scale"),time));
   if(j.contains("quaternion"))pose.rotation=animatedQuaternion(j.at("quaternion"),time);
   constrainJoint(pose);joints.push_back(pose);
  }
  if(rig.contains("layers")){
   for(const auto& layer:rig.at("layers")){
    float weight=animatedScalar(layer.value("weight",Json(1)),time),localTime=time*scalar(layer.value("speed",Json(1)))+scalar(layer.value("offset",Json(0)));
    if(!std::isfinite(localTime))throw std::invalid_argument("Invalid layer time");
    auto pose=joints;std::vector<float> mask(joints.size(),0);
    for(const auto& channel:layer.at("channels")){
     int index=channel.at("joint").get<int>();if(index<0||size_t(index)>=joints.size())throw std::invalid_argument("Unknown layer joint");
     auto& j=pose[index];mask[index]=scalar(channel.value("mask",Json(1)));
     if(channel.contains("translation"))j.translation=glmVector(animatedVector(channel.at("translation"),localTime));
     if(channel.contains("rotation"))j.rotation=glm::quat(glmVector(animatedVector(channel.at("rotation"),localTime)));
     if(channel.contains("quaternion"))j.rotation=animatedQuaternion(channel.at("quaternion"),localTime);
     if(channel.contains("scale"))j.scale=glmVector(animatedVector(channel.at("scale"),localTime));
    }
    blendPose(joints,pose,weight,mask);
   }
  }
  if(rig.contains("retarget")){
   const auto& motion=rig.at("retarget");
   float weight=animatedScalar(motion.value("weight",Json(1)),time),localTime=time*scalar(motion.value("speed",Json(1)))+scalar(motion.value("offset",Json(0)));
   if(!std::isfinite(localTime))throw std::invalid_argument("Invalid retarget time");
   auto layer=joints;std::vector<float> mask(joints.size(),0);
   for(const auto& channel:motion.at("channels")){
    int i=channel.at("joint").get<int>();
    if(i<0||size_t(i)>=joints.size())throw std::invalid_argument("Unknown retarget joint");
    auto bind=quaternion4(channel.value("sourceBind",Json::array({1,0,0,0})));
    auto basis=quaternion4(channel.value("basis",Json::array({1,0,0,0})));
    auto rotation=animatedQuaternion(channel.at("sourceRotation"),localTime);
    auto delta=glm::normalize(glm::inverse(bind)*rotation);
    layer[i].rotation=glm::normalize(rest[i].rotation*basis*delta*glm::inverse(basis));
    mask[i]=scalar(channel.value("mask",Json(1)));
   }
   blendPose(joints,layer,weight,mask);
  }
  auto bindWorld=jointMatrices(rest);
  for(size_t i=0;i<joints.size();i++){
   if(std::abs(glm::determinant(bindWorld[i]))<1e-8f)throw std::invalid_argument("Singular bind transform");
   const auto& j=rig.at("joints")[i];
   joints[i].inverseBind=j.contains("inverseBind")?bindMatrix(j.at("inverseBind")):glm::inverse(bindWorld[i]);
  }
  if(rig.contains("ik")){
   for(const auto& constraint:rig.at("ik")){
    int tip=constraint.at("tip").get<int>(),root=constraint.at("root").get<int>();
    if(tip<0||root<0)throw std::invalid_argument("Invalid IK joint");
    auto target=glmVector(animatedVector(constraint.at("target"),time));
    float strength=animatedScalar(constraint.value("strength",Json(1)),time);
    if(strength<0||strength>1)throw std::invalid_argument("Invalid IK strength");
    auto solved=joints;solveIK(solved,size_t(tip),size_t(root),target,constraint.value("iterations",24));
    for(size_t j=0;j<joints.size();j++){joints[j].rotation=glm::normalize(glm::slerp(joints[j].rotation,solved[j].rotation,strength));constrainJoint(joints[j]);}
   }
  }
 return {std::move(joints),std::move(rest)};
}
inline Mesh documentDeform(const Mesh& base,const Json& obj,float time){
 Mesh mesh=base;
 if(obj.contains("vertexEdits")){
  validateMesh(mesh);
  for(const auto& edit:obj.at("vertexEdits")){
   auto i=edit.at("index").get<long long>();if(i<0||size_t(i)>=mesh.vertices.size())throw std::invalid_argument("Unknown vertex edit index");
   mesh.vertices[size_t(i)]=plus(mesh.vertices[size_t(i)],animatedVector(edit.at("offset"),time));
  }
 }
 if(obj.contains("morphs")){
  std::vector<MorphTarget> targets;
  for(const auto& j:obj.at("morphs")){
   MorphTarget t;t.weight=animatedScalar(j.at("weight"),time);
   for(const auto& v:j.at("delta"))t.delta.push_back(vector3(v));
   targets.push_back(std::move(t));
  }
  mesh=morphMesh(mesh,targets);
 }
 if(obj.contains("rig")){
  const auto& rig=obj.at("rig");auto evaluated=evaluateRig(rig,time);
  const auto& joints=evaluated.joints;const auto& rest=evaluated.rest;
  std::vector<Weights> weights;
  if(!rig.contains("weights")&&rig.value("autoWeights",false))weights=automaticWeights(base,rest,scalar(rig.value("weightFalloff",Json(2))));
  else for(const auto& j:rig.at("weights")){
   const auto& ids=j.at("joints");const auto& values=j.at("values");
   if(!ids.is_array()||!values.is_array()||ids.empty()||ids.size()>4||ids.size()!=values.size())throw std::invalid_argument("Expected 1–4 skin influences");
   Weights w;w.weight.fill(0);
   for(size_t i=0;i<ids.size();i++){
    int id=ids[i].get<int>();if(id<0||size_t(id)>=joints.size())throw std::invalid_argument("Unknown joint");
    w.joints[i]=unsigned(id);w.weight[i]=scalar(values[i]);
   }
   weights.push_back(w);
  }
  mesh=skinMesh(mesh,weights,jointMatrices(joints));
 }
 if(obj.contains("cloth")){
  if(obj.contains("rig")||obj.contains("morphs"))throw std::invalid_argument("Cloth on deforming skeletons not yet supported");
  const auto& c=obj.at("cloth");ClothSettings settings;
  settings.gravity=scalar(c.value("gravity",Json(9.81)));
  settings.damping=scalar(c.value("damping",Json(.02)));
  settings.stiffness=scalar(c.value("stiffness",Json(.9)));
  settings.ground=scalar(c.value("ground",Json(-1)));
  settings.wind=vector3(c.value("wind",Json::array({0,0,0})));
  settings.iterations=c.value("iterations",8);
  std::vector<size_t> pins;
  for(const auto& i:c.at("pins")){auto p=i.get<long long>();if(p<0||size_t(p)>=mesh.vertices.size())throw std::invalid_argument("Invalid cloth anchor");pins.push_back(size_t(p));}
  mesh=sampleCloth(mesh,pins,settings,time);
 }
 if(obj.contains("modifiers")){
  const auto& modifiers=obj.at("modifiers");
  if(!modifiers.is_array()||modifiers.size()>8)throw std::invalid_argument("Mesh modifier stack limit");
  for(const auto& modifier:modifiers){
   auto type=modifier.at("type").get<std::string>();
   if(type=="cleanup")mesh=cleanMesh(mesh,scalar(modifier.value("areaEpsilon",Json(1e-10))),modifier.value("weldExact",true));
   else if(type=="smooth")mesh=smoothMesh(std::move(mesh),modifier.value("iterations",1),animatedScalar(modifier.value("strength",Json(.5)),time),modifier.value("preserveBoundary",true));
   else if(type=="subdivide")mesh=subdivideMesh(std::move(mesh),modifier.value("levels",1));
   else throw std::invalid_argument("Unknown mesh modifier");
  }
 }
 return mesh;
}
inline Mesh documentInlineMesh(const Json& obj){
 Mesh m;for(const auto& v:obj.at("vertices"))m.vertices.push_back(vector3(v));
 for(const auto& f:obj.at("faces")){
  if(!f.is_array()||f.size()!=3)throw std::invalid_argument("Expected triangle");
  std::array<size_t,3> ids{};
  for(size_t i=0;i<3;i++){auto index=f[i].get<long long>();if(index<0||size_t(index)>=m.vertices.size())throw std::invalid_argument("Face index");ids[i]=size_t(index);}
  m.faces.push_back(ids);
 }
 if(obj.contains("uv"))for(const auto& v:obj.at("uv")){if(!v.is_array()||v.size()!=2)throw std::invalid_argument("Expected UV pair");m.uv.push_back({scalar(v[0]),scalar(v[1])});}
 if(m.vertices.empty()||m.faces.empty())throw std::invalid_argument("Empty inline mesh");
 return m;
}
inline Transform objectTransform(const Json& obj,float time){
 Transform transform;
 auto p=animatedVector(obj.value("position",Json::array({0,0,0})),time),r=animatedVector(obj.value("rotation",Json::array({0,0,0})),time),s=animatedVector(obj.value("scale",Json::array({1,1,1})),time);
 transform.position={p.x,p.y,p.z};transform.rotation={r.x,r.y,r.z};transform.scale={s.x,s.y,s.z};
 return transform;
}
inline Mesh attachMesh(Mesh mesh,const Transform& local,const Json& attachment,const Json& doc,float time){
 auto name=attachment.at("object").get<std::string>();const Json* parent=nullptr;
 for(const auto& obj:doc.at("objects"))if(obj.value("name",std::string{})==name){
  if(parent)throw std::invalid_argument("Ambiguous attachment object");parent=&obj;
 }
 if(!parent||parent->at("type")!="mesh"||!parent->contains("rig")||parent->contains("attachment"))throw std::invalid_argument("Attachment requires a named explicit rig mesh");
 auto pose=evaluateRig(parent->at("rig"),time);auto matrices=poseMatrices(pose.joints);
 int joint=attachment.at("joint").get<int>();if(joint<0||size_t(joint)>=matrices.size())throw std::invalid_argument("Invalid attachment joint");
 auto parentTransform=objectTransform(*parent,time);
 for(auto& vertex:mesh.vertices){
  auto p=transformed(vertex,local);auto q=matrices[joint]*glm::vec4(p.x,p.y,p.z,1);
  vertex=transformed({q.x,q.y,q.z},parentTransform);
 }
 return mesh;
}
struct DocumentFrame{RayWorld world;CinematicCamera camera;};
struct DocumentMeshPart{Mesh mesh;V3 albedo{.8f,.8f,.8f};std::optional<float> metallic,roughness;std::optional<V3> emission;std::shared_ptr<const Texture> importedColorMap,importedMetallicMap,importedRoughnessMap,importedNormalMap;std::optional<float> importedNormalStrength;};
using MeshResolver=std::function<const std::vector<DocumentMeshPart>&(const std::string&)>;
using AnimatedMeshResolver=std::function<std::vector<DocumentMeshPart>(const std::string&,unsigned,float,bool)>;
inline DocumentFrame documentFrame(const Json& doc,float time,const MeshResolver& resolve={},const TextureResolver& textures={},const AnimatedMeshResolver& animated={}){
 if(!std::isfinite(time))throw std::invalid_argument("Invalid time");

 DocumentFrame frame;
 const Json* active=&doc.at("camera");float cameraTime=time;
 if(doc.contains("shots")){
  const auto& shots=doc.at("shots");if(!shots.is_array())throw std::invalid_argument("Expected shot array");
  float last=-std::numeric_limits<float>::infinity();
  for(const auto& shot:shots){
   float start=scalar(shot.at("start")),end=scalar(shot.at("end"));
   if(start<0||end<=start||start<last)throw std::invalid_argument("Shots must be ordered and nonoverlapping");
   last=end;
   if(time>=start&&time<end){active=&shot.at("camera");cameraTime=time-start;}
  }
 }
 const auto& cam=*active;
 frame.camera.position=animatedVector(cam.at("position"),cameraTime);frame.camera.target=animatedVector(cam.at("target"),cameraTime);frame.camera.verticalFov=animatedScalar(cam.value("fov",Json(60)),cameraTime);
 if(cam.contains("trackObject")){
  auto name=cam.at("trackObject").get<std::string>();const Json* subject=nullptr;
  for(const auto& obj:doc.at("objects"))if(obj.value("name",std::string{})==name){
   if(subject)throw std::invalid_argument("Ambiguous camera tracking subject");subject=&obj;
  }
  if(!subject||subject->at("type")=="quad")throw std::invalid_argument("Camera tracking subject unavailable");
  auto center=animatedVector(subject->value("position",Json::array({0,0,0})),time);
  frame.camera.target=plus(center,animatedVector(cam.value("trackOffset",Json::array({0,0,0})),cameraTime));
  if(cam.contains("followOffset"))frame.camera.position=plus(center,animatedVector(cam.at("followOffset"),cameraTime));
 }
 frame.camera.up=animatedVector(cam.value("up",Json::array({0,1,0})),cameraTime);
 float roll=animatedScalar(cam.value("roll",Json(0)),cameraTime);
 auto forward=unit(sub(frame.camera.target,frame.camera.position));
 auto right=unit(cross(frame.camera.up,forward));auto vertical=cross(forward,right);
 frame.camera.up=plus(times(vertical,std::cos(roll)),times(right,std::sin(roll)));
 frame.camera.apertureRadius=animatedScalar(cam.value("apertureRadius",Json(0)),cameraTime);
 frame.camera.focusDistance=animatedScalar(cam.value("focusDistance",Json(5)),cameraTime);
 if(cam.value("autoFocus",false)){auto d=sub(frame.camera.target,frame.camera.position);frame.camera.focusDistance=std::sqrt(dot(d,d));}
 auto readLight=[&](const Json& l){
  PointLight light;light.position=animatedVector(l.at("position"),time);light.power=animatedVector(l.at("power"),time);
  light.radius=animatedScalar(l.value("radius",Json(0)),time);
  if(light.radius<0||light.power.x<0||light.power.y<0||light.power.z<0)throw std::invalid_argument("Invalid light settings");
  return light;
 };
 if(doc.contains("environment")){
  const auto& e=doc.at("environment");
  frame.world.environmentHorizon=animatedVector(e.value("horizon",Json::array({.28,.30,.34})),time);
  frame.world.environmentZenith=animatedVector(e.value("zenith",Json::array({.55,.72,1})),time);
  frame.world.environmentStrength=animatedScalar(e.value("strength",Json(1)),time);
  frame.world.environmentRotation=animatedScalar(e.value("rotation",Json(0)),time);
  auto a=frame.world.environmentHorizon,b=frame.world.environmentZenith;
  if(frame.world.environmentStrength<0||frame.world.environmentStrength>100||a.x<0||a.y<0||a.z<0||b.x<0||b.y<0||b.z<0||a.x>100||a.y>100||a.z>100||b.x>100||b.y>100||b.z>100)throw std::invalid_argument("Invalid environment settings");
  if(e.contains("map")){
   if(!textures)throw std::invalid_argument("Environment texture resolver missing");
   frame.world.environmentMap=textures(e.at("map").get<std::string>());
   if(!frame.world.environmentMap)throw std::runtime_error("Environment texture not loaded");
  }
 }
 if(doc.contains("light"))frame.world.light=readLight(doc.at("light"));
 if(doc.contains("lights")){
  if(!doc.at("lights").is_array())throw std::invalid_argument("Expected light array");
  for(const auto& light:doc.at("lights"))frame.world.additionalLights.push_back(readLight(light));
 }
 size_t objectId=0;
 for(const auto& obj:doc.at("objects")){
  auto kind=obj.at("type").get<std::string>();auto material=documentMaterial(obj.value("material",Json::object()),time,textures);
  material.objectId=++objectId;
  if(kind=="sphere"){
   float r=scalar(obj.at("radius"));if(!(r>0))throw std::invalid_argument("Radius must be positive");
   frame.world.spheres.push_back({animatedVector(obj.at("position"),time),r,material});
  }else if(kind=="hair"){
   HairSettings settings;
   settings.radius=animatedScalar(obj.value("radius",Json(.012)),time);
   settings.tipRatio=scalar(obj.value("tipRatio",Json(.15)));
   settings.frequency=scalar(obj.value("frequency",Json(2)));
   settings.wind=animatedVector(obj.value("wind",Json::array({0,0,0})),time);
   settings.sides=obj.value("sides",5);
   std::vector<HairStrand> strands;
   for(const auto& guide:obj.at("strands")){
    HairStrand strand;for(const auto& p:guide)strand.push_back(vector3(p));strands.push_back(std::move(strand));
   }
   Transform transform;
   auto p=animatedVector(obj.value("position",Json::array({0,0,0})),time),r=animatedVector(obj.value("rotation",Json::array({0,0,0})),time),s=animatedVector(obj.value("scale",Json::array({1,1,1})),time);
   transform.position={p.x,p.y,p.z};transform.rotation={r.x,r.y,r.z};transform.scale={s.x,s.y,s.z};
   material.smooth=true;
   auto mesh=hairMesh(strands,settings,time);
   if(obj.contains("attachment"))frame.world.addMesh(attachMesh(std::move(mesh),transform,obj.at("attachment"),doc,time),Transform{},material);
   else frame.world.addMesh(mesh,transform,material);
  }else if(kind=="mesh"){

   Transform transform;
   auto p=animatedVector(obj.value("position",Json::array({0,0,0})),time),r=animatedVector(obj.value("rotation",Json::array({0,0,0})),time),s=animatedVector(obj.value("scale",Json::array({1,1,1})),time);
   transform.position={p.x,p.y,p.z};transform.rotation={r.x,r.y,r.z};transform.scale={s.x,s.y,s.z};
   if(obj.contains("vertices")){
    frame.world.addMesh(documentDeform(documentInlineMesh(obj),obj,time),transform,material);
    continue;
   }
   auto name=obj.at("asset").get<std::string>();
   std::vector<DocumentMeshPart> posed;
   if(obj.contains("clip")){
    if(!animated)throw std::invalid_argument("No animated asset resolver");
    if(obj.contains("rig")||obj.contains("morphs")||obj.contains("cloth"))throw std::invalid_argument("Imported clip cannot be combined with explicit deformation yet");
    auto clip=obj.at("clip").get<int>();if(clip<0)throw std::invalid_argument("Invalid clip index");
    float speed=scalar(obj.value("clipSpeed",Json(1))),offset=scalar(obj.value("clipOffset",Json(0)));
    posed=animated(name,unsigned(clip),time*speed+offset,obj.value("loop",true));
   }else if(!resolve)throw std::invalid_argument("No asset resolver");
   const auto& parts=obj.contains("clip")?posed:resolve(name);
   if(parts.size()!=1&&(obj.contains("rig")||obj.contains("morphs")||obj.contains("cloth")))throw std::invalid_argument("Explicit rig requires a single mesh part");
   for(const auto& part:parts){
    auto surface=material;const auto authored=obj.value("material",Json::object());
    if(!authored.contains("albedo"))surface.albedo=surface.colorMap?V3{1,1,1}:part.albedo;
    if(!authored.contains("colorMap")&&part.importedColorMap)surface.colorMap=part.importedColorMap;
    if(!authored.contains("metallicMap")&&part.importedMetallicMap)surface.metallicMap=part.importedMetallicMap;
    if(!authored.contains("roughnessMap")&&part.importedRoughnessMap)surface.roughnessMap=part.importedRoughnessMap;
    if(!authored.contains("normalMap")&&part.importedNormalMap){surface.normalMap=part.importedNormalMap;if(!authored.contains("normalStrength")&&part.importedNormalStrength)surface.normalStrength=*part.importedNormalStrength;}
    if(!authored.contains("metallic")&&part.metallic)surface.metallic=*part.metallic;
    if(!authored.contains("roughness")&&part.roughness)surface.roughness=*part.roughness;
    if(!authored.contains("emission")&&part.emission)surface.emission=*part.emission;
    frame.world.addMesh(documentDeform(part.mesh,obj,time),transform,surface);
   }
  }else if(kind=="quad"){
   const auto& v=obj.at("vertices");if(v.size()!=4)throw std::invalid_argument("Quad needs four vertices");
   auto a=vector3(v[0]),b=vector3(v[1]),c=vector3(v[2]),d=vector3(v[3]);
   Mesh quad;quad.vertices={a,b,c,d};quad.faces={{0,1,2},{0,2,3}};quad.uv={{0,0},{1,0},{1,1},{0,1}};frame.world.addMesh(quad,Transform{},material);
  }else throw std::invalid_argument("Unsupported object type");
 }
 return frame;
}
}
