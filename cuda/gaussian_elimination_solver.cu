// CUDA Gaussian elimination solver
// CUDA implementation of batched Gaussian elimination with partial pivoting.
// Original txt: cuda_solver.txt

#include <iostream>
#include <cmath>
#include <cublas_v2.h>

// 定义双精度类型和容错阈值
using real = double;
const real TOL = 1.0e-14;

// 设备端函数：寻找主元行
__device__ int findPivotRow(const real *A, int n, int col, int stride) {
    int pivot_row = col;
    real max_val = fabs(A[col * stride + col]);

    for (int row = col + 1; row < n; ++row) {
        real val = fabs(A[row * stride + col]);
        if (val > max_val) {
            max_val = val;
            pivot_row = row;
        }
    }
    return (max_val <= TOL) ? -1 : pivot_row;
}

// 设备端函数：交换两行
__device__ void swapRows(real *A, real *b, int n, int row1, int row2, int stride) {
    // 交换A的行
    for (int col = 0; col < n; ++col) {
        real temp = A[row1 * stride + col];
        A[row1 * stride + col] = A[row2 * stride + col];
        A[row2 * stride + col] = temp;
    }
    // 交换b的元素
    real temp = b[row1];
    b[row1] = b[row2];
    b[row2] = temp;
}

// 核函数：执行高斯消去（部分主元）
__global__ void gaussEliminationKernel(real *d_A, real *d_b, real *d_x,
                                      int *d_info, int n, int num_systems) {
    // 每个线程块处理一个方程组
    int system_idx = blockIdx.x;
    if (system_idx >= num_systems) return;

    // 计算当前方程组在全局内存中的偏移
    int stride = n;  // 每个方程组的矩阵大小为n×n
    real *A = d_A + system_idx * n * stride;
    real *b = d_b + system_idx * n;
    real *x = d_x + system_idx * n;
    int info = 0;

    // 高斯消去过程
    for (int col = 0; col < n - 1; ++col) {
        // 寻找主元行
        int pivot_row = findPivotRow(A, n, col, stride);

        // 检查主元是否过小
        if (pivot_row == -1) {
            info = col + 1;  // Fortran使用1-based索引
            break;
        }

        // 交换行（如有必要）
        if (pivot_row != col) {
            swapRows(A, b, n, col, pivot_row, stride);
        }

        // 当前线程处理一行的消去
        int row = threadIdx.x + col + 1;
        if (row < n) {
            real factor = A[row * stride + col] / A[col * stride + col];
            if (factor != 0.0) {
                A[row * stride + col] = 0.0;
                // 消去当前列下方的元素
                for (int c = col + 1; c < n; ++c) {
                    A[row * stride + c] -= factor * A[col * stride + c];
                }
                // 更新右侧向量
                b[row] -= factor * b[col];
            }
        }
        __syncthreads();  // 同步确保消去完成
    }

    // 检查最后一个主元
    if (info == 0 && fabs(A[(n-1) * stride + (n-1)]) <= TOL) {
        info = n;
    }

    // 回代求解
    if (info == 0) {
        for (int i = n - 1; i >= 0; --i) {
            real sum = b[i];
            // 每个线程计算一个元素的回代
            if (threadIdx.x == 0) {
                for (int j = i + 1; j < n; ++j) {
                    sum -= A[i * stride + j] * x[j];
                }
                x[i] = sum / A[i * stride + i];
            }
            __syncthreads();  // 同步确保计算顺序
        }
    }

    // 保存信息
    d_info[system_idx] = info;
}

// 主机端函数：求解多个线性方程组
void solveSystems(const real *h_A, const real *h_b, real *h_x, int *h_info,
                 int n, int num_systems) {
    // 设备内存指针
    real *d_A, *d_b, *d_x;
    int *d_info;

    // 计算内存大小
    size_t size_A = num_systems * n * n * sizeof(real);
    size_t size_b = num_systems * n * sizeof(real);
    size_t size_x = num_systems * n * sizeof(real);
    size_t size_info = num_systems * sizeof(int);

    // 分配设备内存
    cudaMalloc(&d_A, size_A);
    cudaMalloc(&d_b, size_b);
    cudaMalloc(&d_x, size_x);
    cudaMalloc(&d_info, size_info);

    // 复制数据到设备
    cudaMemcpy(d_A, h_A, size_A, cudaMemcpyHostToDevice);
    cudaMemcpy(d_b, h_b, size_b, cudaMemcpyHostToDevice);

    // 配置核函数参数
    dim3 blockDim(n);  // 每个块使用n个线程
    dim3 gridDim(num_systems);  // 每个系统一个块

    // 启动核函数
    gaussEliminationKernel<<<gridDim, blockDim>>>(d_A, d_b, d_x, d_info, n, num_systems);

    // 检查核函数执行错误
    cudaError_t err = cudaGetLastError();
    if (err != cudaSuccess) {
        std::cerr << "Kernel launch failed: " << cudaGetErrorString(err) << std::endl;
        return;
    }

    // 复制结果回主机
    cudaMemcpy(h_x, d_x, size_x, cudaMemcpyDeviceToHost);
    cudaMemcpy(h_info, d_info, size_info, cudaMemcpyDeviceToHost);

    // 释放设备内存
    cudaFree(d_A);
    cudaFree(d_b);
    cudaFree(d_x);
    cudaFree(d_info);
}

// 示例用法
int main() {
    const int n = 69;  // 方程组维度，可修改为任意大小
    const int num_systems = 10;  // 要求解的方程组数量

    // 分配主机内存
    real *h_A = new real[num_systems * n * n];
    real *h_b = new real[num_systems * n];
    real *h_x = new real[num_systems * n];
    int *h_info = new int[num_systems];

    // 初始化数据（这里只是示例，实际应用中应替换为真实数据）
    for (int s = 0; s < num_systems; ++s) {
        for (int i = 0; i < n; ++i) {
            // 创建一个对角占优矩阵（确保有解）
            for (int j = 0; j < n; ++j) {
                h_A[s * n * n + i * n + j] = (i == j) ? n * 1.0 : 1.0;
            }
            h_b[s * n + i] = i + 1.0;  // 简单的右侧向量
        }
    }

    // 求解方程组
    solveSystems(h_A, h_b, h_x, h_info, n, num_systems);

    // 检查结果
    for (int s = 0; s < num_systems; ++s) {
        if (h_info[s] == 0) {
            std::cout << "方程组 " << s << " 求解成功" << std::endl;
            // 可以在这里添加结果验证代码
        } else {
            std::cout << "方程组 " << s << " 求解失败，信息码: " << h_info[s] << std::endl;
        }
    }

    // 释放主机内存
    delete[] h_A;
    delete[] h_b;
    delete[] h_x;
    delete[] h_info;

    return 0;
}
