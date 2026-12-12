#pragma once
#include "fusion3d/mesh.hpp"
#include <glm/glm.hpp>
#include <glm/gtc/quaternion.hpp>
#include <glm/gtc/matrix_transform.hpp>
namespace fusion3d {
struct JointLimit {
 bool enabled=false;
 glm::vec3 minimum{-3.14159265f},maximum{3.14159265f};
 glm::quat reference{1,0,0,0};
};
struct Joint {
 int parent=-1;
 glm::vec3 translation{0};
 glm::quat rotation{1,0,0,0};
 glm::vec3 scale{1};
 glm::mat4 inverseBind{1};
 JointLimit limit;
};
inline void constrainJoint(Joint& j){
 if(!j.limit.enabled)return;
 auto lo=j.limit.minimum,hi=j.limit.maximum;
 for(int i=0;i<3;i++)if(!std::isfinite(lo[i])||!std::isfinite(hi[i])||lo[i]>hi[i]||lo[i]<-3.141593f||hi[i]>3.141593f)throw std::invalid_argument("Invalid joint limits");
 auto relative=glm::normalize(glm::inverse(j.limit.reference)*j.rotation);
 auto angles=glm::eulerAngles(relative);
 j.rotation=glm::normalize(j.limit.reference*glm::quat(glm::clamp(angles,lo,hi)));
}
inline void blendPose(std::vector<Joint>& base,const std::vector<Joint>& layer,float weight,const std::vector<float>& mask={}){
 if(base.size()!=layer.size()||(!mask.empty()&&mask.size()!=base.size())||!std::isfinite(weight)||weight<0||weight>1)throw std::invalid_argument("Invalid pose blend");
 for(size_t i=0;i<base.size();i++){
  if(base[i].parent!=layer[i].parent)throw std::invalid_argument("Pose hierarchy mismatch");
  float m=mask.empty()?1.f:mask[i];if(!std::isfinite(m)||m<0||m>1)throw std::invalid_argument("Invalid blend mask");
  float w=weight*m;
  base[i].translation=glm::mix(base[i].translation,layer[i].translation,w);
  base[i].scale=glm::mix(base[i].scale,layer[i].scale,w);
  base[i].rotation=glm::normalize(glm::slerp(base[i].rotation,layer[i].rotation,w));
  constrainJoint(base[i]);
 }
}
inline std::vector<glm::mat4> jointMatrices(const std::vector<Joint>& joints){
 std::vector<glm::mat4> world,skin;world.reserve(joints.size());skin.reserve(joints.size());
 for(size_t i=0;i<joints.size();i++){
  const auto& j=joints[i];
  if(j.parent< -1||(j.parent>=0&&size_t(j.parent)>=i))throw std::invalid_argument("Joints must be parent-first");
  auto local=glm::translate(glm::mat4(1),j.translation)*glm::mat4_cast(glm::normalize(j.rotation))*glm::scale(glm::mat4(1),j.scale);
  world.push_back(j.parent<0?local:world[j.parent]*local);skin.push_back(world.back()*j.inverseBind);
 }
 return skin;
}
inline std::vector<glm::mat4> poseMatrices(const std::vector<Joint>& joints){
 auto copy=joints;for(auto& j:copy)j.inverseBind=glm::mat4(1);return jointMatrices(copy);
}
// CCD in mesh-local coordinates; changes pose rotations only, not rest data.
inline float solveIK(std::vector<Joint>& joints,size_t tip,size_t root,glm::vec3 target,int iterations=24,float tolerance=.001f){
 if(root>=tip||tip>=joints.size()||iterations<1||iterations>128||!(tolerance>0)||!std::isfinite(tolerance)||!std::isfinite(target.x)||!std::isfinite(target.y)||!std::isfinite(target.z))throw std::invalid_argument("Invalid IK settings");
 auto initial=poseMatrices(joints);(void)initial;
 std::vector<size_t> chain;int p=joints[tip].parent;
 while(p>=0){chain.push_back(size_t(p));if(size_t(p)==root)break;p=joints[p].parent;}
 if(chain.empty()||chain.back()!=root)throw std::invalid_argument("IK root must be ancestor of tip");
 for(int j=int(tip);j>=0;j=joints[j].parent)if(glm::length(joints[j].scale-glm::vec3(1))>1e-5f)throw std::invalid_argument("IK requires unit scale along ancestor chain");
 auto position=[](const glm::mat4& m){return glm::vec3(m[3]);};
 for(int i=0;i<iterations;i++){
  auto world=poseMatrices(joints);if(glm::length(position(world[tip])-target)<=tolerance)break;
  for(auto j:chain){
   world=poseMatrices(joints);auto pivot=position(world[j]),a=position(world[tip])-pivot,b=target-pivot;
   if(glm::length(a)<1e-6f||glm::length(b)<1e-6f)continue;
   a=glm::normalize(a);b=glm::normalize(b);float cosine=std::clamp(glm::dot(a,b),-1.f,1.f);
   glm::quat delta(1,0,0,0);
   if(cosine<-.999999f){auto axis=glm::normalize(glm::cross(a,std::abs(a.x)<.9f?glm::vec3(1,0,0):glm::vec3(0,1,0)));delta=glm::angleAxis(3.14159265359f,axis);}
   else if(cosine<.999999f){auto axis=glm::cross(a,b);delta=glm::normalize(glm::quat(1+cosine,axis.x,axis.y,axis.z));}
   glm::quat parent(1,0,0,0);if(joints[j].parent>=0)parent=glm::normalize(glm::quat_cast(world[joints[j].parent]));
   joints[j].rotation=glm::normalize(glm::inverse(parent)*delta*parent*joints[j].rotation);
   constrainJoint(joints[j]);
  }
 }
 return glm::length(position(poseMatrices(joints)[tip])-target);
}
struct Weights{std::array<unsigned,4> joints{};std::array<float,4> weight{1,0,0,0};};
// Heuristic distance-based binding against rest-pose bone segments.
inline std::vector<Weights> automaticWeights(const Mesh& mesh,const std::vector<Joint>& rest,float falloff=2.f){
 if(rest.empty()||rest.size()>1024||!std::isfinite(falloff)||falloff<1||falloff>8)throw std::invalid_argument("Invalid automatic binding settings");
 auto world=poseMatrices(rest);
 std::vector<std::pair<glm::vec3,glm::vec3>> segments;
 for(size_t i=0;i<rest.size();i++){
  auto end=glm::vec3(world[i][3]);auto start=rest[i].parent<0?end:glm::vec3(world[rest[i].parent][3]);
  segments.push_back({start,end});
 }
 std::vector<Weights> out;out.reserve(mesh.vertices.size());
 for(auto v:mesh.vertices){
  glm::vec3 p(v.x,v.y,v.z);
  std::vector<std::pair<float,unsigned>> ranked;ranked.reserve(rest.size());
  for(size_t i=0;i<segments.size();i++){
   auto [a,b]=segments[i];auto d=b-a;float len=glm::dot(d,d);
   float t=len>1e-12f?std::clamp(glm::dot(p-a,d)/len,0.f,1.f):0.f;
   float distance=glm::length(p-a-t*d);
   if(!std::isfinite(distance))throw std::invalid_argument("Invalid bind geometry");
   ranked.emplace_back(distance,unsigned(i));
  }
  size_t count=std::min(size_t(4),ranked.size());std::partial_sort(ranked.begin(),ranked.begin()+count,ranked.end());
  Weights w;w.weight.fill(0);float sum=0;
  float nearest=std::max(.0001f,ranked[0].first);
  for(size_t j=0;j<count;j++){w.joints[j]=ranked[j].second;w.weight[j]=std::pow(nearest/std::max(.0001f,ranked[j].first),falloff);sum+=w.weight[j];}
  for(auto& x:w.weight)x/=sum;
  out.push_back(w);
 }
 return out;
}
inline Mesh skinMesh(const Mesh& original,const std::vector<Weights>& weights,const std::vector<glm::mat4>& matrices){
 if(original.vertices.size()!=weights.size())throw std::invalid_argument("Skin weight count");
 Mesh out=original;
 for(size_t i=0;i<weights.size();i++){
  auto v=original.vertices[i];glm::vec4 p(0);float sum=0;
  for(int j=0;j<4;j++){float w=weights[i].weight[j];if(!std::isfinite(w)||w<0)throw std::invalid_argument("Invalid skin weight");if(w==0)continue;
   p+=w*(matrices.at(weights[i].joints[j])*glm::vec4(v.x,v.y,v.z,1));sum+=w;}
  if(!(sum>0)||!std::isfinite(sum))throw std::invalid_argument("Empty skin weights");
  p/=sum;out.vertices[i]={p.x,p.y,p.z};
 }
 return out;
}
struct MorphTarget{std::vector<V3> delta;float weight=0;};
inline Mesh morphMesh(const Mesh& original,const std::vector<MorphTarget>& targets){
 Mesh out=original;
 for(const auto& t:targets){
  if(t.delta.size()!=out.vertices.size()||!std::isfinite(t.weight))throw std::invalid_argument("Morph target");
  for(size_t i=0;i<t.delta.size();i++){auto d=t.delta[i];auto& p=out.vertices[i];p.x+=d.x*t.weight;p.y+=d.y*t.weight;p.z+=d.z*t.weight;}
 }
 return out;
}
}
