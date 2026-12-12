#include "fusion3d/animated_asset.hpp"
int main(int argc,char** argv){
 using namespace fusion3d;
 if(argc!=2)return 1;
 AnimatedAsset asset(argv[1]);if(asset.clipCount()!=1)return 2;
 auto a=asset.sample(0,0,false),b=asset.sample(0,.5,false),c=asset.sample(0,1.5,true),d=asset.sample(0,2,false);
 if(a.size()!=1||a[0].mesh.vertices.size()!=3||a[0].mesh.faces.size()!=1)return 3;
 auto x=a[0].mesh.vertices[0].x;
 if(std::abs(b[0].mesh.vertices[0].x-x-.5f)>1e-4f||std::abs(c[0].mesh.vertices[0].x-x-.5f)>1e-4f||std::abs(d[0].mesh.vertices[0].x-x-1)>1e-4f)return 4;
 return 0;
}
