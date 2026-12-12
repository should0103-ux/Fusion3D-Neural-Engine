#include "fusion3d/visual_hull.hpp"
#include <nlohmann/json.hpp>
#include <filesystem>
#include <iomanip>
#include <iostream>
int main(int argc,char** argv){
 using namespace fusion3d;using Json=nlohmann::json;
 try{
  if(argc!=3)throw std::invalid_argument("Usage: FusionVisualHull manifest.json output.obj");
  auto input=std::filesystem::canonical(argv[1]),root=input.parent_path();
  if(std::filesystem::exists(argv[2]))throw std::invalid_argument("Output already exists");
  std::ifstream file(input);Json doc;file>>doc;
  auto vec=[](const Json& j){if(!j.is_array()||j.size()!=3)throw std::invalid_argument("Expected vector3");return V3{j[0].get<float>(),j[1].get<float>(),j[2].get<float>()};};
  std::vector<Silhouette> views;
  for(const auto& v:doc.at("views")){
   if(views.size()>=16)throw std::invalid_argument("Too many views");
   std::filesystem::path name=v.at("mask").get<std::string>();
   if(name.is_absolute())throw std::invalid_argument("Mask must be relative to manifest");
   auto path=std::filesystem::canonical(root/name),rel=path.lexically_relative(root);
   if(rel.empty()||*rel.begin()==".."||!std::filesystem::is_regular_file(path))throw std::invalid_argument("Mask outside project");
   auto mask=Silhouette::load(path.string(),v.value("threshold",128));
   mask.center=vec(v.at("center"));mask.right=vec(v.at("right"));mask.up=vec(v.at("up"));
   mask.spanX=v.at("spanX").get<float>();mask.spanY=v.at("spanY").get<float>();
   views.push_back(std::move(mask));
  }
  auto mesh=visualHull(views,vec(doc.at("min")),vec(doc.at("max")),doc.at("resolution").get<int>());
  std::ofstream output(argv[2]);if(!output)throw std::runtime_error("Cannot open OBJ output");
  output<<std::setprecision(9);
  for(auto p:mesh.vertices)output<<"v "<<p.x<<" "<<p.y<<" "<<p.z<<"\n";
  for(auto f:mesh.faces)output<<"f "<<f[0]+1<<" "<<f[1]+1<<" "<<f[2]+1<<"\n";
  if(!output)throw std::runtime_error("OBJ write failed");
  std::cout<<mesh.vertices.size()<<" vertices, "<<mesh.faces.size()<<" triangles\n";
 }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
