#include "fusion3d/physics.hpp"
int main(){
 fusion3d::PhysicsWorld w;w.box({5,.5f,5},{0,-.5f,0},0);
 auto id=w.box({.5f,.5f,.5f},{0,3,0},1);
 for(int i=0;i<240;i++)w.step(1.f/120);
 float y=w.transform(id).getOrigin().y();
 return y>.45f&&y<.55f?0:1;
}
