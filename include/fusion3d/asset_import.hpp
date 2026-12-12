#pragma once
#include "fusion3d/mesh.hpp"
#include <assimp/Importer.hpp>
#include <assimp/scene.h>
#include <assimp/postprocess.h>
#include <assimp/material.h>
#include <assimp/GltfMaterial.h>
#include <string>
#include <optional>
#include <cstring>
namespace fusion3d {
struct EmbeddedPNG{std::string name;std::vector<unsigned char> bytes;};
struct ImportedPart {std::string name;Mesh mesh;Material material;std::optional<V3> baseColor,emission;std::optional<float> metallic,roughness;std::string embeddedColorName;std::vector<unsigned char> embeddedColorPNG;EmbeddedPNG packedMetalRough,normalPNG;std::optional<float> normalStrength;};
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
    auto linear=[](float x){return std::clamp(std::isfinite(x)?x:0.f,0.f,1.f);};
    p.baseColor=V3{linear(color.r),linear(color.g),linear(color.b)};
   }
   // Only self-contained compressed PNG images with UV0.
   auto readEmbedded=[&](aiTextureType type){
    EmbeddedPNG result;aiString name;unsigned uv=0;aiTextureMapping mapping=aiTextureMapping_UV;
    if(mat->GetTexture(type,0,&name,&mapping,&uv)!=AI_SUCCESS||mapping!=aiTextureMapping_UV||uv!=0||!source.HasTextureCoords(0))return result;
    const auto* image=scene->GetEmbeddedTexture(name.C_Str());
    if(image&&image->mHeight==0&&image->mWidth>=8&&image->mWidth<=16*1024*1024&&image->pcData){
     const auto* bytes=reinterpret_cast<const unsigned char*>(image->pcData);
     const unsigned char pngSignature[8]={137,80,78,71,13,10,26,10};
     if(std::memcmp(bytes,pngSignature,8)==0){result.name=name.C_Str();result.bytes.assign(bytes,bytes+image->mWidth);}
    }
    return result;
   };
   auto colorImage=readEmbedded(aiTextureType_BASE_COLOR);
   if(colorImage.bytes.empty())colorImage=readEmbedded(aiTextureType_DIFFUSE);
   p.embeddedColorName=std::move(colorImage.name);p.embeddedColorPNG=std::move(colorImage.bytes);
   // Assimp glTF importer exposes the combined map as METALNESS and DIFFUSE_ROUGHNESS.
   // Require matching texture identities to avoid treating unrelated scalar maps as packed RGB.
   aiString metalName,roughName;unsigned metalUV=0,roughUV=0;
   if(mat->GetTexture(aiTextureType_METALNESS,0,&metalName,nullptr,&metalUV)==AI_SUCCESS&&
      mat->GetTexture(aiTextureType_DIFFUSE_ROUGHNESS,0,&roughName,nullptr,&roughUV)==AI_SUCCESS&&
      metalName==roughName&&metalUV==0&&roughUV==0){
    p.packedMetalRough=readEmbedded(aiTextureType_METALNESS);
   }
   p.normalPNG=readEmbedded(aiTextureType_NORMALS);
   ai_real normalScale;
   if(!p.normalPNG.bytes.empty()&&mat->Get(AI_MATKEY_GLTF_TEXTURE_SCALE(aiTextureType_NORMALS,0),normalScale)==AI_SUCCESS&&std::isfinite(normalScale))
    p.normalStrength=std::clamp(float(normalScale),0.f,4.f);
   ai_real factor;
   if(mat->Get(AI_MATKEY_METALLIC_FACTOR,factor)==AI_SUCCESS&&std::isfinite(factor))p.metallic=std::clamp(float(factor),0.f,1.f);
   if(mat->Get(AI_MATKEY_ROUGHNESS_FACTOR,factor)==AI_SUCCESS&&std::isfinite(factor))p.roughness=std::clamp(float(factor),0.f,1.f);
   if(aiGetMaterialColor(mat,AI_MATKEY_COLOR_EMISSIVE,&color)==AI_SUCCESS&&std::isfinite(color.r)&&std::isfinite(color.g)&&std::isfinite(color.b))
    p.emission=V3{std::max(0.f,float(color.r)),std::max(0.f,float(color.g)),std::max(0.f,float(color.b))};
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
