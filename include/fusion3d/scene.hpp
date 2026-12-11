#pragma once
#include <array>
#include <vector>
#include <string>
#include <cstdint>
#include <stdexcept>
namespace fusion3d {
struct Transform {
    std::array<float,3> position{0,0,0};
    std::array<float,3> rotation{0,0,0};
    std::array<float,3> scale{1,1,1};
};
struct Entity {
    std::uint64_t id;
    std::string name;
    Transform transform;
};
class Scene {
    std::vector<Entity> entities_;
    std::uint64_t next_ = 1;
public:
    std::uint64_t create(std::string name) {
        auto id = next_++;
        entities_.push_back({id,name,{}});
        return id;
    }
    Entity& get(std::uint64_t id) {
        for(auto& e: entities_) if(e.id==id) return e;
        throw std::out_of_range("Unknown entity");
    }
    std::size_t size() const { return entities_.size(); }
};
}
