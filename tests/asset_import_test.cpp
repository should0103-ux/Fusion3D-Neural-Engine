#include "fusion3d/asset_import.hpp"
int main(){
 using namespace fusion3d;
 auto a=importAssetMemory("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n","obj");
 if(a.size()!=1||a[0].mesh.faces.size()!=1)return 1;
 auto b=importAssetMemory("solid demo\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 1 0 0\nvertex 0 1 0\nendloop\nendfacet\nendsolid demo\n","stl");
 if(b.size()!=1||b[0].mesh.faces.size()!=1)return 2;
 try{importAssetMemory("invalid","stl");return 3;}catch(const std::runtime_error&){}
 return 0;
}
