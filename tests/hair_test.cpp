#include "fusion3d/scene_document.hpp"
int main(){
 using namespace fusion3d;
 HairSettings settings;settings.sides=6;settings.radius=.05f;settings.tipRatio=.2f;settings.wind={.2f,0,0};
 std::vector<HairStrand> guides={{{0,0,0},{0,1,0},{0,2,0}}};
 auto a=hairMesh(guides,settings,0),b=hairMesh(guides,settings,.125f),c=hairMesh(guides,settings,.125f);
 if(a.vertices.size()!=18||a.faces.size()!=24||a.uv.size()!=18)return 1;
 auto center=[&](const Mesh& m,int i){V3 p{};for(int k=0;k<6;k++)p=plus(p,m.vertices[i*6+k]);return times(p,1.f/6);};
 auto root=center(b,0),tip=center(b,2);
 if(dot(root,root)>1e-10f||std::abs(tip.x-.2f)>1e-5f)return 2;
 auto r=sub(b.vertices[12],tip);if(std::abs(std::sqrt(dot(r,r))-.01f)>1e-5f)return 3;
 for(size_t i=0;i<b.vertices.size();i++)if(dot(sub(b.vertices[i],c.vertices[i]),sub(b.vertices[i],c.vertices[i]))>0)return 4;
 auto doc=Json::parse(R"({"camera":{"position":[0,1,-5],"target":[0,1,0]},"objects":[{"type":"hair","strands":[[[0,0,0],[0,1,0],[0,2,0]]],"radius":0.05,"sides":6,"position":[1,0,0]}]})");
 auto f=documentFrame(doc,0);if(f.world.triangles.size()!=24||!f.world.triangles[0].smooth)return 5;
 auto image=rayImage(f.world,f.camera,24,24,4);if(image.size()!=576)return 6;
 return 0;
}
