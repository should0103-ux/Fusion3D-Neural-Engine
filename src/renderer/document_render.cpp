#include "fusion3d/motion_blur.hpp"
#include "fusion3d/cycles_xml.hpp"
#include "fusion3d/selection_mask.hpp"
#include <filesystem>
#include <cstdio>
#include <iostream>
#include <map>
#ifdef FUSION_DOCUMENT_ASSIMP
#include "fusion3d/animated_asset.hpp"
#endif
int main(int argc,char** argv){
 using namespace fusion3d;
 try{
  std::string selected;bool coverage=argc>1&&std::string(argv[1])=="--mask-coverage";
  bool mask=coverage||(argc>1&&std::string(argv[1])=="--mask-object");
  if(mask){if(argc<3||std::string(argv[2]).empty())throw std::invalid_argument("Missing selection name");selected=argv[2];argc-=2;argv+=2;}
  bool cycles=!mask&&argc>1&&std::string(argv[1])=="--cycles-xml";
  if(cycles){--argc;++argv;}
  if(argc!=3&&argc!=5)throw std::invalid_argument("Usage: FusionDocumentRender scene.json output-directory [firstFrame lastFrameInclusive]");
  std::ifstream file(argv[1]);if(!file)throw std::runtime_error("Scene file not found");Json doc;file>>doc;
  auto& settings=doc.at("render");int w=settings.at("width").get<int>(),h=settings.at("height").get<int>(),fps=settings.at("fps").get<int>(),count=settings.at("frames").get<int>(),samples=settings.at("samples").get<int>();
  if(fps<1||fps>120||count<1||count>10000)throw std::invalid_argument("Timeline settings");
  int first=0,last=count-1;
  if(argc==5){
   auto index=[](const char* value){size_t used=0;std::string s(value);int n=std::stoi(s,&used);if(used!=s.size())throw std::invalid_argument("Invalid frame index");return n;};
   first=index(argv[3]);last=index(argv[4]);
   if(first<0||last<first||last>=count)throw std::invalid_argument("Frame range outside timeline");
  }
  float speed=scalar(settings.value("motionSpeed",Json(1)));if(speed<0||speed>100)throw std::invalid_argument("Motion speed");
  float shutter=scalar(settings.value("shutter",Json(0)));int temporal=settings.value("temporalSteps",1);
  if(shutter<0||shutter>1||temporal<1||temporal>64||temporal>samples)throw std::invalid_argument("Invalid temporal render settings");
  size_t selectedId=0;
  if(mask){
   if(!coverage&&shutter>0&&temporal>1)throw std::invalid_argument("Selection mask requires no temporal motion blur");
   size_t id=0;for(const auto& obj:doc.at("objects")){++id;if(obj.value("name",std::string{})==selected){if(selectedId)throw std::invalid_argument("Ambiguous selection name");selectedId=id;}}
   if(!selectedId)throw std::invalid_argument("Selection object not found");
  }
  bool useOIDN=settings.value("neuralDenoise",false);
  int denoise=settings.value("denoiseRadius",0);
  if(denoise<0||denoise>4)throw std::invalid_argument("Invalid denoise radius");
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
  std::filesystem::path dir=argv[2];std::filesystem::create_directories(dir);
  std::map<const Texture*,std::string> exportedTextures;
  CyclesTextureWriter writeTexture=[&](const std::shared_ptr<const Texture>& texture){
   if(auto i=exportedTextures.find(texture.get());i!=exportedTextures.end())return i->second;
   auto name="texture-"+std::to_string(exportedTextures.size())+".png";
   png_image image{};image.version=PNG_IMAGE_VERSION;image.width=texture->width();image.height=texture->height();image.format=PNG_FORMAT_RGB;
   std::vector<unsigned char> bytes;bytes.reserve(texture->pixels().size()*3);
   for(auto pixel:texture->pixels()){bytes.push_back(pixel.r);bytes.push_back(pixel.g);bytes.push_back(pixel.b);}
   if(!png_image_write_to_file(&image,(dir/name).string().c_str(),0,bytes.data(),0,nullptr)){
    std::string message=image.message;png_image_free(&image);throw std::runtime_error("Cycles texture export failed: "+message);
   }
   png_image_free(&image);exportedTextures.emplace(texture.get(),name);return name;
  };
  for(int i=first;i<=last;i++){
   if(mask){
    char name[32];std::snprintf(name,sizeof name,"mask%05d.png",i);
    if(coverage){
     int maskSamples=settings.value("maskSamples",16);
     auto pixels=coverageMask(shutterTimes(doc,i,fps,speed,shutter,temporal),w,h,selectedId,maskSamples,[&](float t){return documentFrame(doc,t,resolve,textures,animated);});
     saveSelectionPNG((dir/name).string(),w,h,pixels);
    }else{
     auto frame=documentFrame(doc,float(i)/fps*speed,resolve,textures,animated);
     saveSelectionPNG((dir/name).string(),w,h,selectionMask(frame,w,h,selectedId));
    }
    continue;
   }
   if(cycles){
    char name[32];std::snprintf(name,sizeof name,"frame%05d.xml",i);
    if(shutter>0&&temporal>1)throw std::invalid_argument("Cycles bridge: temporal motion blur not supported yet");
    std::ofstream out(dir/name);writeCyclesXML(out,documentFrame(doc,float(i)/fps*speed,resolve,textures,animated),w,h,writeTexture);continue;
   }
   auto pixels=renderTemporal(shutterTimes(doc,i,fps,speed,shutter,temporal),w,h,samples,[&](float t){return documentFrame(doc,t,resolve,textures,animated);},0,denoise,useOIDN);
   char name[32];std::snprintf(name,sizeof name,"frame%05d.ppm",i);saveRayImage((dir/name).string(),w,h,pixels);
  }
  std::cout<<"Rendered "<<(last-first+1)<<" frames\n";
 }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
