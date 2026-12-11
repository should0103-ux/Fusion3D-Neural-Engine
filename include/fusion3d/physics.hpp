#pragma once
#include <btBulletDynamicsCommon.h>
#include <memory>
#include <vector>
#include <stdexcept>
#include <cmath>
namespace fusion3d {
class PhysicsWorld {
 btDefaultCollisionConfiguration config;
 btCollisionDispatcher dispatcher{&config};
 btDbvtBroadphase broadphase;
 btSequentialImpulseConstraintSolver solver;
 btDiscreteDynamicsWorld world{&dispatcher,&broadphase,&solver,&config};
 struct Body{std::unique_ptr<btCollisionShape> shape;std::unique_ptr<btDefaultMotionState> motion;std::unique_ptr<btRigidBody> body;};
 std::vector<Body> bodies;
public:
 PhysicsWorld(){world.setGravity(btVector3(0,-9.81f,0));}
 PhysicsWorld(const PhysicsWorld&)=delete;
 PhysicsWorld& operator=(const PhysicsWorld&)=delete;
 ~PhysicsWorld(){for(auto& b:bodies)world.removeRigidBody(b.body.get());}
 size_t box(btVector3 half,btVector3 position,float mass){
  if(!std::isfinite(mass)||mass<0||half.x()<=0||half.y()<=0||half.z()<=0)throw std::invalid_argument("Invalid box");
  Body b;b.shape=std::make_unique<btBoxShape>(half);btTransform t;t.setIdentity();t.setOrigin(position);
  b.motion=std::make_unique<btDefaultMotionState>(t);btVector3 inertia(0,0,0);if(mass>0)b.shape->calculateLocalInertia(mass,inertia);
  btRigidBody::btRigidBodyConstructionInfo info(mass,b.motion.get(),b.shape.get(),inertia);b.body=std::make_unique<btRigidBody>(info);
  bodies.push_back(std::move(b));world.addRigidBody(bodies.back().body.get());return bodies.size()-1;
 }
 void step(float dt){if(!(dt>0&&dt<=.1f))throw std::invalid_argument("Invalid timestep");world.stepSimulation(dt,12,1.f/120);}
 btTransform transform(size_t id)const{return bodies.at(id).body->getWorldTransform();}
};
}
