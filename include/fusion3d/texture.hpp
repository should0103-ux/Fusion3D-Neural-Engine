#pragma once
#include "fusion3d/solid.hpp"
#include <png.h>
#include <string>
namespace fusion3d {
class Texture {
 int w_,h_;std::vector<RGB> data_;
public:
 Texture(int w,int h,std::vector<RGB> data):w_(w),h_(h),data_(std::move(data)){
  if(w<1||h<1||w>4096||h>4096||data_.size()!=size_t(w)*h)throw std::invalid_argument("Texture size");
 }
 int width()const{return w_;}
 int height()const{return h_;}
 const std::vector<RGB>& pixels()const{return data_;}
 RGB sample(float u,float v)const{
  if(!std::isfinite(u)||!std::isfinite(v))throw std::invalid_argument("Invalid UV");
  u-=std::floor(u);v-=std::floor(v);
  int x=std::min(w_-1,int(u*w_)),y=std::min(h_-1,int((1-v)*h_));
  return data_[size_t(y)*w_+x];
 }
 static Texture loadPNG(const std::string& path){
  png_image image{};image.version=PNG_IMAGE_VERSION;
  if(!png_image_begin_read_from_file(&image,path.c_str()))throw std::runtime_error("PNG open failed");
  return decodePNG(image);
 }
 static Texture loadPNGMemory(const std::vector<unsigned char>& bytes){
  png_image image{};image.version=PNG_IMAGE_VERSION;
  if(bytes.empty()||!png_image_begin_read_from_memory(&image,bytes.data(),bytes.size()))throw std::runtime_error("Embedded PNG open failed");
  return decodePNG(image);
 }
private:
 static Texture decodePNG(png_image& image){
  struct Guard{png_image* p;~Guard(){png_image_free(p);}} guard{&image};
  if(image.width<1||image.height<1||image.width>4096||image.height>4096)throw std::runtime_error("PNG dimensions unsupported");
  image.format=PNG_FORMAT_RGBA;
  std::vector<unsigned char> bytes(PNG_IMAGE_SIZE(image));
  if(!png_image_finish_read(&image,nullptr,bytes.data(),0,nullptr))throw std::runtime_error("PNG decode failed");
  std::vector<RGB> pixels;pixels.reserve(size_t(image.width)*image.height);
  for(size_t i=0;i<bytes.size();i+=4)pixels.push_back({bytes[i],bytes[i+1],bytes[i+2]});
  return Texture(int(image.width),int(image.height),std::move(pixels));
 }
};
}
