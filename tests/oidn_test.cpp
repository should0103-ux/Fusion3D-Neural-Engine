#include "fusion3d/oidn_denoise.hpp"
#include <iostream>
int main(){
 using namespace fusion3d;
 constexpr int w=64,h=64;
 std::vector<V3> noisy(w*h);
 std::vector<DenoiseGuide> guide(w*h);
 float before=0,after=0;
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  size_t i=y*w+x;float base=x<w/2?.2f:.8f;
  float noise=float((x*79+y*31)%17-8)*.015f;
  noisy[i]={base+noise,base+noise,base+noise};
  guide[i]={true,1,{0,0,-1},{base,base,base}};
  before+=noise*noise;
 }
 auto result=neuralDenoise(noisy,w,h,guide);
 if(result.size()!=noisy.size())return 1;
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){float d=result[y*w+x].x-(x<w/2?.2f:.8f);after+=d*d;}
 if(!std::isfinite(after)||after>=before)return 2;
 auto again=neuralDenoise(noisy,w,h,guide);
 if(again.size()!=result.size())return 3;
 auto colorOnly=neuralDenoise(noisy,w,h);
 if(colorOnly.size()!=result.size())return 4;
 std::cout<<"Synthetic MSE before "<<before/noisy.size()<<" after "<<after/noisy.size()<<"\n";
}
