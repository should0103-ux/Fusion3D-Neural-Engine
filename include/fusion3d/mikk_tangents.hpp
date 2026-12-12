#pragma once
#include "fusion3d/scene_render.hpp"
#include <mikktspace.h>
#include <limits>
namespace fusion3d {
struct TangentFace {
 std::array<V3,3> position,normal,tangent{};
 std::array<std::array<float,2>,3> uv{};
 std::array<float,3> sign{};
};
inline void generateMikkTangents(std::vector<TangentFace>& faces){
 if(faces.empty())return;
 if(faces.size()>size_t(std::numeric_limits<int>::max()/3))throw std::invalid_argument("Tangent face budget");
 SMikkTSpaceInterface api{};
 auto data=[](const SMikkTSpaceContext* ctx)->std::vector<TangentFace>&{return *static_cast<std::vector<TangentFace>*>(ctx->m_pUserData);};
 (void)data;
 api.m_getNumFaces=[](const SMikkTSpaceContext* ctx){return int(static_cast<std::vector<TangentFace>*>(ctx->m_pUserData)->size());};
 api.m_getNumVerticesOfFace=[](const SMikkTSpaceContext*,int){return 3;};
 api.m_getPosition=[](const SMikkTSpaceContext* ctx,float out[],int face,int corner){auto v=(*static_cast<std::vector<TangentFace>*>(ctx->m_pUserData))[face].position[corner];out[0]=v.x;out[1]=v.y;out[2]=v.z;};
 api.m_getNormal=[](const SMikkTSpaceContext* ctx,float out[],int face,int corner){auto v=(*static_cast<std::vector<TangentFace>*>(ctx->m_pUserData))[face].normal[corner];out[0]=v.x;out[1]=v.y;out[2]=v.z;};
 api.m_getTexCoord=[](const SMikkTSpaceContext* ctx,float out[],int face,int corner){auto v=(*static_cast<std::vector<TangentFace>*>(ctx->m_pUserData))[face].uv[corner];out[0]=v[0];out[1]=v[1];};
 api.m_setTSpaceBasic=[](const SMikkTSpaceContext* ctx,const float v[],float sign,int face,int corner){auto& f=(*static_cast<std::vector<TangentFace>*>(ctx->m_pUserData))[face];f.tangent[corner]={v[0],v[1],v[2]};f.sign[corner]=sign;};
 SMikkTSpaceContext ctx{&api,&faces};
 if(!genTangSpaceDefault(&ctx))throw std::runtime_error("MikkTSpace tangent generation failed");
 for(auto& f:faces)for(int i=0;i<3;i++){
  auto t=f.tangent[i];
  if(!std::isfinite(t.x)||!std::isfinite(t.y)||!std::isfinite(t.z)||!std::isfinite(f.sign[i]))throw std::runtime_error("Invalid tangent result");
 }
}
}
