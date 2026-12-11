#pragma once
#include "fusion3d/scene_render.hpp"
#include <random>
namespace fusion3d {
inline V3 plus(V3 a,V3 b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
inline V3 times(V3 a,float b){return {a.x*b,a.y*b,a.z*b};}
inline V3 mul(V3 a,V3 b){return {a.x*b.x,a.y*b.y,a.z*b.z};}
inline V3 reflect(V3 d,V3 n){return sub(d,times(n,2*dot(d,n)));}
struct Ray{V3 origin,direction;};
struct Surface{V3 albedo{.8f,.8f,.8f};float metallic=0,roughness=.5f;};
struct Sphere{V3 center;float radius;Surface material;};
struct Triangle{V3 a,b,c;Surface material;};
struct RayHit{float t=1e30f;V3 normal{};Surface material{};};
struct PointLight{V3 position{-3,5,-4};V3 power{65,62,55};};
class RayWorld{
public:
 std::vector<Sphere> spheres;
 std::vector<Triangle> triangles;
 PointLight light;
 void addMesh(const Mesh& mesh,const Transform& transform,Surface material){
  for(auto f:mesh.faces)triangles.push_back({transformed(mesh.vertices.at(f[0]),transform),transformed(mesh.vertices.at(f[1]),transform),transformed(mesh.vertices.at(f[2]),transform),material});
 }
 bool hit(Ray r,RayHit& h)const{
  bool found=false;
  for(const auto& s:spheres){
   if(!(s.radius>0))continue;
   auto oc=sub(r.origin,s.center);float a=dot(r.direction,r.direction),b=dot(oc,r.direction),c=dot(oc,oc)-s.radius*s.radius,disc=b*b-a*c;
   if(disc<0||a<1e-12f)continue;
   float t=(-b-std::sqrt(disc))/a;if(t<.001f)t=(-b+std::sqrt(disc))/a;
   if(t<.001f||t>=h.t)continue;
   auto n=times(sub(plus(r.origin,times(r.direction,t)),s.center),1/s.radius);
   h={t,dot(n,r.direction)>0?times(n,-1):n,s.material};found=true;
  }
  for(const auto& q:triangles){
   auto e1=sub(q.b,q.a),e2=sub(q.c,q.a),p=cross(r.direction,e2);
   float det=dot(e1,p);if(std::abs(det)<1e-7f)continue;
   auto v=sub(r.origin,q.a);float u=dot(v,p)/det;if(u<0||u>1)continue;
   auto k=cross(v,e1);float b=dot(r.direction,k)/det;if(b<0||u+b>1)continue;
   float t=dot(e2,k)/det;if(t<.001f||t>=h.t)continue;
   auto n=unit(cross(e1,e2));h={t,dot(n,r.direction)>0?times(n,-1):n,q.material};found=true;
  }
  return found;
 }
};
inline float random01(std::mt19937& rng){return std::generate_canonical<float,24>(rng);}
inline V3 hemisphere(V3 n,std::mt19937& rng){
 float u=random01(rng),phi=6.2831853f*random01(rng),r=std::sqrt(u);
 auto x=unit(cross(std::abs(n.y)<.9f?V3{0,1,0}:V3{1,0,0},n)),y=cross(n,x);
 return plus(plus(times(x,r*std::cos(phi)),times(y,r*std::sin(phi))),times(n,std::sqrt(1-u)));
}
inline V3 sky(V3 d){float t=std::clamp(d.y*.5f+.5f,0.f,1.f);return plus(times({.28f,.30f,.34f},1-t),times({.55f,.72f,1.f},t));}
inline V3 trace(const RayWorld& world,Ray r,int depth,std::mt19937& rng){
 if(depth<=0)return {};
 RayHit h;if(!world.hit(r,h))return sky(r.direction);
 auto p=plus(r.origin,times(r.direction,h.t)),o=plus(p,times(h.normal,.002f));
 auto m=h.material;float metal=std::clamp(m.metallic,0.f,1.f),rough=std::clamp(m.roughness,0.f,1.f);
 auto delta=sub(world.light.position,p);float d2=dot(delta,delta);V3 direct{};
 if(d2>.0001f){
  float d=std::sqrt(d2);auto l=times(delta,1/d);RayHit shadow;shadow.t=d-.003f;
  if(dot(h.normal,l)>0&&!world.hit({o,l},shadow)){
   direct=times(mul(m.albedo,world.light.power),(1-metal)*dot(h.normal,l)/(3.14159265f*d2));
  }
 }
 V3 direction;
 if(random01(rng)<metal){
  auto mirror=reflect(r.direction,h.normal);direction=unit(plus(times(mirror,1-rough*rough),times(hemisphere(h.normal,rng),rough*rough)));
  if(dot(direction,h.normal)<=0)direction=mirror;
 }else direction=hemisphere(h.normal,rng);
 return plus(direct,mul(m.albedo,trace(world,{o,direction},depth-1,rng)));
}
inline std::vector<RGB> rayImage(const RayWorld& world,const CinematicCamera& camera,int w,int h,int samples){
 if(w<1||h<1||w>4096||h>4096||samples<1||samples>1024||!(camera.verticalFov>1&&camera.verticalFov<179))throw std::invalid_argument("Ray render settings");
 auto f=unit(sub(camera.target,camera.position)),right=unit(cross(camera.up,f)),up=cross(f,right);
 float scale=std::tan(camera.verticalFov*.00872664626f);
 std::vector<RGB> pixels(size_t(w)*h);std::mt19937 rng(1042);
 auto channel=[](float v){v=std::max(0.f,v);return static_cast<unsigned char>(255*std::pow(v/(1+v),1/2.2f)+.5f);};
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  V3 sum{};for(int s=0;s<samples;s++){
   float u=(2*(x+random01(rng))/w-1)*scale*w/h,v=(1-2*(y+random01(rng))/h)*scale;
   auto d=unit(plus(f,plus(times(right,u),times(up,v))));
   sum=plus(sum,trace(world,{camera.position,d},5,rng));
  }
  sum=times(sum,1.f/samples);pixels[size_t(y)*w+x]={channel(sum.x),channel(sum.y),channel(sum.z)};
 }
 return pixels;
}
inline void saveRayImage(const std::string& path,int w,int h,const std::vector<RGB>& pixels){
 if(pixels.size()!=size_t(w)*h)throw std::invalid_argument("Pixel count");
 std::ofstream f(path,std::ios::binary);f<<"P6\n"<<w<<" "<<h<<"\n255\n";
 for(auto c:pixels){f.put(char(c.r));f.put(char(c.g));f.put(char(c.b));}if(!f)throw std::runtime_error("Ray image write failed");
}
}
