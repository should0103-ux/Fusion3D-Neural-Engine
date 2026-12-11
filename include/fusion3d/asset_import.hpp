#pragma once
#include "fusion3d/mesh.hpp"
#include <assimp/Importer.hpp>
#include <assimp/scene.h>
#include <assimp/postprocess.h>
#include <assimp/material.h>
#include <string>
namespace fusion3d {
struct ImportedPart {std::string name;Mesh mesh;Material material;};
using ImportedAsset=std::vector<ImportedPart>;
inline ImportedAsset convertAsset(const aiScene* scene){
 if(!scene||!scene->HasMeshes())throw std::runtime_error("Asset has no meshes");
 ImportedAsset out;
 for(unsigned i=0;i<scene->mNumMeshes;++i){
  const auto& source=*scene->mMeshes[i];ImportedPart p;p.name=source.mName.C_Str();
  for(unsigned v=0;v<source.mNumVertices;++v){auto q=source.mVertices[v];if(!std::isfinite(q.x)||!std::isfinite(q.y)||!std::isfinite(q.z))throw std::runtime_error("Nonfinite vertex");p.mesh.vertices.push_back({float(q.x),float(q.y),float(q.z)});}
  if(source.HasTextureCoords(0))for(unsigned v=0;v<source.mNumVertices;++v){auto uv=source.mTextureCoords[0][v];p.mesh.uv.push_back({float(uv.x),float(uv.y)});}
  for(unsigned f=0;f<source.mNumFaces;++f){const auto& face=source.mFaces[f];if(face.mNumIndices!=3)continue;for(unsigned j=0;j<3;++j)if(face.mIndices[j]>=source.mNumVertices)throw std::runtime_error("Invalid face index");p.mesh.faces.push_back({face.mIndices[0],face.mIndices[1],face.mIndices[2]});}
  if(p.mesh.faces.empty())continue;
  aiColor4D color;
  if(source.mMaterialIndex<scene->mNumMaterials){
   auto* mat=scene->mMaterials[source.mMaterialIndex];
   if(aiGetMaterialColor(mat,AI_MATKEY_BASE_COLOR,&color)==AI_SUCCESS||aiGetMaterialColor(mat,AI_MATKEY_COLOR_DIFFUSE,&color)==AI_SUCCESS){
    auto channel=[](float x){return static_cast<unsigned char>(255*std::clamp(std::isfinite(x)?x:0.f,0.f,1.f));};
    p.material.color={channel(color.r),channel(color.g),channel(color.b)};
   }
  }
  out.push_back(std::move(p));
 }
 if(out.empty())throw std::runtime_error("Asset has no triangles");return out;
}
inline constexpr unsigned assetFlags=aiProcess_Triangulate|aiProcess_PreTransformVertices|aiProcess_ValidateDataStructure;
inline ImportedAsset importAsset(const std::string& path){
 Assimp::Importer importer;auto* scene=importer.ReadFile(path,assetFlags);
 if(!scene)throw std::runtime_error(importer.GetErrorString());return convertAsset(scene);
}
inline ImportedAsset importAssetMemory(const std::string& bytes,const char* hint){
 Assimp::Importer importer;auto* scene=importer.ReadFileFromMemory(bytes.data(),bytes.size(),assetFlags,hint);
 if(!scene)throw std::runtime_error(importer.GetErrorString());return convertAsset(scene);
}
}
