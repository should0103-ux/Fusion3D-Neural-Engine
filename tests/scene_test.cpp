#include "fusion3d/scene.hpp"
int main() {
    fusion3d::Scene scene;
    auto a=scene.create("Camera");
    auto b=scene.create("Character");
    scene.get(a).transform.position={1,2,3};
    return scene.size()==2 && a!=b &&
        scene.get(a).transform.position[2]==3 &&
        scene.get(b).transform.scale[0]==1 ? 0 : 1;
}
