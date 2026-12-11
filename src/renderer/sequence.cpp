#include "fusion3d/solid.hpp"
#include "fusion3d/timeline.hpp"
#include <filesystem>
#include <cstdio>
int main(int argc,char** argv){
 std::filesystem::path dir=argc>1?argv[1]:"frames";std::filesystem::create_directories(dir);
 fusion3d::Track t;t.set(0,0);t.set(2,6.2831853f);
 for(int i=0;i<48;i++){fusion3d::Solid img(640,480);img.cube(t.sample(i/24.0),{100,185,240});char name[32];std::snprintf(name,sizeof name,"frame%04d.ppm",i);img.save((dir/name).string().c_str());}
}
