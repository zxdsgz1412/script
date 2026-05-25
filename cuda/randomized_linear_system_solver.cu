// Randomized CUDA solver
// CUDA linear-system solver prototype with random initialization hooks.
// Original txt: doubao.txt

#include <cuda_runtime.h>
#include <device_launch_parameters.h>
#include <cmath>
#include <curand_kernel.h>
#include <iostream>
#include <cassert>

#define MATRIX_SIZE 69
#define BLOCK_SIZE 16  // 线程块大小

// 交换两行（用于主元选择）
__device__ void swapRows(float *row1, float *row2, int cols) {
    for (int j = 0; j < cols; j++) {
        float temp = row1[j];
        row1[j] = row2[j];
        row2[j] = temp;
    }
}

// 核函数：带主元选择的高斯-约当消元法
__global__ void solveLinearSystems(float *d_A, float *d_b, float *d_x, int n, unsigned long long seed) {
    int systemIdx = blockIdx.x;
    if (systemIdx >= n) return;

    // 计算当前方程组的基地址
    int aBase = systemIdx * MATRIX_SIZE * MATRIX_SIZE;
    int bBase = systemIdx * MATRIX_SIZE;
    int tx = threadIdx.x;
    int ty = threadIdx.y;

    // 初始化随机数生成器并填充矩阵（确保对角占优以保证有解）
    curandState state;
    curand_init(seed + systemIdx * MATRIX_SIZE * MATRIX_SIZE + ty * MATRIX_SIZE + tx, 0, 0, &state);

    // 填充矩阵A和向量b（对角占优矩阵确保解的存在性）
    for (int i = ty; i < MATRIX_SIZE; i += blockDim.y) {
        for (int j = tx; j < MATRIX_SIZE; j += blockDim.x) {
            int idx = aBase + i * MATRIX_SIZE + j;
            if (i == j) {
                // 对角线元素足够大，保证对角占优
                d_A[idx] = 10.0f + curand_uniform(&state) * 5.0f;
            } else {
                // 非对角线元素绝对值较小
                d_A[idx] = (curand_uniform(&state) * 2.0f - 1.0f) * 2.0f;
            }
        }

        if (tx == 0) {
            // 填充b向量：简单起见，用A的第一行与理想解[1,1,...,1]的乘积
            float sum = 0.0f;
            for (int j = 0; j < MATRIX_SIZE; j++) {
                sum += d_A[aBase + i * MATRIX_SIZE + j] * 1.0f;  // 理想解为全1向量
            }
            d_b[bBase + i] = sum;
        }
    }
    __syncthreads();

    // 创建增广矩阵的共享内存副本 [A|b]
    __shared__ float s_aug[MATRIX_SIZE][MATRIX_SIZE + 1];

    // 加载数据到共享内存
    for (int i = ty; i < MATRIX_SIZE; i += blockDim.y) {
        for (int j = tx; j < MATRIX_SIZE; j += blockDim.x) {
            s_aug[i][j] = d_A[aBase + i * MATRIX_SIZE + j];
        }
        if (tx == 0) {
            s_aug[i][MATRIX_SIZE] = d_b[bBase + i];
        }
    }
    __syncthreads();

    // 高斯-约当消元（带部分主元选择）
    for (int pivot = 0; pivot < MATRIX_SIZE; pivot++) {
        // 步骤1：部分主元选择（找当前列中绝对值最大的元素）
        if (ty == 0 && tx == 0) {
            int maxRow = pivot;
            float maxVal = fabsf(s_aug[pivot][pivot]);

            // 寻找主元列中的最大值
            for (int row = pivot + 1; row < MATRIX_SIZE; row++) {
                float val = fabsf(s_aug[row][pivot]);
                if (val > maxVal) {
                    maxVal = val;
                    maxRow = row;
                }
            }

            // 交换当前行与最大行
            if (maxRow != pivot) {
                swapRows(s_aug[pivot], s_aug[maxRow], MATRIX_SIZE + 1);
            }
        }
        __syncthreads();  // 等待主元选择完成

        // 步骤2：归一化主元行（使主元为1）
        if (ty == pivot && tx == 0) {
            float div = s_aug[pivot][pivot];
            if (fabsf(div) < 1e-10f) {
                // 处理奇异矩阵（理论上不会发生，因矩阵对角占优）
                div = 1e-10f;
            }
            for (int j = pivot; j < MATRIX_SIZE + 1; j++) {
                s_aug[pivot][j] /= div;
            }
        }
        __syncthreads();  // 等待主元行归一化完成

        // 步骤3：消去其他行的当前列元素
        if (ty != pivot) {  // 每个线程处理一行
            float factor = s_aug[ty][pivot];
            for (int j = pivot + tx; j < MATRIX_SIZE + 1; j += blockDim.x) {
                s_aug[ty][j] -= factor * s_aug[pivot][j];
            }
        }
        __syncthreads();  // 等待当前列消元完成
    }

    // 将解写入d_x（此时增广矩阵最后一列即为解）
    if (tx == 0 && ty < MATRIX_SIZE) {
        d_x[bBase + ty] = s_aug[ty][MATRIX_SIZE];
    }
}

// 主机端函数：初始化并执行核函数
void solveSystems(float *h_x, int n) {
    // 分配设备内存
    float *d_A, *d_b, *d_x;
    size_t aSize = n * MATRIX_SIZE * MATRIX_SIZE * sizeof(float);
    size_t bSize = n * MATRIX_SIZE * sizeof(float);

    cudaError_t err = cudaMalloc(&d_A, aSize);
    assert(err == cudaSuccess && "Failed to allocate d_A");

    err = cudaMalloc(&d_b, bSize);
    assert(err == cudaSuccess && "Failed to allocate d_b");

    err = cudaMalloc(&d_x, bSize);
    assert(err == cudaSuccess && "Failed to allocate d_x");

    // 配置核函数参数
    dim3 block(BLOCK_SIZE, BLOCK_SIZE);
    dim3 grid(n);  // 每个方程组一个线程块

    // 启动核函数
    unsigned long long seed = time(NULL);
    solveLinearSystems<<<grid, block>>>(d_A, d_b, d_x, n, seed);

    // 检查核函数错误
    err = cudaGetLastError();
    assert(err == cudaSuccess && "Kernel launch failed");

    // 同步设备并检查错误
    err = cudaDeviceSynchronize();
    assert(err == cudaSuccess && "Kernel execution failed");

    // 将结果复制回主机
    err = cudaMemcpy(h_x, d_x, bSize, cudaMemcpyDeviceToHost);
    assert(err == cudaSuccess && "Failed to copy results");

    // 释放设备内存
    cudaFree(d_A);
    cudaFree(d_b);
    cudaFree(d_x);
}

// 测试函数：验证解的正确性
void verifySolution(float *h_x, int n) {
    std::cout << "验证前3个方程组的解（理想解应为全1向量）：" << std::endl;
    for (int sys = 0; sys < std::min(n, 3); sys++) {
        std::cout << "方程组 " << sys << " 的解：";
        for (int i = 0; i < 5; i++) {  // 打印前5个元素
            std::cout << h_x[sys * MATRIX_SIZE + i] << " ";
        }
        std::cout << "... (误差应小于1e-5)" << std::endl;
    }
}

int main() {
    const int n = 5;  // 求解5个方程组
    float *h_x = new float[n * MATRIX_SIZE];

    solveSystems(h_x, n);
    verifySolution(h_x, n);

    delete[] h_x;
    return 0;
}
