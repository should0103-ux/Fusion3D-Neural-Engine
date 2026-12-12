#include "fusion3d/scene_document.hpp"
int main(){
 using namespace fusion3d;
 std::vector<Joint> rest(2);rest[1].parent=0;rest[1].translation={2,0,0};
 Mesh m;m.vertices={{0,0,0},{2,0,0},{1,1,0}};
 auto w=automaticWeights(m,rest);
 if(w.size()!=3||w[1].joints[0]!=1||w[1].weight[0]<.99f)return 1;
 for(auto a:w){float total=0;for(float x:a.weight)total+=x;if(std::abs(total-1)>1e-6f)return 2;}
 auto rig=Json::parse(R"({"rig":{"autoWeights":true,"joints":[{"parent":-1,"translation":[1,0,0]},{"parent":0,"bindTranslation":[2,0,0]}]}})");
 auto moved=documentDeform(m,rig,0);if(std::abs(moved.vertices[1].x-3)>1e-5f)return 3;
 auto doc=Json::parse(R"({"camera":{"position":[0,0,-5],"target":[0,0,0],"trackObject":"Ball","trackOffset":[0,1,0],"followOffset":[0,1,-4],"autoFocus":true},"objects":[{"name":"Ball","type":"sphere","radius":1,"position":{"keys":[{"time":0,"value":[0,0,0]},{"time":2,"value":[2,0,0]}]}}]})");
 auto f=documentFrame(doc,1);if(f.camera.position.x!=1||f.camera.target.y!=1||f.camera.focusDistance!=4)return 4;
 Mesh fabric;fabric.vertices={{0,1,0},{1,1,0},{0,1,1},{1,1,1}};fabric.faces={{0,2,1},{1,2,3}};
 ClothSettings cfg;cfg.ground=-.5f;auto a=sampleCloth(fabric,{0,1},cfg,.5f),b=sampleCloth(fabric,{0,1},cfg,.5f);
 if(a.vertices[0].y!=1||a.vertices[1].y!=1||a.vertices[2].y>=.99f||a.vertices[2].y<-.5f)return 5;
 for(size_t i=0;i<a.vertices.size();i++)if(a.vertices[i].x!=b.vertices[i].x||a.vertices[i].y!=b.vertices[i].y||a.vertices[i].z!=b.vertices[i].z)return 6;
 auto c=documentDeform(fabric,Json::parse(R"({"cloth":{"pins":[0,1],"ground":-0.5}})"),.5f);
 if(c.vertices[2].y!=a.vertices[2].y)return 7;
 return 0;
}
