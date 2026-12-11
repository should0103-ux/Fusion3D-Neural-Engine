#include "fusion3d/mesh.hpp"
int main(){std::istringstream s("v -1 -1 0\nv 1 -1 0\nv 1 1 0\nv -1 1 0\nf -4 -3 -2 -1\n");auto m=fusion3d::loadObj(s);if(m.faces.size()!=2)return 1;fusion3d::Solid img(64,64);fusion3d::drawMesh(img,m,{{255,0,0}},0,64,64);return img.at(32,32).r==255?0:1;}
