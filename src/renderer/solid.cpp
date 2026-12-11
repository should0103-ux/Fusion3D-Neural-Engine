#include "fusion3d/solid.hpp"
int main(int argc,char** argv){
 fusion3d::Solid image(640,480);
 image.cube(.65f,{100,185,240});
 image.save(argc>1?argv[1]:"solid.ppm");
}
