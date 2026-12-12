#pragma once
#include "fusion3d/pathtrace.hpp"
#include <map>
#include <set>
#include <tuple>
namespace fusion3d {
inline void validateMesh(const Mesh& m){
 if(m.vertices.empty()||m.faces.empty()||m.vertices.size()>1000000||m.faces.size()>2000000)throw std::invalid_argument("Mesh geometry budget");
 if(!m.uv.empty()&&m.uv.size()!=m.vertices.size())throw std::invalid_argument("Invalid UV count");
 for(auto v:m.vertices)if(!std::isfinite(dot(v,v))||std::max({std::abs(v.x),std::abs(v.y),std::abs(v.z)})>1e6f)throw std::invalid_argument("Invalid mesh vertex");
 for(auto uv:m.uv)if(!std::isfinite(uv[0])||!std::isfinite(uv[1]))throw std::invalid_argument("Invalid UV");
 for(auto f:m.faces)for(auto i:f)if(i>=m.vertices.size())throw std::invalid_argument("Invalid face index");
}
using MeshEdge=std::pair<size_t,size_t>;
inline MeshEdge edgeKey(size_t a,size_t b){return std::minmax(a,b);}
inline Mesh cleanMesh(const Mesh& input,float areaEpsilon=1e-10f,bool weldExact=true){
 validateMesh(input);
 if(!std::isfinite(areaEpsilon)||areaEpsilon<0||areaEpsilon>1)throw std::invalid_argument("Invalid area epsilon");
 Mesh m;bool uv=!input.uv.empty();
 std::vector<size_t> remap(input.vertices.size());
 std::map<std::tuple<float,float,float,float,float>,size_t> unique;
 for(size_t i=0;i<input.vertices.size();i++){
  auto p=input.vertices[i];auto tex=uv?input.uv[i]:std::array<float,2>{};
  auto key=std::make_tuple(p.x,p.y,p.z,tex[0],tex[1]);
  auto found=unique.find(key);
  if(weldExact&&found!=unique.end()){remap[i]=found->second;continue;}
  remap[i]=m.vertices.size();if(weldExact)unique.emplace(key,remap[i]);
  m.vertices.push_back(p);if(uv)m.uv.push_back(tex);
 }
 std::set<std::array<size_t,3>> seen;
 for(auto f:input.faces){
  for(auto& i:f)i=remap[i];
  if(f[0]==f[1]||f[1]==f[2]||f[0]==f[2])continue;
  auto n=cross(sub(m.vertices[f[1]],m.vertices[f[0]]),sub(m.vertices[f[2]],m.vertices[f[0]]));
  if(dot(n,n)<=4*areaEpsilon*areaEpsilon)continue;
  auto key=f;std::sort(key.begin(),key.end());if(!seen.insert(key).second)continue;
  m.faces.push_back(f);
 }
 if(m.faces.empty())throw std::invalid_argument("Cleanup removed every face");
 std::vector<bool> used(m.vertices.size());for(auto f:m.faces)for(auto i:f)used[i]=true;
 Mesh out;remap.resize(m.vertices.size());
 for(size_t i=0;i<m.vertices.size();i++)if(used[i]){remap[i]=out.vertices.size();out.vertices.push_back(m.vertices[i]);if(uv)out.uv.push_back(m.uv[i]);}
 for(auto f:m.faces){for(auto& i:f)i=remap[i];out.faces.push_back(f);}
 return out;
}
inline Mesh smoothMesh(Mesh m,int iterations,float strength,bool preserveBoundary=true){
 validateMesh(m);
 if(iterations<1||iterations>20||!std::isfinite(strength)||strength<0||strength>1)throw std::invalid_argument("Invalid smoothing");
 std::map<MeshEdge,unsigned> edges;
 std::vector<std::vector<size_t>> neighbors(m.vertices.size());
 for(auto f:m.faces)for(int j=0;j<3;j++)edges[edgeKey(f[j],f[(j+1)%3])]++;
 std::vector<bool> pinned(m.vertices.size());
 for(auto [e,count]:edges){auto [a,b]=e;if(a==b)continue;neighbors[a].push_back(b);neighbors[b].push_back(a);if(count!=2){pinned[a]=true;pinned[b]=true;}}
 for(int pass=0;pass<iterations;pass++){
  auto next=m.vertices;
  for(size_t i=0;i<m.vertices.size();i++){
   if(neighbors[i].empty()||(preserveBoundary&&pinned[i]))continue;
   V3 mean{};for(auto j:neighbors[i])mean=plus(mean,m.vertices[j]);
   mean=times(mean,1.f/neighbors[i].size());
   next[i]=plus(times(m.vertices[i],1-strength),times(mean,strength));
  }
  m.vertices.swap(next);
 }
 return m;
}
inline Mesh subdivideMesh(Mesh m,int levels){
 validateMesh(m);if(levels<1||levels>3)throw std::invalid_argument("Subdivision levels");
 for(int level=0;level<levels;level++){
  if(m.faces.size()>500000)throw std::invalid_argument("Subdivision face budget");
  auto old=std::move(m.faces);m.faces.clear();m.faces.reserve(old.size()*4);
  bool uv=!m.uv.empty();std::map<MeshEdge,size_t> midpoints;
  auto midpoint=[&](size_t a,size_t b){
   auto key=edgeKey(a,b);auto it=midpoints.find(key);if(it!=midpoints.end())return it->second;
   size_t i=m.vertices.size();if(i>=1000000)throw std::invalid_argument("Subdivision vertex budget");
   m.vertices.push_back(times(plus(m.vertices[a],m.vertices[b]),.5f));
   if(uv){auto x=m.uv[a],y=m.uv[b];m.uv.push_back({(x[0]+y[0])*.5f,(x[1]+y[1])*.5f});}
   midpoints.emplace(key,i);return i;
  };
  for(auto f:old){auto [a,b,c]=f;auto ab=midpoint(a,b),bc=midpoint(b,c),ca=midpoint(c,a);
   m.faces.push_back({a,ab,ca});m.faces.push_back({ab,b,bc});m.faces.push_back({ca,bc,c});m.faces.push_back({ab,bc,ca});
  }
 }
 return m;
}
}
