#include "fusion3d/visual_hull.hpp"
int main(){
 using namespace fusion3d;
 Silhouette a;a.width=a.height=4;a.mask.resize(16);
 for(int y=1;y<3;y++)for(int x=1;x<3;x++)a.mask[y*4+x]=1;
 Silhouette b=a;b.right={0,0,1};
 auto mesh=visualHull({a,b},{-1,-1,-1},{1,1,1},4);
 if(mesh.vertices.size()!=26||mesh.faces.size()!=48)return 1;
 for(auto v:mesh.vertices)if(std::abs(v.x)>.50001f||std::abs(v.y)>.50001f||std::abs(v.z)>.50001f)return 2;
 for(auto f:mesh.faces){auto p=mesh.vertices[f[0]],q=mesh.vertices[f[1]],r=mesh.vertices[f[2]];
  if(dot(cross(sub(q,p),sub(r,p)),p)<=0)return 3;
 }
 try{visualHull({a,a},{-1,-1,-1},{1,1,1},4);return 4;}catch(const std::invalid_argument&){}
 return 0;
}
