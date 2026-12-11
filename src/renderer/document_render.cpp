#include "fusion3d/scene_document.hpp"
#include <filesystem>
#include <cstdio>
#include <iostream>
int main(int argc,char** argv){
 using namespace fusion3d;
 try{
  if(argc!=3)throw std::invalid_argument("Usage: FusionDocumentRender scene.json output-directory");
  std::ifstream file(argv[1]);if(!file)throw std::runtime_error("Scene file not found");Json doc;file>>doc;
  auto& settings=doc.at("render");int w=settings.at("width").get<int>(),h=settings.at("height").get<int>(),fps=settings.at("fps").get<int>(),count=settings.at("frames").get<int>(),samples=settings.at("samples").get<int>();
  if(fps<1||fps>120||count<1||count>10000)throw std::invalid_argument("Timeline settings");
  std::filesystem::path dir=argv[2];std::filesystem::create_directories(dir);
  for(int i=0;i<count;i++){
   auto frame=documentFrame(doc,float(i)/fps);auto pixels=rayImage(frame.world,frame.camera,w,h,samples);
   char name[32];std::snprintf(name,sizeof name,"frame%05d.ppm",i);saveRayImage((dir/name).string(),w,h,pixels);
  }
  std::cout<<"Rendered "<<count<<" frames\n";
 }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
