#pragma once
#include "fusion3d/scene_render.hpp"
#include <random>
#include <numeric>
#include <thread>
#include <atomic>
#include <memory>
#include "fusion3d/texture.hpp"
#ifdef FUSION_USE_MIKKTSPACE
#include "fusion3d/mikk_tangents.hpp"
#endif
#ifdef FUSION_USE_EMBREE
#include "fusion3d/embree_accel.hpp"
#endif
namespace fusion3d {
inline V3 plus(V3 a,V3 b){return {a.x+b.x,a.y+b.y,a.z+b.z};}
inline V3 times(V3 a,float b){return {a.x*b,a.y*b,a.z*b};}
inline V3 mul(V3 a,V3 b){return {a.x*b.x,a.y*b.y,a.z*b.z};}
inline V3 reflect(V3 d,V3 n){return sub(d,times(n,2*dot(d,n)));}
struct Ray{V3 origin,direction;};
struct Surface{V3 albedo{.8f,.8f,.8f};float metallic=0,roughness=.5f;std::shared_ptr<const Texture> colorMap,roughnessMap,metallicMap,normalMap;float normalStrength=1;V3 emission{};float transmission=0,ior=1.5f;bool smooth=false;float subsurface=0;V3 scatterColor{1,.45f,.25f};float scatterDistance=.08f;size_t objectId=0;};
struct Sphere{V3 center;float radius;Surface material;};
struct Triangle{V3 a,b,c;Surface material;std::array<std::array<float,2>,3> uv{};std::array<V3,3> normals{};bool smooth=false;std::array<V3,3> tangents{};std::array<float,3> tangentSigns{};bool hasTangents=false;};
struct RayHit{float t=1e30f;V3 normal{};Surface material{};V3 geometricNormal{};bool frontFace=true;};
struct PointLight{V3 position{-3,5,-4};V3 power{65,62,55};float radius=0;};
inline float srgbLinear(unsigned char b){float v=b/255.f;return v<=.04045f?v/12.92f:std::pow((v+.055f)/1.055f,2.4f);}
inline Surface sampleSurface(Surface s,float u,float v){
 if(s.colorMap){auto c=s.colorMap->sample(u,v);s.albedo=mul(s.albedo,{srgbLinear(c.r),srgbLinear(c.g),srgbLinear(c.b)});}
 if(s.roughnessMap)s.roughness*=s.roughnessMap->sample(u,v).r/255.f;
 if(s.metallicMap)s.metallic*=s.metallicMap->sample(u,v).r/255.f;
 return s;
}
inline V3 mappedNormal(const Surface& s,float u,float v,V3 n,V3 tangent,V3 bitangent){
 if(!s.normalMap||s.normalStrength==0)return n;
 auto t=sub(tangent,times(n,dot(tangent,n)));
 if(dot(t,t)<1e-12f)return n;
 t=unit(t);auto b=cross(n,t);if(dot(b,bitangent)<0)b=times(b,-1);
 auto c=s.normalMap->sample(u,v);
 float x=(2*c.r/255.f-1)*s.normalStrength,y=(2*c.g/255.f-1)*s.normalStrength,z=std::max(.001f,2*c.b/255.f-1);
 auto normal=plus(plus(times(t,x),times(b,y)),times(n,z));
 return unit(normal);
}
class RayWorld{
 struct Bounds {
  V3 lo{1e30f,1e30f,1e30f},hi{-1e30f,-1e30f,-1e30f};
  void expand(V3 v){lo={std::min(lo.x,v.x),std::min(lo.y,v.y),std::min(lo.z,v.z)};hi={std::max(hi.x,v.x),std::max(hi.y,v.y),std::max(hi.z,v.z)};}
  bool intersects(Ray r,float maxT)const{
   float nearT=.001f,farT=maxT;
   const float o[]={r.origin.x,r.origin.y,r.origin.z},d[]={r.direction.x,r.direction.y,r.direction.z},a[]={lo.x,lo.y,lo.z},b[]={hi.x,hi.y,hi.z};
   for(int k=0;k<3;k++){
    if(std::abs(d[k])<1e-12f){if(o[k]<a[k]||o[k]>b[k])return false;continue;}
    float x=(a[k]-o[k])/d[k],y=(b[k]-o[k])/d[k];if(x>y)std::swap(x,y);
    nearT=std::max(nearT,x);farT=std::min(farT,y);if(nearT>farT)return false;
   }
   return true;
  }
 };
 struct Node{Bounds bounds;size_t start=0,count=0;int left=-1,right=-1;};
 std::vector<Node> nodes;
 std::vector<size_t> order;
 size_t builtCount=0;
#ifdef FUSION_USE_EMBREE
 std::shared_ptr<const EmbreeAcceleration> embree;
#endif
 static float centroid(const Triangle& q,int axis){
  if(axis==0)return (q.a.x+q.b.x+q.c.x)/3;
  if(axis==1)return (q.a.y+q.b.y+q.c.y)/3;
  return (q.a.z+q.b.z+q.c.z)/3;
 }
 int buildNode(size_t start,size_t end){
  Node n;n.start=start;n.count=end-start;
  for(size_t i=start;i<end;i++){auto& q=triangles[order[i]];n.bounds.expand(q.a);n.bounds.expand(q.b);n.bounds.expand(q.c);}
  int idx=int(nodes.size());nodes.push_back(n);
  if(end-start<=4)return idx;
  auto d=sub(n.bounds.hi,n.bounds.lo);int axis=d.x>d.y?(d.x>d.z?0:2):(d.y>d.z?1:2);
  auto mid=start+(end-start)/2;
  std::nth_element(order.begin()+start,order.begin()+mid,order.begin()+end,[&](size_t a,size_t b){return centroid(triangles[a],axis)<centroid(triangles[b],axis);});
  int left=buildNode(start,mid),right=buildNode(mid,end);
  nodes[idx].left=left;nodes[idx].right=right;nodes[idx].count=0;return idx;
 }
 static bool triangleHit(const Triangle& q,Ray r,RayHit& h){
   auto e1=sub(q.b,q.a),e2=sub(q.c,q.a),p=cross(r.direction,e2);
   float det=dot(e1,p);if(std::abs(det)<1e-7f)return false;
   auto v=sub(r.origin,q.a);float u=dot(v,p)/det;if(u<0||u>1)return false;
   auto k=cross(v,e1);float b=dot(r.direction,k)/det;if(b<0||u+b>1)return false;
   float t=dot(e2,k)/det;if(t<.001f||t>=h.t)return false;
   return shadeTriangle(q,r,h,t,u,b);
 }
 static bool shadeTriangle(const Triangle& q,Ray r,RayHit& h,float t,float u,float b){
   auto e1=sub(q.b,q.a),e2=sub(q.c,q.a);
   auto raw=cross(e1,e2);if(dot(raw,raw)<1e-12f)return false;
   auto n=unit(raw);float w=1-u-b;
   float tu=w*q.uv[0][0]+u*q.uv[1][0]+b*q.uv[2][0],tv=w*q.uv[0][1]+u*q.uv[1][1]+b*q.uv[2][1];
   auto surface=sampleSurface(q.material,tu,tv);auto shading=n;
   if(q.smooth){auto a=plus(plus(times(q.normals[0],w),times(q.normals[1],u)),times(q.normals[2],b));if(dot(a,a)>1e-10f){shading=unit(a);if(dot(shading,n)<0)shading=times(shading,-1);}}
   if(surface.normalMap){
    float du1=q.uv[1][0]-q.uv[0][0],dv1=q.uv[1][1]-q.uv[0][1],du2=q.uv[2][0]-q.uv[0][0],dv2=q.uv[2][1]-q.uv[0][1],uvDet=du1*dv2-du2*dv1;
    if(q.hasTangents){
     auto tangent=plus(plus(times(q.tangents[0],w),times(q.tangents[1],u)),times(q.tangents[2],b));
     float sign=w*q.tangentSigns[0]+u*q.tangentSigns[1]+b*q.tangentSigns[2];
     shading=mappedNormal(surface,tu,tv,shading,tangent,times(cross(shading,tangent),sign<0?-1.f:1.f));
    }else if(std::abs(uvDet)>1e-8f)shading=mappedNormal(surface,tu,tv,shading,times(sub(times(e1,dv2),times(e2,dv1)),1/uvDet),times(sub(times(e2,du1),times(e1,du2)),1/uvDet));
   }
   bool front=dot(n,r.direction)<0;
   if(!front){n=times(n,-1);shading=times(shading,-1);}
   if(dot(shading,r.direction)>=0)shading=n;
   h={t,shading,std::move(surface),n,front};return true;
 }
 bool traverse(int i,Ray r,RayHit& h)const{
  const auto& n=nodes[i];if(!n.bounds.intersects(r,h.t))return false;
  bool found=false;
  if(n.count){for(size_t j=n.start;j<n.start+n.count;j++)found=triangleHit(triangles[order[j]],r,h)||found;}
  else{found=traverse(n.left,r,h);found=traverse(n.right,r,h)||found;}
  return found;
 }
public:
 // Rebuild after editing triangle positions; rayImage rebuilds on its private copy.
 bool preferEmbree=true;
 bool usingEmbree()const{
#ifdef FUSION_USE_EMBREE
  return bool(embree);
#else
  return false;
#endif
 }
 void buildAcceleration(){
  nodes.clear();order.clear();builtCount=triangles.size();
#ifdef FUSION_USE_EMBREE
  embree.reset();
  if(preferEmbree&&!triangles.empty()){embree=std::make_shared<EmbreeAcceleration>(triangles);return;}
#endif
  order.resize(triangles.size());std::iota(order.begin(),order.end(),size_t(0));if(!order.empty())buildNode(0,order.size());
 }

 std::vector<Sphere> spheres;
 std::vector<Triangle> triangles;
 PointLight light;
 std::vector<PointLight> additionalLights;
 V3 environmentHorizon{.28f,.30f,.34f},environmentZenith{.55f,.72f,1.f};
 float environmentStrength=1.f,environmentRotation=0.f;
 std::shared_ptr<const Texture> environmentMap;
 V3 environment(V3 direction)const{
  if(environmentMap){float u=.5f+std::atan2(direction.z,direction.x)/6.2831853f+environmentRotation/6.2831853f;
   float v=.5f+std::asin(std::clamp(direction.y,-1.f,1.f))/3.14159265f;
   auto c=environmentMap->sample(u,std::clamp(v,.000001f,.999999f));return times({srgbLinear(c.r),srgbLinear(c.g),srgbLinear(c.b)},environmentStrength);
  }
  float t=std::clamp(direction.y*.5f+.5f,0.f,1.f);
  return times(plus(times(environmentHorizon,1-t),times(environmentZenith,t)),environmentStrength);
 }
 void addMesh(const Mesh& mesh,const Transform& transform,Surface material){
  bool textured=material.colorMap||material.roughnessMap||material.metallicMap||material.normalMap;
  if(textured&&mesh.uv.size()!=mesh.vertices.size())throw std::invalid_argument("Texture requires UVs");
  if(textured)for(auto uv:mesh.uv)if(!std::isfinite(uv[0])||!std::isfinite(uv[1])||std::abs(uv[0])>1e6f||std::abs(uv[1])>1e6f)throw std::invalid_argument("Invalid texture UV");
  std::vector<V3> world,normals;
  world.reserve(mesh.vertices.size());
  for(auto v:mesh.vertices)world.push_back(transformed(v,transform));
  if(material.smooth){
   normals.resize(world.size());
   for(auto f:mesh.faces){auto n=cross(sub(world.at(f[1]),world.at(f[0])),sub(world.at(f[2]),world.at(f[0])));for(auto i:f)normals[i]=plus(normals[i],n);}
   for(auto& n:normals)if(dot(n,n)>1e-12f)n=unit(n);
  }
  const size_t first=triangles.size();
  for(auto f:mesh.faces){
   Triangle q{world.at(f[0]),world.at(f[1]),world.at(f[2]),material};
   q.smooth=material.smooth;if(q.smooth)for(int i=0;i<3;i++)q.normals[i]=normals.at(f[i]);
   if(mesh.uv.size()==mesh.vertices.size())for(int i=0;i<3;i++)q.uv[i]=mesh.uv.at(f[i]);
   triangles.push_back(std::move(q));
  }
#ifdef FUSION_USE_MIKKTSPACE
  if(material.normalMap){
   std::vector<TangentFace> faces;std::vector<size_t> indices;
   for(size_t i=first;i<triangles.size();i++){
    auto& q=triangles[i];auto n=cross(sub(q.b,q.a),sub(q.c,q.a));if(dot(n,n)<1e-12f)continue;n=unit(n);
    TangentFace f;f.position={q.a,q.b,q.c};f.uv=q.uv;
    for(int j=0;j<3;j++)f.normal[j]=q.smooth&&dot(q.normals[j],q.normals[j])>1e-10f?q.normals[j]:n;
    faces.push_back(f);indices.push_back(i);
   }
   generateMikkTangents(faces);
   for(size_t i=0;i<faces.size();i++){auto& q=triangles[indices[i]];q.tangents=faces[i].tangent;q.tangentSigns=faces[i].sign;q.hasTangents=true;}
  }
#endif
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
   float u=.5f+std::atan2(n.z,n.x)/6.2831853f,v=.5f+std::asin(std::clamp(n.y,-1.f,1.f))/3.14159265f;
   auto material=sampleSurface(s.material,u,v);auto tangent=V3{-n.z,0,n.x};
   auto shading=mappedNormal(material,u,v,n,tangent,cross(tangent,n));
   bool front=dot(n,r.direction)<0;
   if(!front){n=times(n,-1);shading=times(shading,-1);}
   if(dot(shading,r.direction)>=0)shading=n;
   h={t,shading,std::move(material),n,front};found=true;
  }
#ifdef FUSION_USE_EMBREE
  if(embree&&builtCount==triangles.size()){
   EmbreeAcceleration::Intersection intersection;
   if(embree->intersect(r.origin,r.direction,h.t,intersection)){
    if(shadeTriangle(triangles.at(intersection.primitive),r,h,intersection.t,intersection.u,intersection.v))return true;
    for(const auto& q:triangles)found=triangleHit(q,r,h)||found;
   }
   return found;
  }
#endif
  if(!nodes.empty()&&builtCount==triangles.size())found=traverse(0,r,h)||found;
  else for(const auto& q:triangles)found=triangleHit(q,r,h)||found;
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
inline bool refractDielectric(V3 direction,V3 normal,float eta,V3& result){
 float c=std::clamp(-dot(direction,normal),0.f,1.f),k=1-eta*eta*(1-c*c);
 if(k<0)return false;
 result=unit(plus(times(direction,eta),times(normal,eta*c-std::sqrt(k))));return true;
}
inline float dielectricFresnel(float cosine,float eta){
 cosine=std::clamp(cosine,0.f,1.f);float sin2=eta*eta*(1-cosine*cosine);
 if(sin2>=1)return 1;
 float ct=std::sqrt(1-sin2),rs=(eta*cosine-ct)/(eta*cosine+ct),rp=(cosine-eta*ct)/(cosine+eta*ct);
 return .5f*(rs*rs+rp*rp);
}
inline V3 trace(const RayWorld& world,Ray r,int depth,std::mt19937& rng){
 if(depth<=0)return {};
 RayHit h;if(!world.hit(r,h))return world.environment(r.direction);
 auto p=plus(r.origin,times(r.direction,h.t)),o=plus(p,times(h.geometricNormal,.002f));
 auto m=h.material;float metal=std::clamp(m.metallic,0.f,1.f),rough=std::clamp(m.roughness,0.f,1.f);
 if(m.transmission>0&&metal<1&&random01(rng)<m.transmission*(1-metal)){
  float eta=h.frontFace?1/m.ior:m.ior;
  float fresnel=dielectricFresnel(-dot(r.direction,h.geometricNormal),eta);
  V3 direction;bool reflected=random01(rng)<fresnel||!refractDielectric(r.direction,h.geometricNormal,eta,direction);
  if(reflected)direction=reflect(r.direction,h.geometricNormal);
  auto origin=plus(p,times(h.geometricNormal,reflected?.002f:-.002f));
  auto bounced=trace(world,{origin,direction},depth-1,rng);
  return plus(m.emission,reflected||!h.frontFace?bounced:mul(m.albedo,bounced));
 }
 auto view=times(r.direction,-1);V3 direct{};
 auto illuminate=[&](const PointLight& lamp){
  auto target=lamp.position;
  if(lamp.radius>0){
   auto axis=sub(p,target);if(dot(axis,axis)>1e-10f){
    axis=unit(axis);auto x=unit(cross(std::abs(axis.y)<.9f?V3{0,1,0}:V3{1,0,0},axis)),y=cross(axis,x);
    float radius=lamp.radius*std::sqrt(random01(rng)),phi=6.2831853f*random01(rng);
    target=plus(target,plus(times(x,radius*std::cos(phi)),times(y,radius*std::sin(phi))));
   }
  }
  auto delta=sub(target,p);float d2=dot(delta,delta);if(d2<=.0001f)return;
  float d=std::sqrt(d2);auto l=times(delta,1/d);
  float nl=std::max(0.f,dot(h.normal,l)),nv=std::max(0.f,dot(h.normal,view));
  // Thin-layer approximation: probe thickness along the light direction from inside.
  if(m.subsurface>0&&metal<1&&h.frontFace&&dot(h.geometricNormal,l)<0){
   float back=std::max(0.f,-dot(h.geometricNormal,l));
   auto inside=plus(p,times(h.geometricNormal,-.002f));
   RayHit exit;exit.t=d;
   if(world.hit({inside,l},exit)&&!exit.frontFace){
    auto outside=plus(inside,times(l,exit.t+.003f));
    RayHit blocker;blocker.t=d-exit.t-.004f;
    if(blocker.t>0&&!world.hit({outside,l},blocker)){
     auto attenuation=[&](float c){return std::exp(-exit.t/(m.scatterDistance*std::max(.01f,c)));};
     V3 tint{attenuation(m.scatterColor.x),attenuation(m.scatterColor.y),attenuation(m.scatterColor.z)};
     direct=plus(direct,times(mul(mul(m.albedo,tint),lamp.power),m.subsurface*(1-metal)*back/(3.14159265f*d2)));
    }
   }
  }
  if(nl<=0||nv<=0||dot(h.geometricNormal,l)<=0)return;
  RayHit shadow;shadow.t=d-.003f;if(world.hit({o,l},shadow))return;
  V3 f0=plus(times({.04f,.04f,.04f},1-metal),times(m.albedo,metal)),F=f0,spec{};
  auto hv=plus(view,l);
  if(dot(hv,hv)>1e-12f){
   auto half=unit(hv);float nh=std::max(0.f,dot(h.normal,half)),vh=std::clamp(dot(view,half),0.f,1.f);
   float a=std::max(.04f,rough);a*=a;float a2=a*a,denom=nh*nh*(a2-1)+1;
   float D=a2/(3.14159265f*denom*denom);
   float k=(rough+1)*(rough+1)/8;auto G1=[&](float x){return x/(x*(1-k)+k);};
   F=plus(f0,times(sub({1,1,1},f0),std::pow(1-vh,5.f)));
   spec=times(F,D*G1(nl)*G1(nv)/std::max(.00001f,4*nl*nv));
  }
  auto diffuse=times(mul(m.albedo,sub({1,1,1},F)),(1-metal)*(1-.25f*m.subsurface)/3.14159265f);
  direct=plus(direct,times(mul(plus(diffuse,spec),lamp.power),nl/d2));
 };
 illuminate(world.light);for(const auto& light:world.additionalLights)illuminate(light);
 V3 direction;
 if(random01(rng)<metal){
  auto mirror=reflect(r.direction,h.normal);direction=unit(plus(times(mirror,1-rough*rough),times(hemisphere(h.normal,rng),rough*rough)));
  if(dot(direction,h.normal)<=0)direction=mirror;
 }else direction=hemisphere(h.normal,rng);
 if(dot(direction,h.geometricNormal)<=0)direction=hemisphere(h.geometricNormal,rng);
 return plus(m.emission,plus(direct,mul(m.albedo,trace(world,{o,direction},depth-1,rng))));
}
inline std::vector<V3> rayImageLinear(const RayWorld& input,const CinematicCamera& camera,int w,int h,int samples,unsigned workers=0,unsigned seed=1042){
 if(w<1||h<1||w>4096||h>4096||samples<1||samples>1024||!(camera.verticalFov>1&&camera.verticalFov<179))throw std::invalid_argument("Ray render settings");
 if(!std::isfinite(camera.apertureRadius)||camera.apertureRadius<0||camera.apertureRadius>10||!std::isfinite(camera.focusDistance)||camera.focusDistance<=0)throw std::invalid_argument("Camera lens settings");
 auto f=unit(sub(camera.target,camera.position)),right=unit(cross(camera.up,f)),up=cross(f,right);
 float scale=std::tan(camera.verticalFov*.00872664626f);
 RayWorld world=input;world.buildAcceleration();
 std::vector<V3> pixels(size_t(w)*h);std::atomic<int> nextRow{0};
 auto renderRows=[&]{
 for(int y=nextRow.fetch_add(1);y<h;y=nextRow.fetch_add(1))for(int x=0;x<w;x++){
  std::mt19937 rng(static_cast<unsigned>(seed+size_t(y)*w+x));
  V3 sum{};for(int s=0;s<samples;s++){
   float u=(2*(x+random01(rng))/w-1)*scale*w/h,v=(1-2*(y+random01(rng))/h)*scale;
   auto d=unit(plus(f,plus(times(right,u),times(up,v))));
   auto origin=camera.position;
   if(camera.apertureRadius>0){
    float radius=camera.apertureRadius*std::sqrt(random01(rng)),angle=6.2831853f*random01(rng);
    auto focus=plus(origin,times(d,camera.focusDistance/dot(d,f)));
    origin=plus(origin,plus(times(right,radius*std::cos(angle)),times(up,radius*std::sin(angle))));
    d=unit(sub(focus,origin));
   }
   sum=plus(sum,trace(world,{origin,d},5,rng));
  }
  pixels[size_t(y)*w+x]=times(sum,1.f/samples);
 }
 };
 unsigned count=std::clamp(workers?workers:std::thread::hardware_concurrency(),1u,16u);
 count=std::min(count,static_cast<unsigned>(h));
 {std::vector<std::jthread> threads;for(unsigned i=1;i<count;i++)threads.emplace_back(renderRows);renderRows();}
 return pixels;
}
inline std::vector<RGB> toneMap(const std::vector<V3>& linear){
 auto channel=[](float v){v=std::max(0.f,v);if(!std::isfinite(v))return static_cast<unsigned char>(255);return static_cast<unsigned char>(255*std::pow(v/(1+v),1/2.2f)+.5f);};
 std::vector<RGB> out;out.reserve(linear.size());
 for(auto p:linear)out.push_back({channel(p.x),channel(p.y),channel(p.z)});
 return out;
}
inline std::vector<RGB> rayImage(const RayWorld& input,const CinematicCamera& camera,int w,int h,int samples,unsigned workers=0){
 return toneMap(rayImageLinear(input,camera,w,h,samples,workers));
}
inline void saveRayImage(const std::string& path,int w,int h,const std::vector<RGB>& pixels){
 if(pixels.size()!=size_t(w)*h)throw std::invalid_argument("Pixel count");
 std::ofstream f(path,std::ios::binary);f<<"P6\n"<<w<<" "<<h<<"\n255\n";
 for(auto c:pixels){f.put(char(c.r));f.put(char(c.g));f.put(char(c.b));}if(!f)throw std::runtime_error("Ray image write failed");
}
}
