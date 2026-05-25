// Thrust transform example
// Thrust-based vector transform example from the original unnamed note.
// Original txt: 新建 文本文档.txt

#include <thrust/device_vector.h>
#include <thrust/transform.h>
#include <thrust/functional.h>

// 定义函数对象进行转换
struct FloatToDouble {
    __host__ __device__
    double operator()(float x) const {
        return static_cast<double>(x);
    }
};

int main() {
    // 原设备端 float 容器
    thrust::device_vector<float> _ass_flux_1(100, 3.14f);  // 示例数据

    // 1. 创建同长度的 device_vector<double>
    thrust::device_vector<double> d_double(_ass_flux_1.size());

    // 2. 用 thrust::transform 批量转换（元素级转换）
    thrust::transform(
        _ass_flux_1.begin(), _ass_flux_1.end(),  // 输入：float 迭代器
        d_double.begin(),                        // 输出：double 迭代器
        FloatToDouble()                          // 使用函数对象转换
    );

    // 3. 获取转换后的 double 指针（安全）
    double* ass_tlux_1 = thrust::raw_pointer_cast(d_double.data());

    return 0;
}




#include <thrust/device_vector.h>
#include <thrust/copy.h>

int main() {
    // 原设备端 float 容器
    thrust::device_vector<float> _ass_flux_1(100, 3.14f);  // 示例数据

    // 1. 创建同长度的 device_vector<double> 并直接复制（会自动转换类型）
    thrust::device_vector<double> d_double(_ass_flux_1.begin(), _ass_flux_1.end());

    // 2. 获取转换后的 double 指针（安全）
    double* ass_tlux_1 = thrust::raw_pointer_cast(d_double.data());

    return 0;
}


    cudaDeviceProp prop;
    cudaGetDeviceProperties(&prop, 0);
    if (shared_mem_size > prop.sharedMemPerBlock) {
        std::cerr << "错误: 共享内存需求(" << shared_mem_size
                  << "字节)超过设备限制(" << prop.sharedMemPerBlock << "字节)" << std::endl;
        return cudaErrorInvalidValue;
    }
