#include "fusion3d/rig.hpp"
int main(){
 using namespace fusion3d;
 std::vector<Joint> joints(2);joints[0].translation={1,0,0};joints[1].parent=0;joints[1].translation={0,2,0};
 Mesh m;m.vertices={{0,0,0},{1,0,0}};
 std::vector<Weights> weights(2);weights[1].joints[0]=1;
 auto out=skinMesh(m,weights,jointMatrices(joints));
 if(out.vertices[0].x!=1||out.vertices[1].x!=2||out.vertices[1].y!=2)return 1;
 MorphTarget smile{{{0,1,0},{0,2,0}},.5f};auto face=morphMesh(m,{smile});
 if(face.vertices[0].y!=.5f||face.vertices[1].y!=1)return 2;
 return 0;
}
