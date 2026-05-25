// Shared-memory linear solver
// CUDA shared-memory solver for multiple linear systems.
// Original txt: deepseek.txt

#include <cuda_runtime.h>
#include <device_launch_parameters.h>
#include <cmath>
#include <iostream>

const int N = 69; // 矩阵维度
const int BLOCK_SIZE = 256; // 线程块大小

// 辅助函数：在共享内存中交换两行
__device__ void swapRows(float* matrix, float* vector, int row1, int row2, int tid) {
    for (int j = tid; j < N; j += blockDim.x) {
        float temp = matrix[row1 * N + j];
        matrix[row1 * N + j] = matrix[row2 * N + j];
        matrix[row2 * N + j] = temp;
    }

    if (tid == 0) {
        float temp = vector[row1];
        vector[row1] = vector[row2];
        vector[row2] = temp;
    }
    __syncthreads();
}

// 核函数：部分主元高斯消元法求解线性方程组
__global__ void solveLinearSystemsKernel(float* A, float* b, float* x, int n) {
    // 为每个方程组分配共享内存
    extern __shared__ float shared_data[];
    float* matrix = shared_data; // 矩阵A的共享内存副本 (N*N)
    float* vector = &shared_data[N*N]; // 向量b的共享内存副本 (N)

    int system_idx = blockIdx.x; // 每个线程块处理一个方程组
    if (system_idx >= n) return;

    int tid = threadIdx.x;

    // 将当前方程组的矩阵和向量加载到共享内存
    for (int i = tid; i < N*N; i += blockDim.x) {
        matrix[i] = A[system_idx * N*N + i];
    }
    for (int i = tid; i < N; i += blockDim.x) {
        vector[i] = b[system_idx * N + i];
    }
    __syncthreads();

    // 前向消元（高斯消元）
    for (int col = 0; col < N; col++) {
        // 在当前列中找到主元（最大值）
        float max_val = 0.0f;
        int max_row = col;

        // 使用归约方法找到最大值
        for (int row = col; row < N; row++) {
            float val = fabsf(matrix[row * N + col]);
            if (val > max_val) {
                max_val = val;
                max_row = row;
            }
        }
        __syncthreads();

        // 检查主元是否接近零
        if (max_val < 1e-12f) {
            // 奇异矩阵，设置解为零
            if (tid == 0) {
                for (int i = 0; i < N; i++) {
                    x[system_idx * N + i] = 0.0f;
                }
            }
            return;
        }

        // 交换行（如果需要）
        if (max_row != col) {
            swapRows(matrix, vector, col, max_row, tid);
        }

        // 归一化当前行
        float pivot = matrix[col * N + col];
        if (tid == 0) {
            vector[col] /= pivot;
        }

        for (int j = tid; j < N; j += blockDim.x) {
            if (j >= col) {
                matrix[col * N + j] /= pivot;
            }
        }
        __syncthreads();

        // 消去当前列
        for (int row = col + 1; row < N; row++) {
            float factor = matrix[row * N + col];

            if (tid == 0) {
                vector[row] -= factor * vector[col];
            }

            for (int j = tid; j < N; j += blockDim.x) {
                if (j >= col) {
                    matrix[row * N + j] -= factor * matrix[col * N + j];
                }
            }
            __syncthreads();
        }
    }

    // 回代求解
    for (int i = N - 1; i >= 0; i--) {
        if (tid == 0) {
            x[system_idx * N + i] = vector[i];

            // 更新上方的向量元素
            for (int j = i - 1; j >= 0; j--) {
                vector[j] -= matrix[j * N + i] * vector[i];
            }
        }
        __syncthreads();
    }
}

// 主机函数：调用核函数求解线性方程组
cudaError_t solveLinearSystems(float* d_A, float* d_b, float* d_x, int n) {
    // 计算共享内存需求
    size_t shared_mem_size = (N * N + N) * sizeof(float);

    // 检查共享内存大小是否超过设备限制
    cudaDeviceProp prop;
    cudaGetDeviceProperties(&prop, 0);
    if (shared_mem_size > prop.sharedMemPerBlock) {
        std::cerr << "错误: 共享内存需求(" << shared_mem_size
                  << "字节)超过设备限制(" << prop.sharedMemPerBlock << "字节)" << std::endl;
        return cudaErrorInvalidValue;
    }

    // 调用核函数，每个线程块处理一个方程组
    solveLinearSystemsKernel<<<n, BLOCK_SIZE, shared_mem_size>>>(d_A, d_b, d_x, n);

    // 检查核函数执行是否成功
    cudaError_t err = cudaGetLastError();
    if (err != cudaSuccess) {
        std::cerr << "核函数执行错误: " << cudaGetErrorString(err) << std::endl;
        return err;
    }

    return cudaDeviceSynchronize();
}

// 验证函数：检查解是否正确
void verifySolution(float* A, float* b, float* x, int n) {
    for (int s = 0; s < n; s++) {
        std::cout << "验证方程组 " << s << ":" << std::endl;

        float max_error = 0.0f;
        for (int i = 0; i < N; i++) {
            float sum = 0.0f;
            for (int j = 0; j < N; j++) {
                sum += A[s * N * N + i * N + j] * x[s * N + j];
            }
            float error = fabsf(sum - b[s * N + i]);
            if (error > max_error) max_error = error;

            std::cout << "  方程 " << i << ": 误差 = " << error << std::endl;
        }

        std::cout << "  最大误差: " << max_error << std::endl;
        if (max_error > 1e-5f) {
            std::cout << "  警告: 解可能不准确!" << std::endl;
        }
    }
}
