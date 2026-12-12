#pragma once
#include "fusion3d/mesh.hpp"
#include "fusion3d/camera.hpp"
#include <png.h>
#include <map>
namespace fusion3d {
struct Silhouette {
 int width=0,height=0;
 std::vector<unsigned char> mask;
 V3 center{},right{1,0,0},up{0,1,0};
 float spanX=2,spanY=2;
 bool contains(V3 p)const{
  auto q=sub(p,center);
  float u=dot(q,right)/spanX+.5f,v=.5f-dot(q,up)/spanY;
  if(u<0||u>=1||v<0||v>=1)return false;
  return mask[size_t(int(v*height))*width+int(u*width)]!=0;
 }
 void validate()const{
  if(width<1||height<1||width>4096||height>4096||mask.size()!=size_t(width)*height||
    !std::isfinite(spanX)||!std::isfinite(spanY)||spanX<=0||spanY<=0||
    !std::isfinite(dot(center,center))||!std::isfinite(dot(right,right))||!std::isfinite(dot(up,up))||
    std::abs(dot(right,right)-1)>1e-4f||std::abs(dot(up,up)-1)>1e-4f||std::abs(dot(right,up))>1e-4f)
   throw std::invalid_argument("Invalid calibrated silhouette");
 }
 static Silhouette load(const std::string& path,int threshold=128){
  if(threshold<1||threshold>255)throw std::invalid_argument("Mask threshold");
  png_image image{};image.version=PNG_IMAGE_VERSION;
  if(!png_image_begin_read_from_file(&image,path.c_str()))throw std::runtime_error("Cannot open mask PNG");
  struct Guard{png_image* p;~Guard(){png_image_free(p);}} guard{&image};
  if(image.width<1||image.height<1||image.width>4096||image.height>4096)throw std::invalid_argument("Mask dimensions");
  image.format=PNG_FORMAT_RGBA;
  std::vector<unsigned char> pixels(PNG_IMAGE_SIZE(image));
  if(!png_image_finish_read(&image,nullptr,pixels.data(),0,nullptr))throw std::runtime_error("Cannot decode mask PNG");
  Silhouette out;out.width=int(image.width);out.height=int(image.height);out.mask.reserve(size_t(out.width)*out.height);
  for(size_t i=0;i<pixels.size();i+=4){
   int luma=(54*int(pixels[i])+183*int(pixels[i+1])+19*int(pixels[i+2]))/256;
   out.mask.push_back(pixels[i+3]>=threshold&&luma>=threshold?1:0);
  }
  return out;
 }
};
inline Mesh visualHull(const std::vector<Silhouette>& views,V3 lo,V3 hi,int resolution){
 if(views.size()<2||views.size()>16||resolution<4||resolution>96)throw std::invalid_argument("Visual hull view or resolution limit");
 for(const auto& view:views)view.validate();
 auto extent=sub(hi,lo);
 if(!std::isfinite(dot(lo,lo))||!std::isfinite(dot(hi,hi))||!std::isfinite(dot(extent,extent))||extent.x<=0||extent.y<=0||extent.z<=0)throw std::invalid_argument("Invalid reconstruction bounds");
 bool distinct=false;auto n=cross(views[0].right,views[0].up);
 for(const auto& v:views)if(std::abs(dot(n,cross(v.right,v.up)))<.99f)distinct=true;
 if(!distinct)throw std::invalid_argument("At least two distinct view directions required");
 const int N=resolution;
 auto index=[&](int x,int y,int z){return (size_t(z)*N+y)*N+x;};
 auto position=[&](float x,float y,float z){return V3{lo.x+extent.x*x/N,lo.y+extent.y*y/N,lo.z+extent.z*z/N};};
 std::vector<unsigned char> occupied(size_t(N)*N*N);
 for(int z=0;z<N;z++)for(int y=0;y<N;y++)for(int x=0;x<N;x++){
  auto p=position(x+.5f,y+.5f,z+.5f);
  occupied[index(x,y,z)]=std::all_of(views.begin(),views.end(),[&](const auto& v){return v.contains(p);});
 }
 auto solid=[&](int x,int y,int z){return x>=0&&y>=0&&z>=0&&x<N&&y<N&&z<N&&occupied[index(x,y,z)];};
 Mesh mesh;
 std::map<std::array<int,3>,size_t> vertices;
 auto vertex=[&](int x,int y,int z){
  std::array<int,3> key{x,y,z};auto it=vertices.find(key);if(it!=vertices.end())return it->second;
  size_t i=mesh.vertices.size();vertices.emplace(key,i);mesh.vertices.push_back(position(x,y,z));return i;
 };
 // Counterclockwise when viewed from outside each occupied cell.
 const int directions[6][3]={{-1,0,0},{1,0,0},{0,-1,0},{0,1,0},{0,0,-1},{0,0,1}};
 const int corners[6][4][3]={
  {{0,0,0},{0,0,1},{0,1,1},{0,1,0}},
  {{1,0,0},{1,1,0},{1,1,1},{1,0,1}},
  {{0,0,0},{1,0,0},{1,0,1},{0,0,1}},
  {{0,1,0},{0,1,1},{1,1,1},{1,1,0}},
  {{0,0,0},{0,1,0},{1,1,0},{1,0,0}},
  {{0,0,1},{1,0,1},{1,1,1},{0,1,1}}};
 for(int z=0;z<N;z++)for(int y=0;y<N;y++)for(int x=0;x<N;x++)if(solid(x,y,z)){
  for(int k=0;k<6;k++){
   auto d=directions[k];if(solid(x+d[0],y+d[1],z+d[2]))continue;
   size_t ids[4];for(int j=0;j<4;j++){auto c=corners[k][j];ids[j]=vertex(x+c[0],y+c[1],z+c[2]);}
   mesh.faces.push_back({ids[0],ids[1],ids[2]});mesh.faces.push_back({ids[0],ids[2],ids[3]});
   if(mesh.faces.size()>2000000)throw std::runtime_error("Reconstruction surface budget exceeded");
  }
 }
 if(mesh.faces.empty())throw std::runtime_error("No geometry matches all silhouettes");
 return mesh;
}
}
