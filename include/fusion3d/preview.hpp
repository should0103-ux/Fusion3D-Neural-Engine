#pragma once
#include <array>
#include <vector>
#include <cmath>
#include <fstream>
#include <stdexcept>
namespace fusion3d {
struct Vec3 {float x,y,z;};
struct Camera {float distance=5, yaw=0, focal=180;};
class Preview {
 int w,h;
 std::vector<unsigned char> pixels;
 void point(int x,int y) {
  if(x>=0&&x<w&&y>=0&&y<h){auto i=3*(y*w+x);pixels[i]=80;pixels[i+1]=210;pixels[i+2]=240;}
 }
 void line(int x,int y,int a,int b){
  int dx=std::abs(a-x),sx=x<a?1:-1,dy=-std::abs(b-y),sy=y<b?1:-1,e=dx+dy;
  for(;;){point(x,y);if(x==a&&y==b)break;int t=2*e;if(t>=dy){e+=dy;x+=sx;}if(t<=dx){e+=dx;y+=sy;}}
 }
public:
 Preview(int width,int height):w(width),h(height),pixels(3*width*height,24){}
 void cube(Camera c){
  if(c.distance<=2||c.distance>100||c.focal<=0||c.focal>1000||!std::isfinite(c.yaw)||!std::isfinite(c.distance)||!std::isfinite(c.focal))throw std::invalid_argument("Camera");
  std::array<std::array<int,2>,8> p{};
  for(int i=0;i<8;i++){
   float x=(i&1)?1:-1,y=(i&2)?1:-1,z=(i&4)?1:-1;
   float a=x*std::cos(c.yaw)+z*std::sin(c.yaw),b=z*std::cos(c.yaw)-x*std::sin(c.yaw);
   p[i]={int(w/2+c.focal*a/(c.distance+b)),int(h/2-c.focal*y/(c.distance+b))};
  }
  for(int i=0;i<8;i++)for(int bit:{1,2,4})if(!(i&bit))line(p[i][0],p[i][1],p[i|bit][0],p[i|bit][1]);
 }
 void save(const char* path)const{
  std::ofstream f(path,std::ios::binary);f<<"P6\n"<<w<<" "<<h<<"\n255\n";f.write(reinterpret_cast<const char*>(pixels.data()),pixels.size());if(!f)throw std::runtime_error("Image write failed");
 }
};
}
