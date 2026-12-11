#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <vector>
#include <limits>
#include <fstream>
#include <stdexcept>
namespace fusion3d {
struct V3 {float x,y,z;};
struct RGB {unsigned char r,g,b;};
struct ScreenVertex {float x,y,z;};
class Solid {
 int w,h;
 std::vector<RGB> pixels;
 std::vector<float> depth;
 static float edge(ScreenVertex a,ScreenVertex b,float x,float y){return (b.x-a.x)*(y-a.y)-(b.y-a.y)*(x-a.x);}
public:
 Solid(int width,int height):w(width),h(height){
  if(w<1||h<1||w>4096||h>4096)throw std::invalid_argument("Image size");
  pixels.assign(w*h,{25,30,42});depth.assign(w*h,std::numeric_limits<float>::infinity());
 }
 RGB at(int x,int y)const{return pixels.at(y*w+x);}
 template<class Shader> void shadeTriangle(ScreenVertex a,ScreenVertex b,ScreenVertex c,Shader shade){
  float area=edge(a,b,c.x,c.y);
  if(!std::isfinite(area)||std::abs(area)<1e-6f||a.z<=0||b.z<=0||c.z<=0)return;
  int x0=int(std::clamp(std::floor(std::min({a.x,b.x,c.x})),0.f,float(w-1)));
  int x1=int(std::clamp(std::ceil(std::max({a.x,b.x,c.x})),0.f,float(w-1)));
  int y0=int(std::clamp(std::floor(std::min({a.y,b.y,c.y})),0.f,float(h-1)));
  int y1=int(std::clamp(std::ceil(std::max({a.y,b.y,c.y})),0.f,float(h-1)));
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
   float u=edge(b,c,x+.5f,y+.5f)/area,v=edge(c,a,x+.5f,y+.5f)/area,t=1-u-v;
   if(u<0||v<0||t<0)continue;
   float z=1/(u/a.z+v/b.z+t/c.z); auto i=y*w+x;
   if(z<depth[i]){depth[i]=z;pixels[i]=shade(u*z/a.z,v*z/b.z,t*z/c.z);}
  }
 }
 void triangle(ScreenVertex a,ScreenVertex b,ScreenVertex c,RGB color){shadeTriangle(a,b,c,[color](float,float,float){return color;});}
 void cube(float yaw,RGB base){
  std::array<V3,8> v{};std::array<ScreenVertex,8> p{};
  float co=std::cos(yaw),si=std::sin(yaw),f=h*.8f;
  for(int i=0;i<8;i++){
   float x=i&1?1:-1,y=i&2?1:-1,z=i&4?1:-1;
   float a=co*x+si*z,b=co*z-si*x;
   v[i]={a,y,b};p[i]={w*.5f+f*a/(5+b),h*.5f-f*y/(5+b),5+b};
  }
  constexpr int faces[6][4]={{0,2,3,1},{4,5,7,6},{0,4,6,2},{1,3,7,5},{0,1,5,4},{2,6,7,3}};
  for(auto& q:faces){
   auto a=v[q[0]],b=v[q[1]],c=v[q[2]];
   V3 u{b.x-a.x,b.y-a.y,b.z-a.z},t{c.x-a.x,c.y-a.y,c.z-a.z};
   V3 n{u.y*t.z-u.z*t.y,u.z*t.x-u.x*t.z,u.x*t.y-u.y*t.x};
   float l=.22f+.78f*std::max(0.f,(n.x*.3f+n.y*.8f-n.z*.5196f)/4);
   RGB col{static_cast<unsigned char>(base.r*l),static_cast<unsigned char>(base.g*l),static_cast<unsigned char>(base.b*l)};
   triangle(p[q[0]],p[q[1]],p[q[2]],col);triangle(p[q[0]],p[q[2]],p[q[3]],col);
  }
 }
 void save(const char* path)const{
  std::ofstream f(path,std::ios::binary);f<<"P6\n"<<w<<" "<<h<<"\n255\n";
  for(auto c:pixels){f.put(char(c.r));f.put(char(c.g));f.put(char(c.b));}
  if(!f)throw std::runtime_error("Image write failed");
 }
};
}
