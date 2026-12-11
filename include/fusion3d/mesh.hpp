#pragma once
#include "fusion3d/solid.hpp"
#include <sstream>
#include <string>
namespace fusion3d {
struct Mesh {std::vector<V3> vertices;std::vector<std::array<size_t,3>> faces;std::vector<std::array<float,2>> uv;};
inline Mesh loadObj(std::istream& input){
 Mesh m;std::string line;
 while(std::getline(input,line)){
  std::istringstream s(line);std::string kind;s>>kind;
  if(kind=="v"){V3 v;if(!(s>>v.x>>v.y>>v.z)||!std::isfinite(v.x)||!std::isfinite(v.y)||!std::isfinite(v.z))throw std::runtime_error("Invalid vertex");m.vertices.push_back(v);}
  if(kind=="f"){std::vector<size_t> ids;std::string tok;
   while(s>>tok){if(tok[0]=='#')break;auto n=std::stoll(tok.substr(0,tok.find('/')));auto i=n>0?n-1:static_cast<long long>(m.vertices.size())+n;if(n==0||i<0||static_cast<size_t>(i)>=m.vertices.size())throw std::runtime_error("Invalid face index");ids.push_back(static_cast<size_t>(i));}
   if(ids.size()<3)throw std::runtime_error("Invalid face");for(size_t j=1;j+1<ids.size();++j)m.faces.push_back({ids[0],ids[j],ids[j+1]});
  }
 }
 if(m.vertices.empty()||m.faces.empty())throw std::runtime_error("Empty mesh");return m;
}
struct Material {RGB color{100,185,240};};
inline void drawMesh(Solid& img,const Mesh& m,Material mat,float yaw,int w,int h){
 float co=std::cos(yaw),si=std::sin(yaw);std::vector<ScreenVertex> p;
 for(auto v:m.vertices){float x=co*v.x+si*v.z,z=5+co*v.z-si*v.x;if(z<=.1f)throw std::runtime_error("Mesh crosses near plane");p.push_back({w*.5f+h*.8f*x/z,h*.5f-h*.8f*v.y/z,z});}
 for(auto f:m.faces)img.triangle(p.at(f[0]),p.at(f[1]),p.at(f[2]),mat.color);
}
}
