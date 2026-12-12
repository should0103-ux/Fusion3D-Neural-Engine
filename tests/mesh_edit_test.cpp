#include "fusion3d/scene_document.hpp"
int main(){
 using namespace fusion3d;
 Mesh m;m.vertices={{0,0,0},{1,0,0},{1,1,0},{0,1,0},{0,0,0},{9,9,9}};
 m.uv={{0,0},{1,0},{1,1},{0,1},{0,0},{0,0}};
 m.faces={{0,1,2},{4,1,2},{0,2,3},{0,0,1}};
 auto c=cleanMesh(m);
 if(c.vertices.size()!=4||c.faces.size()!=2||c.uv.size()!=4)return 1;
 auto s=subdivideMesh(c,1);
 if(s.vertices.size()!=9||s.faces.size()!=8||s.uv.size()!=9)return 2;
 auto p=smoothMesh(c,2,.5f,true);
 for(size_t i=0;i<c.vertices.size();i++)if(dot(sub(c.vertices[i],p.vertices[i]),sub(c.vertices[i],p.vertices[i]))>0)return 3;
 auto q=smoothMesh(c,1,.5f,false);if(q.vertices[0].x<=0)return 4;
 auto seam=m;seam.uv[4]={.2f,.3f};auto clean=cleanMesh(seam);
 if(clean.vertices.size()!=5||clean.faces.size()!=3)return 5;
 auto doc=Json::parse(R"({"camera":{"position":[0,0,-5],"target":[0,0,0]},"objects":[{"type":"mesh","vertices":[[0,0,0],[1,0,0],[0,1,0]],"faces":[[0,1,2]],"vertexEdits":[{"index":0,"offset":{"keys":[{"time":0,"value":[0,0,0]},{"time":1,"value":[0,0,1]}]}}],"modifiers":[{"type":"subdivide","levels":1}]}]})");
 auto frame=documentFrame(doc,.5f);
 if(frame.world.triangles.size()!=4||std::abs(frame.world.triangles[0].a.z-.5f)>1e-6f)return 6;
 return 0;
}
