#include "fusion3d/solid.hpp"
int main(){
 fusion3d::Solid s(32,32);
 s.triangle({0,0,2},{30,0,2},{0,30,2},{255,0,0});
 s.triangle({0,0,4},{30,0,4},{0,30,4},{0,255,0});
 if(s.at(5,5).r!=255)return 1;
 s.triangle({0,0,1},{30,0,1},{0,30,1},{0,0,255});
 return s.at(5,5).b==255&&s.at(31,31).r==25?0:1;
}
