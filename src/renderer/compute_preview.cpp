#include "fusion3d/scene_document.hpp"
#include "fusion3d/vulkan_preview.hpp"
#include <filesystem>
#include <cstdio>
#include <map>
#ifdef FUSION_DOCUMENT_ASSIMP
#include "fusion3d/animated_asset.hpp"
#endif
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
  const auto root=std::filesystem::canonical(std::filesystem::path(argv[1])).parent_path();
  std::map<std::filesystem::path,std::vector<DocumentMeshPart>> cache;
  auto assetPath=[&](const std::string& name){
   std::filesystem::path requested(name);
   if(requested.empty()||requested.is_absolute())throw std::invalid_argument("Asset path must be relative");
   auto p=std::filesystem::canonical(root/requested),rel=p.lexically_relative(root);
   if(rel.empty()||*rel.begin()==".."||!std::filesystem::is_regular_file(p))throw std::invalid_argument("Asset outside project directory");
   return p;
  };
  std::map<std::filesystem::path,std::shared_ptr<const Texture>> textureCache;
  TextureResolver textures=[&](const std::string& name)->std::shared_ptr<const Texture>{
   auto p=assetPath(name);if(auto i=textureCache.find(p);i!=textureCache.end())return i->second;
   return textureCache.emplace(p,std::make_shared<const Texture>(Texture::loadPNG(p.string()))).first->second;
  };
#ifdef FUSION_DOCUMENT_ASSIMP
  std::map<std::pair<std::filesystem::path,std::string>,std::shared_ptr<const Texture>> embeddedCache;
  auto documentPart=[&](ImportedPart& part,const std::filesystem::path& path){
   auto c=part.material.color;
   auto load=[&](const std::string& name,const std::vector<unsigned char>& bytes,int channel=-1)->std::shared_ptr<const Texture>{
    if(bytes.empty())return {};
    auto key=std::make_pair(path,name+":"+std::to_string(channel));
    if(auto it=embeddedCache.find(key);it!=embeddedCache.end())return it->second;
    auto raw=Texture::loadPNGMemory(bytes);
    if(channel<0)return embeddedCache.emplace(key,std::make_shared<const Texture>(std::move(raw))).first->second;
    std::vector<RGB> pixels;pixels.reserve(raw.pixels().size());
    for(auto pixel:raw.pixels()){auto v=channel==1?pixel.g:pixel.b;pixels.push_back({v,v,v});}
    return embeddedCache.emplace(key,std::make_shared<const Texture>(raw.width(),raw.height(),std::move(pixels))).first->second;
   };
   return DocumentMeshPart{std::move(part.mesh),part.baseColor.value_or(V3{c.r/255.f,c.g/255.f,c.b/255.f}),part.metallic,part.roughness,part.emission,
    load(part.embeddedColorName,part.embeddedColorPNG),load(part.packedMetalRough.name,part.packedMetalRough.bytes,2),
    load(part.packedMetalRough.name,part.packedMetalRough.bytes,1),load(part.normalPNG.name,part.normalPNG.bytes),part.normalStrength};
  };
#endif
  MeshResolver resolve=[&](const std::string& name)->const std::vector<DocumentMeshPart>&{
   auto p=assetPath(name);
   if(auto i=cache.find(p);i!=cache.end())return i->second;
   std::vector<DocumentMeshPart> parts;
#ifdef FUSION_DOCUMENT_ASSIMP
   for(auto& part:importAsset(p.string())){
    parts.push_back(documentPart(part,p));
   }
#else
   if(p.extension()!=".obj")throw std::invalid_argument("This build supports OBJ only");
   std::ifstream asset(p);if(!asset)throw std::runtime_error("Asset read failed");
   parts.push_back({loadObj(asset),{.8f,.8f,.8f}});
#endif
   return cache.emplace(p,std::move(parts)).first->second;
  };
  AnimatedMeshResolver animated;
#ifdef FUSION_DOCUMENT_ASSIMP
  std::map<std::filesystem::path,std::unique_ptr<AnimatedAsset>> animatedCache;
  animated=[&](const std::string& name,unsigned clip,float seconds,bool loop){
   auto path=assetPath(name);auto& asset=animatedCache[path];
   if(!asset)asset=std::make_unique<AnimatedAsset>(path.string());
   std::vector<DocumentMeshPart> parts;
   for(auto& part:asset->sample(clip,seconds,loop)){
    parts.push_back(documentPart(part,path));
   }
   return parts;
  };
#endif
  std::filesystem::path dir=argv[3];std::filesystem::create_directories(dir);
  for(int i=0;i<frames;i++){auto frame=documentFrame(doc,float(i)/fps*speed,resolve,textures,animated);auto image=renderer.render(frame.world,frame.camera,w,h,samples,bounces,bvh);
   char name[32];std::snprintf(name,sizeof name,"frame%05d.ppm",i);saveRayImage((dir/name).string(),w,h,image);}
 }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
