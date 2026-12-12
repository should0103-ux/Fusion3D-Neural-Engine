#include "fusion3d/scene_document.hpp"
#include "fusion3d/vulkan_preview.hpp"
#include <filesystem>
#include <cstdio>
#include <map>
int main(int argc,char** argv){
 using namespace fusion3d;
 try{
  if(argc!=4)throw std::invalid_argument("Usage: FusionComputePreview scene.json shader.spv output-directory");
  std::ifstream file(argv[1]);Json doc;file>>doc;
  auto r=doc.at("render");int w=r.at("width").get<int>(),h=r.at("height").get<int>(),fps=r.at("fps").get<int>(),frames=r.at("frames").get<int>();
  int samples=r.value("computeSamples",1),bounces=r.value("computeBounces",0);bool bvh=r.value("computeBVH",true);
  float speed=scalar(r.value("motionSpeed",Json(1)));
  if(fps<1||fps>120||frames<1||frames>240||speed<0||speed>100)throw std::invalid_argument("Compute preview timeline limit");
  VulkanPreview renderer(argv[2]);std::cout<<"Vulkan compute device: "<<renderer.deviceName()<<"; physical GPU type: "<<(renderer.hardwareGPU()?"yes":"no")<<"\n";
  const auto root=std::filesystem::canonical(argv[1]).parent_path();
  std::map<std::filesystem::path,std::shared_ptr<const Texture>> cache;
  TextureResolver textures=[&](const std::string& name)->std::shared_ptr<const Texture>{
   std::filesystem::path requested(name);
   if(requested.empty()||requested.is_absolute())throw std::invalid_argument("Texture path must be relative");
   auto path=std::filesystem::canonical(root/requested),rel=path.lexically_relative(root);
   if(rel.empty()||*rel.begin()==".."||!std::filesystem::is_regular_file(path))throw std::invalid_argument("Texture outside project");
   if(auto i=cache.find(path);i!=cache.end())return i->second;
   return cache.emplace(path,std::make_shared<const Texture>(Texture::loadPNG(path.string()))).first->second;
  };
  std::filesystem::path dir=argv[3];std::filesystem::create_directories(dir);
  for(int i=0;i<frames;i++){auto frame=documentFrame(doc,float(i)/fps*speed,{},textures);auto image=renderer.render(frame.world,frame.camera,w,h,samples,bounces,bvh);
   char name[32];std::snprintf(name,sizeof name,"frame%05d.ppm",i);saveRayImage((dir/name).string(),w,h,image);}
 }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
