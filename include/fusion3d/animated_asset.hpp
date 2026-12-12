#pragma once
#include "fusion3d/asset_import.hpp"
#include <map>
#include <functional>
namespace fusion3d {
inline aiVector3D sampleVectorKeys(const aiVectorKey* keys,unsigned count,double t,aiVector3D fallback){
 if(!count)return fallback;
 if(t<=keys[0].mTime)return keys[0].mValue;
 for(unsigned i=1;i<count;i++)if(t<=keys[i].mTime){
  double span=keys[i].mTime-keys[i-1].mTime;
  if(span<=0)return keys[i].mValue;
  auto a=keys[i-1].mValue,b=keys[i].mValue;return a+(b-a)*ai_real((t-keys[i-1].mTime)/span);
 }
 return keys[count-1].mValue;
}
inline aiQuaternion sampleRotationKeys(const aiQuatKey* keys,unsigned count,double t,aiQuaternion fallback){
 if(!count)return fallback;
 if(t<=keys[0].mTime)return keys[0].mValue;
 for(unsigned i=1;i<count;i++)if(t<=keys[i].mTime){
  double span=keys[i].mTime-keys[i-1].mTime;if(span<=0)return keys[i].mValue;
  aiQuaternion out;aiQuaternion::Interpolate(out,keys[i-1].mValue,keys[i].mValue,ai_real((t-keys[i-1].mTime)/span));return out.Normalize();
 }
 return keys[count-1].mValue;
}
inline ImportedAsset sampleAnimatedScene(const aiScene& scene,unsigned clip,double seconds,bool loop){
 if(!scene.mRootNode||clip>=scene.mNumAnimations||!std::isfinite(seconds))throw std::invalid_argument("Invalid animation clip or time");
 const auto& animation=*scene.mAnimations[clip];double ticks=animation.mTicksPerSecond>0?animation.mTicksPerSecond:25;
 double time=seconds*ticks;
 if(!std::isfinite(time)||!std::isfinite(animation.mDuration)||animation.mDuration<0)throw std::invalid_argument("Invalid animation duration");
 if(loop&&animation.mDuration>0){time=std::fmod(time,animation.mDuration);if(time<0)time+=animation.mDuration;}
 else time=std::clamp(time,0.,animation.mDuration);
 std::map<std::string,const aiNodeAnim*> channels;
 for(unsigned i=0;i<animation.mNumChannels;i++){auto* c=animation.mChannels[i];if(!channels.emplace(c->mNodeName.C_Str(),c).second)throw std::runtime_error("Duplicate animation channel");}
 std::map<std::string,aiMatrix4x4> globals;
 std::map<std::string,unsigned> nameCount;
 std::vector<std::pair<unsigned,aiMatrix4x4>> instances;
 std::function<void(const aiNode*,aiMatrix4x4)> visit=[&](const aiNode* node,aiMatrix4x4 parent){
  auto name=std::string(node->mName.C_Str());auto local=node->mTransformation;
  if(auto it=channels.find(name);it!=channels.end()){
   auto* c=it->second;aiVector3D scale,pos;aiQuaternion rot;local.Decompose(scale,rot,pos);
   scale=sampleVectorKeys(c->mScalingKeys,c->mNumScalingKeys,time,scale);
   pos=sampleVectorKeys(c->mPositionKeys,c->mNumPositionKeys,time,pos);
   rot=sampleRotationKeys(c->mRotationKeys,c->mNumRotationKeys,time,rot);
   local=aiMatrix4x4(scale,rot,pos);
  }
  auto global=parent*local;globals[name]=global;++nameCount[name];
  for(unsigned i=0;i<node->mNumMeshes;i++){if(node->mMeshes[i]>=scene.mNumMeshes)throw std::runtime_error("Invalid mesh instance");instances.emplace_back(node->mMeshes[i],global);}
  for(unsigned i=0;i<node->mNumChildren;i++)visit(node->mChildren[i],global);
 };
 visit(scene.mRootNode,aiMatrix4x4{});
 for(const auto& [name,c]:channels)if(nameCount[name]!=1)throw std::runtime_error("Missing or ambiguous animated node: "+name);
 auto converted=convertAsset(&scene);std::map<unsigned,size_t> mapping;size_t next=0;
 for(unsigned i=0;i<scene.mNumMeshes;i++){
  const auto& mesh=*scene.mMeshes[i];bool triangles=false;
  for(unsigned f=0;f<mesh.mNumFaces;f++)if(mesh.mFaces[f].mNumIndices==3){triangles=true;break;}
  if(triangles)mapping[i]=next++;
 }
 ImportedAsset result;
 for(const auto& [index,model]:instances){
  auto it=mapping.find(index);if(it==mapping.end())continue;
  const auto& src=*scene.mMeshes[index];auto part=converted.at(it->second);
  std::vector<aiVector3D> sum(src.mNumVertices,aiVector3D(0,0,0));std::vector<float> weights(src.mNumVertices,0);
  for(unsigned i=0;i<src.mNumBones;i++){
   const auto& bone=*src.mBones[i];std::string name=bone.mName.C_Str();
   if(nameCount[name]!=1)throw std::runtime_error("Missing or ambiguous bone: "+name);
   auto transform=globals.at(name)*bone.mOffsetMatrix;
   for(unsigned j=0;j<bone.mNumWeights;j++){
    auto w=bone.mWeights[j];if(w.mVertexId>=src.mNumVertices||!std::isfinite(w.mWeight)||w.mWeight<0)throw std::runtime_error("Invalid bone weight");
    sum[w.mVertexId]+=(transform*src.mVertices[w.mVertexId])*w.mWeight;weights[w.mVertexId]+=w.mWeight;
   }
  }
  for(unsigned v=0;v<src.mNumVertices;v++){
   auto p=weights[v]>1e-8f?sum[v]/weights[v]:model*src.mVertices[v];
   if(!std::isfinite(p.x)||!std::isfinite(p.y)||!std::isfinite(p.z))throw std::runtime_error("Invalid animated vertex");
   part.mesh.vertices[v]={float(p.x),float(p.y),float(p.z)};
  }
  result.push_back(std::move(part));
 }
 if(result.empty())throw std::runtime_error("Animation contains no triangle mesh instances");return result;
}
class AnimatedAsset{
 Assimp::Importer importer;const aiScene* scene=nullptr;
public:
 explicit AnimatedAsset(const std::string& path){
  scene=importer.ReadFile(path,aiProcess_Triangulate|aiProcess_ValidateDataStructure);
  if(!scene)throw std::runtime_error(importer.GetErrorString());
 }
 unsigned clipCount()const{return scene->mNumAnimations;}
 ImportedAsset sample(unsigned clip,double seconds,bool loop)const{return sampleAnimatedScene(*scene,clip,seconds,loop);}
};
}
