#include <iostream>
#include <vulkan/vulkan.h>
int main() {
    VkInstanceCreateInfo info{};
    info.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO;
    VkInstance instance{};
    if (vkCreateInstance(&info, nullptr, &instance) != VK_SUCCESS) {
        std::cerr << "Vulkan initialization failed\n";
        return 1;
    }
    std::cout << "Fusion3D v0.0.1: Vulkan initialized\n";
    vkDestroyInstance(instance, nullptr);
    return 0;
}
