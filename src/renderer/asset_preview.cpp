#include "fusion3d/asset_import.hpp"
#include "fusion3d/textured_render.hpp"
#include <optional>
#include <iostream>
int main(int argc,char** argv){
 using namespace fusion3d;
 if(argc!=3&&argc!=4){std::cerr<<"Usage: FusionAssetPreview model output.ppm [texture.png]\n";return 1;}
 try{
  auto asset=importAsset(argv[1]);V3 lo=asset.front().mesh.vertices.front(),hi=lo;
  for(const auto& part:asset)for(auto v:part.mesh.vertices){lo={std::min(lo.x,v.x),std::min(lo.y,v.y),std::min(lo.z,v.z)};hi={std::max(hi.x,v.x),std::max(hi.y,v.y),std::max(hi.z,v.z)};}
  float extent=std::max({hi.x-lo.x,hi.y-lo.y,hi.z-lo.z});if(!(extent>0)||!std::isfinite(extent))throw std::runtime_error("Invalid bounds");
  V3 center{lo.x*.5f+hi.x*.5f,lo.y*.5f+hi.y*.5f,lo.z*.5f+hi.z*.5f};
  Transform t;float s=2/extent;t.scale={s,s,s};t.position={-center.x*s,-center.y*s,-center.z*s};
  Solid image(640,480);CinematicCamera c;c.position={2,1,-5};
  std::optional<Texture> texture;if(argc==4)texture=Texture::loadPNG(argv[3]);
  bool applied=false;
  for(const auto& part:asset){
   if(texture&&part.mesh.uv.size()==part.mesh.vertices.size()){renderTextured(image,part.mesh,t,*texture,{{255,255,255}},c,{},640,480);applied=true;}
   else renderObject(image,part.mesh,t,part.material,c,{},640,480);
  }
  if(texture&&!applied)throw std::runtime_error("No UV coordinates for texture");
  image.save(argv[2]);std::cout<<"Imported "<<asset.size()<<" parts\n";
 }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 2;}
}
