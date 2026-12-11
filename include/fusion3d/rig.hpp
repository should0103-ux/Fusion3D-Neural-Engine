#pragma once
#include "fusion3d/mesh.hpp"
#include <glm/glm.hpp>
#include <glm/gtc/quaternion.hpp>
#include <glm/gtc/matrix_transform.hpp>
namespace fusion3d {
struct Joint {
 int parent=-1;
 glm::vec3 translation{0};
 glm::quat rotation{1,0,0,0};
 glm::vec3 scale{1};
 glm::mat4 inverseBind{1};
};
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
struct Weights{std::array<unsigned,4> joints{};std::array<float,4> weight{1,0,0,0};};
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
