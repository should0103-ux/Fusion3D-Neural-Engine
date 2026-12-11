#include "fusion3d/preview.hpp"
int main(int argc,char** argv){
 fusion3d::Preview image(640,480);
 fusion3d::Camera camera;
 camera.yaw=0.5f;
 image.cube(camera);
 image.save(argc>1?argv[1]:"preview.ppm");
}
