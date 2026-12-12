#include "fusion3d/pathtrace.hpp"
#include <iostream>
int main(){
 using namespace fusion3d;
 TangentFace a;
 a.position={V3{0,0,0},V3{1,0,0},V3{0,1,0}};
 a.normal={V3{0,0,1},V3{0,0,1},V3{0,0,1}};
 a.uv={{{0,0},{1,0},{0,1}}};
 auto b=a;b.uv={{{0,0},{-1,0},{0,1}}};
 std::vector<TangentFace> faces{a,b};generateMikkTangents(faces);
 for(int i=0;i<3;i++){
  if(std::abs(faces[0].tangent[i].x-1)>.001f||std::abs(faces[1].tangent[i].x+1)>.001f)return 1;
  if(faces[0].sign[i]*faces[1].sign[i]>=0)return 2;
  if(std::abs(dot(faces[0].tangent[i],a.normal[i]))>.001f)return 3;
 }
 std::cout<<"Upstream MikkTSpace tangent and mirrored UV test passed\n";
}
