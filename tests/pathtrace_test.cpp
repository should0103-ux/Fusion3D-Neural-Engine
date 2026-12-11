#include "fusion3d/pathtrace.hpp"
int main(){
 using namespace fusion3d;
 RayWorld w;w.spheres.push_back({{0,0,0},1,{}});
 RayHit hit;if(!w.hit({{0,0,-5},{0,0,1}},hit)||std::abs(hit.t-4)>1e-5f||hit.normal.z>-.99f)return 1;
 RayHit shortHit;shortHit.t=3;if(w.hit({{0,0,-5},{0,0,1}},shortHit))return 2;
 RayHit miss;if(w.hit({{0,0,-5},{0,1,0}},miss))return 3;
 RayWorld t;t.triangles.push_back({{-1,-1,0},{1,-1,0},{0,1,0},{}});
 RayHit th;if(!t.hit({{0,0,-2},{0,0,1}},th)||std::abs(th.t-2)>1e-5f)return 4;
 auto p=rayImage(w,CinematicCamera{},32,24,4);return p.size()==768&&p[0].b>0?0:5;
}
