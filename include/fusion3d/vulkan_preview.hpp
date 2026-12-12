#pragma once
#include "fusion3d/pathtrace.hpp"
#include <vulkan/vulkan.h>
#include <cstring>
#include <iostream>
#include <limits>
#include <map>
namespace fusion3d {
inline void vkCheck(VkResult result,const char* what){if(result!=VK_SUCCESS)throw std::runtime_error(std::string(what)+": "+std::to_string(result));}
using GpuVec=std::array<float,4>;
inline GpuVec gv(V3 p,float w=0){return {p.x,p.y,p.z,w};}
// Preorder, stackless traversal. A miss jumps to the first node after its subtree.
struct ComputeBounds {
 V3 lo{1e30f,1e30f,1e30f},hi{-1e30f,-1e30f,-1e30f};
 void add(V3 p){
  if(!std::isfinite(p.x)||!std::isfinite(p.y)||!std::isfinite(p.z)||std::max({std::abs(p.x),std::abs(p.y),std::abs(p.z)})>1e6f)throw std::invalid_argument("Invalid compute geometry");
  lo={std::min(lo.x,p.x),std::min(lo.y,p.y),std::min(lo.z,p.z)};
  hi={std::max(hi.x,p.x),std::max(hi.y,p.y),std::max(hi.z,p.z)};
 }
};
struct ComputeNode {ComputeBounds bounds;size_t escape=0,start=0,count=0;};
struct ComputeBVH {
 std::vector<ComputeBounds> bounds;std::vector<size_t> order;std::vector<ComputeNode> nodes;
 size_t build(size_t first,size_t end){
  size_t index=nodes.size();ComputeNode node;
  for(size_t i=first;i<end;i++){auto& b=bounds[order[i]];node.bounds.add(b.lo);node.bounds.add(b.hi);}
  nodes.push_back(node);
  if(end-first<=4){nodes[index].start=first;nodes[index].count=end-first;}
  else{
   auto extent=sub(node.bounds.hi,node.bounds.lo);int axis=extent.x>=extent.y?(extent.x>=extent.z?0:2):(extent.y>=extent.z?1:2);
   auto coordinate=[&](size_t i){auto b=bounds[i];auto c=plus(b.lo,b.hi);return axis==0?c.x:axis==1?c.y:c.z;};
   size_t middle=first+(end-first)/2;
   std::nth_element(order.begin()+first,order.begin()+middle,order.begin()+end,[&](size_t a,size_t b){auto x=coordinate(a),y=coordinate(b);return x==y?a<b:x<y;});
   build(first,middle);build(middle,end);
  }
  nodes[index].escape=nodes.size();return index;
 }
 explicit ComputeBVH(const RayWorld& world){
  for(const auto& s:world.spheres){if(!std::isfinite(s.radius)||s.radius<=0)throw std::invalid_argument("Invalid compute sphere");ComputeBounds b;V3 r{s.radius,s.radius,s.radius};b.add(sub(s.center,r));b.add(plus(s.center,r));bounds.push_back(b);}
  for(const auto& t:world.triangles){ComputeBounds b;b.add(t.a);b.add(t.b);b.add(t.c);bounds.push_back(b);}
  order.resize(bounds.size());std::iota(order.begin(),order.end(),0);
  if(!order.empty())build(0,order.size());
 }
};
inline std::vector<GpuVec> packPreview(const RayWorld& world,const CinematicCamera& camera,int w,int h,int samples=1,int bounces=0,bool useBVH=true){
 if(samples<1||samples>64||bounces<0||bounces>5||!std::isfinite(camera.apertureRadius)||camera.apertureRadius<0||!std::isfinite(camera.focusDistance)||camera.focusDistance<=0)throw std::invalid_argument("Compute sampling settings");
 if(w<1||h<1||w>4096||h>4096||!std::isfinite(camera.verticalFov)||camera.verticalFov<=1||camera.verticalFov>=179)throw std::invalid_argument("Preview settings");
 if(world.additionalLights.size()>8)throw std::invalid_argument("Compute supports up to eight additional lights");
 size_t count=world.spheres.size()+world.triangles.size();
 if(count>(useBVH?100000:4096)||uint64_t(w)*h*(useBVH?std::min(size_t(128),std::max(size_t(1),count)):std::max(size_t(1),count))*samples*(bounces+1)*(1+world.additionalLights.size())>200000000ULL)throw std::invalid_argument("Compute preview workload exceeds limit");
 auto f=unit(sub(camera.target,camera.position)),r=unit(cross(camera.up,f)),u=cross(f,r);
 std::vector<GpuVec> data={{float(w),float(h),float(count),std::tan(camera.verticalFov*.00872664626f)},
  gv(u,camera.position.x),gv(f,camera.position.z),gv(r,camera.position.y),
  gv(world.light.position),gv(world.light.power),gv(times(world.environmentHorizon,world.environmentStrength)),gv(times(world.environmentZenith,world.environmentStrength)),{float(samples),float(bounces),world.light.radius,0},{camera.apertureRadius,camera.focusDistance,0,0}};
 struct MapPatch{size_t index,channel;std::shared_ptr<const Texture> texture;};
 std::vector<MapPatch> patches;
 auto material=[&](const Surface& m){data.push_back(gv(m.albedo,m.metallic));data.push_back(gv(m.emission));};
 auto extras=[&](const Surface& m,const Triangle* t){
  size_t start=data.size();
  data.push_back(t?GpuVec{t->uv[0][0],t->uv[0][1],t->uv[1][0],t->uv[1][1]}:GpuVec{});
  data.push_back(t?GpuVec{t->uv[2][0],t->uv[2][1],0,0}:GpuVec{});
  data.push_back(t?gv(t->normals[0]):GpuVec{});
  data.push_back(t?gv(t->normals[1]):GpuVec{});
  data.push_back(t?gv(t->normals[2],t->smooth?1.f:0.f):GpuVec{});
  data.push_back({m.normalStrength,0,m.transmission,m.ior});
  if(m.normalMap)patches.push_back({start+5,1,m.normalMap});
  if(m.colorMap)patches.push_back({start+1,2,m.colorMap});
  if(m.roughnessMap)patches.push_back({start+2,3,m.roughnessMap});
  if(m.metallicMap)patches.push_back({start+3,3,m.metallicMap});
 };
 for(const auto& s:world.spheres){data.push_back(gv(s.center,s.radius));data.push_back({0,0,0,s.material.roughness});data.push_back({});material(s.material);extras(s.material,nullptr);}
 for(const auto& t:world.triangles){data.push_back(gv(t.a));data.push_back(gv(t.b,t.material.roughness));data.push_back(gv(t.c));material(t.material);extras(t.material,&t);}
 if(useBVH&&count){
  ComputeBVH tree(world);data[9][2]=float(data.size());data[9][3]=float(tree.nodes.size());
  for(const auto& n:tree.nodes){
   data.push_back(gv(n.bounds.lo,float(n.escape)));
   data.push_back(gv(n.bounds.hi,float(n.count)));
   data.push_back({float(n.start),0,0,0});
  }
  for(size_t i:tree.order)data.push_back({float(i),0,0,0});
 }
 data[4][3]=float(data.size());
 data[8][3]=float(world.additionalLights.size());
 for(const auto& light:world.additionalLights){
  data.push_back(gv(light.position,light.radius));data.push_back(gv(light.power));
 }
 std::map<const Texture*,size_t> offsets;
 size_t texels=0;
 for(const auto& patch:patches){
  auto* texture=patch.texture.get();
  auto it=offsets.find(texture);
  if(it==offsets.end()){
   size_t count=texture->pixels().size();
   if(count>2000000-texels)throw std::invalid_argument("Compute texture budget exceeded");
   texels+=count;size_t offset=data.size();
   offsets.emplace(texture,offset);
   data.push_back({float(texture->width()),float(texture->height()),0,0});
   for(auto c:texture->pixels())data.push_back({c.r/255.f,c.g/255.f,c.b/255.f,0});
   it=offsets.find(texture);
  }
  data[patch.index][patch.channel]=float(it->second);
 }
 return data;
}
class VulkanPreview {
 VkInstance instance=VK_NULL_HANDLE;VkPhysicalDevice physical=VK_NULL_HANDLE;
 VkDevice device=VK_NULL_HANDLE;VkQueue queue=VK_NULL_HANDLE;
 VkDescriptorSetLayout layout=VK_NULL_HANDLE;VkPipelineLayout pipelineLayout=VK_NULL_HANDLE;
 VkPipeline pipeline=VK_NULL_HANDLE;VkCommandPool pool=VK_NULL_HANDLE;
 uint32_t family=0;VkPhysicalDeviceProperties properties{};
 struct Buffer {
  VkDevice device;VkBuffer buffer=VK_NULL_HANDLE;VkDeviceMemory memory=VK_NULL_HANDLE;void* mapped=nullptr;
  explicit Buffer(VkDevice d):device(d){}
  ~Buffer(){if(mapped)vkUnmapMemory(device,memory);if(buffer)vkDestroyBuffer(device,buffer,nullptr);if(memory)vkFreeMemory(device,memory,nullptr);}
  Buffer(const Buffer&)=delete;Buffer& operator=(const Buffer&)=delete;
 };
 void initBuffer(Buffer& b,VkDeviceSize size){
  if(size>properties.limits.maxStorageBufferRange)throw std::invalid_argument("Storage buffer too large");
  VkBufferCreateInfo info{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};info.size=size;info.usage=VK_BUFFER_USAGE_STORAGE_BUFFER_BIT;info.sharingMode=VK_SHARING_MODE_EXCLUSIVE;
  vkCheck(vkCreateBuffer(device,&info,nullptr,&b.buffer),"Create buffer");
  VkMemoryRequirements req{};vkGetBufferMemoryRequirements(device,b.buffer,&req);
  VkPhysicalDeviceMemoryProperties mem{};vkGetPhysicalDeviceMemoryProperties(physical,&mem);
  uint32_t index=mem.memoryTypeCount;
  for(uint32_t i=0;i<mem.memoryTypeCount;i++)if((req.memoryTypeBits&(1u<<i))&&(mem.memoryTypes[i].propertyFlags&(VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT))==(VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)){index=i;break;}
  if(index==mem.memoryTypeCount)throw std::runtime_error("Host coherent storage memory unavailable");
  VkMemoryAllocateInfo alloc{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};alloc.allocationSize=req.size;alloc.memoryTypeIndex=index;
  vkCheck(vkAllocateMemory(device,&alloc,nullptr,&b.memory),"Allocate buffer");
  vkCheck(vkBindBufferMemory(device,b.buffer,b.memory,0),"Bind buffer");
  vkCheck(vkMapMemory(device,b.memory,0,size,0,&b.mapped),"Map buffer");
 }
 void destroy(){
  if(device){vkDeviceWaitIdle(device);if(pool)vkDestroyCommandPool(device,pool,nullptr);if(pipeline)vkDestroyPipeline(device,pipeline,nullptr);if(pipelineLayout)vkDestroyPipelineLayout(device,pipelineLayout,nullptr);if(layout)vkDestroyDescriptorSetLayout(device,layout,nullptr);vkDestroyDevice(device,nullptr);}
  if(instance)vkDestroyInstance(instance,nullptr);
 }
public:
 VulkanPreview(const std::string& shader){
  try{
   VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};app.pApplicationName="Fusion3D compute preview";app.apiVersion=VK_API_VERSION_1_0;
   VkInstanceCreateInfo ii{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};ii.pApplicationInfo=&app;
   vkCheck(vkCreateInstance(&ii,nullptr,&instance),"Create Vulkan instance");
   uint32_t n=0;vkCheck(vkEnumeratePhysicalDevices(instance,&n,nullptr),"Enumerate devices");
   if(!n)throw std::runtime_error("No Vulkan devices");
   std::vector<VkPhysicalDevice> devices(n);vkCheck(vkEnumeratePhysicalDevices(instance,&n,devices.data()),"Enumerate devices");
   int best=-1;
   for(auto candidate:devices){
    VkPhysicalDeviceProperties p{};vkGetPhysicalDeviceProperties(candidate,&p);
    uint32_t count=0;vkGetPhysicalDeviceQueueFamilyProperties(candidate,&count,nullptr);std::vector<VkQueueFamilyProperties> q(count);vkGetPhysicalDeviceQueueFamilyProperties(candidate,&count,q.data());
    for(uint32_t i=0;i<count;i++)if(q[i].queueCount&&(q[i].queueFlags&VK_QUEUE_COMPUTE_BIT)){
     int rank=p.deviceType==VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU?4:p.deviceType==VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU?3:p.deviceType==VK_PHYSICAL_DEVICE_TYPE_VIRTUAL_GPU?2:1;
     if(rank>best){best=rank;physical=candidate;family=i;properties=p;}break;
    }
   }
   if(!physical)throw std::runtime_error("No Vulkan compute queue");
   float priority=1;VkDeviceQueueCreateInfo qi{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};qi.queueFamilyIndex=family;qi.queueCount=1;qi.pQueuePriorities=&priority;
   VkDeviceCreateInfo di{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};di.queueCreateInfoCount=1;di.pQueueCreateInfos=&qi;
   vkCheck(vkCreateDevice(physical,&di,nullptr,&device),"Create device");vkGetDeviceQueue(device,family,0,&queue);
   VkDescriptorSetLayoutBinding bindings[2]{};
   for(uint32_t i=0;i<2;i++){bindings[i].binding=i;bindings[i].descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;bindings[i].descriptorCount=1;bindings[i].stageFlags=VK_SHADER_STAGE_COMPUTE_BIT;}
   VkDescriptorSetLayoutCreateInfo li{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};li.bindingCount=2;li.pBindings=bindings;
   vkCheck(vkCreateDescriptorSetLayout(device,&li,nullptr,&layout),"Descriptor layout");
   VkPipelineLayoutCreateInfo pi{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};pi.setLayoutCount=1;pi.pSetLayouts=&layout;
   vkCheck(vkCreatePipelineLayout(device,&pi,nullptr,&pipelineLayout),"Pipeline layout");
   std::ifstream file(shader,std::ios::binary|std::ios::ate);if(!file)throw std::runtime_error("Shader not found");
   auto size=file.tellg();if(size<=0||size>4*1024*1024||size%4!=0)throw std::runtime_error("Invalid SPIR-V");
   std::vector<uint32_t> spirv(size_t(size)/4);file.seekg(0);file.read(reinterpret_cast<char*>(spirv.data()),size);if(!file)throw std::runtime_error("Shader read failed");
   VkShaderModuleCreateInfo si{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};si.codeSize=size_t(size);si.pCode=spirv.data();
   VkShaderModule module=VK_NULL_HANDLE;vkCheck(vkCreateShaderModule(device,&si,nullptr,&module),"Shader module");
   VkComputePipelineCreateInfo cp{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};cp.stage.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;cp.stage.stage=VK_SHADER_STAGE_COMPUTE_BIT;cp.stage.module=module;cp.stage.pName="main";cp.layout=pipelineLayout;
   auto result=vkCreateComputePipelines(device,VK_NULL_HANDLE,1,&cp,nullptr,&pipeline);vkDestroyShaderModule(device,module,nullptr);vkCheck(result,"Compute pipeline");
   VkCommandPoolCreateInfo ci{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};ci.queueFamilyIndex=family;ci.flags=VK_COMMAND_POOL_CREATE_TRANSIENT_BIT;
   vkCheck(vkCreateCommandPool(device,&ci,nullptr,&pool),"Command pool");
  }catch(...){destroy();throw;}
 }
 ~VulkanPreview(){destroy();}
 VulkanPreview(const VulkanPreview&)=delete;VulkanPreview& operator=(const VulkanPreview&)=delete;
 std::string deviceName()const{return properties.deviceName;}
 bool hardwareGPU()const{return properties.deviceType==VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU||properties.deviceType==VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU;}
 std::vector<RGB> render(const RayWorld& world,const CinematicCamera& camera,int w,int h,int samples=1,int bounces=0,bool useBVH=true){
  auto data=packPreview(world,camera,w,h,samples,bounces,useBVH);Buffer input(device),output(device);
  VkDeviceSize inputBytes=data.size()*sizeof(GpuVec),outputBytes=size_t(w)*h*sizeof(uint32_t);
  initBuffer(input,inputBytes);initBuffer(output,outputBytes);std::memcpy(input.mapped,data.data(),size_t(inputBytes));
  struct Dispatch {VkDevice d;VkCommandPool pool;VkDescriptorPool descriptors=VK_NULL_HANDLE;VkCommandBuffer cmd=VK_NULL_HANDLE;VkFence fence=VK_NULL_HANDLE;bool submitted=false;~Dispatch(){if(submitted)vkDeviceWaitIdle(d);if(fence)vkDestroyFence(d,fence,nullptr);if(cmd)vkFreeCommandBuffers(d,pool,1,&cmd);if(descriptors)vkDestroyDescriptorPool(d,descriptors,nullptr);}} job{device,pool};
  VkDescriptorPoolSize ps{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,2};VkDescriptorPoolCreateInfo pd{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};pd.maxSets=1;pd.poolSizeCount=1;pd.pPoolSizes=&ps;
  vkCheck(vkCreateDescriptorPool(device,&pd,nullptr,&job.descriptors),"Descriptor pool");
  VkDescriptorSetAllocateInfo ai{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};ai.descriptorPool=job.descriptors;ai.descriptorSetCount=1;ai.pSetLayouts=&layout;
  VkDescriptorSet set;vkCheck(vkAllocateDescriptorSets(device,&ai,&set),"Descriptor set");
  VkDescriptorBufferInfo bi[2]={{input.buffer,0,inputBytes},{output.buffer,0,outputBytes}};VkWriteDescriptorSet writes[2]{};
  for(uint32_t i=0;i<2;i++){writes[i].sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET;writes[i].dstSet=set;writes[i].dstBinding=i;writes[i].descriptorCount=1;writes[i].descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;writes[i].pBufferInfo=&bi[i];}
  vkUpdateDescriptorSets(device,2,writes,0,nullptr);
  VkCommandBufferAllocateInfo ca{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};ca.commandPool=pool;ca.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY;ca.commandBufferCount=1;
  vkCheck(vkAllocateCommandBuffers(device,&ca,&job.cmd),"Command buffer");
  VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};begin.flags=VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;vkCheck(vkBeginCommandBuffer(job.cmd,&begin),"Begin command buffer");
  vkCmdBindPipeline(job.cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipeline);vkCmdBindDescriptorSets(job.cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipelineLayout,0,1,&set,0,nullptr);
  vkCmdDispatch(job.cmd,(uint32_t(w)+7)/8,(uint32_t(h)+7)/8,1);
  VkMemoryBarrier barrier{VK_STRUCTURE_TYPE_MEMORY_BARRIER};barrier.srcAccessMask=VK_ACCESS_SHADER_WRITE_BIT;barrier.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
  vkCmdPipelineBarrier(job.cmd,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&barrier,0,nullptr,0,nullptr);
  vkCheck(vkEndCommandBuffer(job.cmd),"End command buffer");
  VkFenceCreateInfo fi{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};vkCheck(vkCreateFence(device,&fi,nullptr,&job.fence),"Fence");
  VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};submit.commandBufferCount=1;submit.pCommandBuffers=&job.cmd;
  vkCheck(vkQueueSubmit(queue,1,&submit,job.fence),"Submit compute");job.submitted=true;
  vkCheck(vkWaitForFences(device,1,&job.fence,VK_TRUE,60000000000ULL),"Wait compute");job.submitted=false;
  auto* pixels=static_cast<const uint32_t*>(output.mapped);std::vector<RGB> image;image.reserve(size_t(w)*h);
  for(size_t i=0;i<size_t(w)*h;i++){uint32_t p=pixels[i];image.push_back({static_cast<unsigned char>(p&255),static_cast<unsigned char>((p>>8)&255),static_cast<unsigned char>((p>>16)&255)});}
  return image;
 }
};
}
