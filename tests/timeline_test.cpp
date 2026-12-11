#include "fusion3d/timeline.hpp"
int main(){
 fusion3d::Track t; t.set(2,10); t.set(0,0);
 if(t.sample(1)!=5 || t.sample(-1)!=0 || t.sample(3)!=10) return 1;
 t.set(2,20); return t.sample(1)==10?0:1;
}
