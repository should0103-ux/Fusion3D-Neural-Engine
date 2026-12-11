#pragma once
#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <vector>
namespace fusion3d {
struct Key { double time; float value; };
class Track {
    std::vector<Key> keys;
public:
    void set(double t,float v) {
        if(!std::isfinite(t)||!std::isfinite(v)) throw std::invalid_argument("Nonfinite key");
        auto i=std::lower_bound(keys.begin(),keys.end(),t,[](Key k,double t){return k.time<t;});
        if(i!=keys.end()&&i->time==t) i->value=v; else keys.insert(i,{t,v});
    }
    float sample(double t) const {
        if(keys.empty()||!std::isfinite(t)) throw std::invalid_argument("Invalid sample");
        auto i=std::lower_bound(keys.begin(),keys.end(),t,[](Key k,double t){return k.time<t;});
        if(i==keys.begin()) return i->value;
        if(i==keys.end()) return keys.back().value;
        auto a=*(i-1); return std::lerp(a.value,i->value,float((t-a.time)/(i->time-a.time)));
    }
};
}
