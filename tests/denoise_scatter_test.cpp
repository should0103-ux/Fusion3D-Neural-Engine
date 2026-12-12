#include "fusion3d/motion_blur.hpp"
int main(){
 using namespace fusion3d;
 std::vector<V3> noisy={{.2f,.2f,.2f},{.5f,.5f,.5f},{.2f,.2f,.2f},{1,0,0}};
 std::vector<DenoiseGuide> guides(4);
 for(int i=0;i<3;i++)guides[i]={true,2,{0,0,1},{.5f,.5f,.5f}};
 auto filtered=denoiseLinear(noisy,4,1,1,guides);
 if(filtered[1].x>=.49f||filtered[1].x<=.2f||filtered[3].x!=1||filtered[3].y!=0)return 1;
 auto mat=documentMaterial(Json::parse(R"({"subsurface":0.8,"scatterColor":[1,0.5,0.25],"scatterDistance":0.2})"));
 if(std::abs(mat.subsurface-.8f)>1e-6f||mat.scatterColor.y!=.5f)return 2;
 RayWorld w;w.spheres.push_back({{0,0,0},.05f,mat});w.light.position={0,0,1};w.light.power={2,2,2};w.environmentStrength=0;
 std::mt19937 rng(42);auto a=trace(w,{{0,0,-1},{0,0,1}},1,rng);
 w.spheres[0].material.subsurface=0;rng.seed(42);auto b=trace(w,{{0,0,-1},{0,0,1}},1,rng);
 if(!(a.x>a.y&&a.y>a.z&&a.z>0)||b.x!=0)return 3;
 CinematicCamera c;auto guide=primaryGuides(w,c,16,16);if(guide.size()!=256)return 4;
 auto evaluate=[&](float){return DocumentFrame{w,c};};
 auto img=renderTemporal({0},16,16,4,evaluate,2,1);if(img.size()!=256)return 5;
 return 0;
}
