#include "fusion3d/pathtrace.hpp"
#include <chrono>
#include <iostream>
int main(){
 using namespace fusion3d;
 RayWorld native;
 native.preferEmbree=false;
 for(int y=0;y<48;y++)for(int x=0;x<48;x++){
  float a=x*.1f,b=y*.1f;
  native.triangles.push_back({{a,b,0},{a+.08f,b,0},{a,b+.08f,0},Surface{}});
 }
 native.spheres.push_back({{.02f,.02f,-1},.1f,Surface{}});
 RayWorld accelerated=native;accelerated.preferEmbree=true;
 native.buildAcceleration();accelerated.buildAcceleration();
#ifdef FUSION_USE_EMBREE
 if(!accelerated.usingEmbree())return 1;
#endif
 if(native.usingEmbree())return 2;
 std::vector<Ray> rays;
 for(int y=0;y<48;y++)for(int x=0;x<48;x++)for(float offset:{.02f,.09f})
  rays.push_back({{x*.1f+offset,y*.1f+offset,-3},{0,0,1}});
 for(auto r:rays){RayHit a,b;bool h=native.hit(r,a),k=accelerated.hit(r,b);
  if(h!=k||(h&&(std::abs(a.t-b.t)>1e-5f||dot(a.normal,b.normal)<.999f)))return 3;
 }
 auto benchmark=[&](const RayWorld& world){
  auto start=std::chrono::steady_clock::now();size_t count=0;
  for(int repeat=0;repeat<10;repeat++)for(auto r:rays){RayHit h;if(world.hit(r,h))count++;}
  auto ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();
  return std::pair{count,ms};
 };
 auto a=benchmark(native),b=benchmark(accelerated);
 std::cout<<"Native BVH: "<<a.second<<" ms; selected accelerator: "<<b.second<<" ms; hits: "<<a.first<<"/"<<b.first<<"\n";
 return a.first==b.first?0:4;
}
