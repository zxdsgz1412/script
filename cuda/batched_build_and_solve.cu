// Batched build and solve demo
// Build matrices and solve batched systems with CUDA.
// Original txt: solver_cuda.txt

// batched_build_and_solve.cu
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <cuda_runtime.h>

#define N 69
#define THREADS 128   // block 内线程数

#define CUDA_CHECK(call) \
do { \
    cudaError_t e = (call); \
    if (e != cudaSuccess) { \
        fprintf(stderr, "CUDA ERROR %s:%d: %s\n", __FILE__, __LINE__, cudaGetErrorString(e)); \
        exit(EXIT_FAILURE); \
    } \
} while (0)

// 核函数：每个 block 处理一个 n x n 的系统（增广矩阵放入共享内存）
__global__
void batched_gauss_kernel(const double* __restrict__ A_all,
                          const double* __restrict__ b_all,
                          double* __restrict__ x_all,
                          int num_systems,
                          int n,
                          int* __restrict__ info_out)
{
    int sys = blockIdx.x;
    if (sys >= num_systems) return;
    int tx = threadIdx.x;
    int tcount = blockDim.x;

    const double* A_sys = A_all + (size_t)sys * n * n;
    const double* b_sys = b_all + (size_t)sys * n;
    double* x_sys = x_all + (size_t)sys * n;

    extern __shared__ double sdata[]; // dynamic shared memory (double)
    size_t aug_elems = (size_t)n * (n + 1); // elements of augmented matrix
    double* s_aug = sdata;                  // length aug_elems
    double* sabs = s_aug + aug_elems;      // length tcount (double)
    int* sidx = reinterpret_cast<int*>(sabs + tcount); // length tcount (int)

    // copy A and b into shared augmented matrix
    for (size_t idx = tx; idx < aug_elems; idx += tcount) {
        size_t row = idx / (n + 1);
        size_t col = idx % (n + 1);
        if (col < (size_t)n) s_aug[idx] = A_sys[row * n + col];
        else s_aug[idx] = b_sys[row];
    }
    __syncthreads();

    if (tx == 0) info_out[sys] = 0;
    __syncthreads();

    // Gaussian elimination with partial pivoting
    for (int k = 0; k < n; ++k) {
        double local_max = 0.0;
        int local_idx = -1;
        for (int r = k + tx; r < n; r += tcount) {
            double val = fabs(s_aug[r * (n + 1) + k]);
            if (val > local_max) { local_max = val; local_idx = r; }
        }
        sabs[tx] = local_max;
        sidx[tx] = local_idx;
        __syncthreads();

        for (int offset = tcount >> 1; offset > 0; offset >>= 1) {
            if (tx < offset) {
                if (sabs[tx + offset] > sabs[tx]) {
                    sabs[tx] = sabs[tx + offset];
                    sidx[tx] = sidx[tx + offset];
                }
            }
            __syncthreads();
        }

        int pivot_row = sidx[0];
        double pivot_val = sabs[0];
        if (tx == 0) {
            if (pivot_row == -1 || pivot_val == 0.0) info_out[sys] = k + 1;
        }
        __syncthreads();
        if (info_out[sys] != 0) return;

        if (pivot_row != k) {
            for (int j = tx; j < n + 1; j += tcount) {
                double tmp = s_aug[k * (n + 1) + j];
                s_aug[k * (n + 1) + j] = s_aug[pivot_row * (n + 1) + j];
                s_aug[pivot_row * (n + 1) + j] = tmp;
            }
        }
        __syncthreads();

        double pivot = s_aug[k * (n + 1) + k];
        if (pivot == 0.0) {
            if (tx == 0) info_out[sys] = k + 1;
            return;
        }
        for (int j = tx + k; j < n + 1; j += tcount) {
            s_aug[k * (n + 1) + j] /= pivot;
        }
        __syncthreads();

        for (int i = k + 1 + tx; i < n; i += tcount) {
            double factor = s_aug[i * (n + 1) + k];
            if (factor != 0.0) {
                for (int j = k; j < n + 1; ++j) {
                    s_aug[i * (n + 1) + j] -= factor * s_aug[k * (n + 1) + j];
                }
            }
        }
        __syncthreads();
    }

    // 回代由线程0完成
    if (tx == 0) {
        double x_local[N]; // N small so ok on stack
        for (int i = n - 1; i >= 0; --i) {
            double s = s_aug[i * (n + 1) + n];
            for (int j = i + 1; j < n; ++j) s -= s_aug[i * (n + 1) + j] * x_local[j];
            double diag = s_aug[i * (n + 1) + i];
            if (fabs(diag) < 1e-18) {
                info_out[sys] = i + 1;
                x_local[i] = 0.0;
            } else x_local[i] = s / diag;
        }
        for (int i = 0; i < n; ++i) x_sys[i] = x_local[i];
    }
}

// 主机包装函数：在主机端构建矩阵并调用核函数
// 参数说明：
//   num_systems - 要求解的系统数量
//   return_host_x - 是否把解拷回主机并打印检查（true: 拷回；false: 保留在设备，仅打印 info）
void build_and_solve_batched_systems(int num_systems, bool return_host_x)
{
    int n = N;
    size_t Asz_elems = (size_t)num_systems * n * n;
    size_t bsz_elems = (size_t)num_systems * n;
    size_t Asz = Asz_elems * sizeof(double);
    size_t Bsz = bsz_elems * sizeof(double);
    size_t Xsz = bsz_elems * sizeof(double);

    // 在主机上分配并构建 A 和 b（这里示例：A = 2*I, b = [1..n] + s）
    double* host_A = (double*)malloc(Asz);
    double* host_b = (double*)malloc(Bsz);
    double* host_x = nullptr;
    if (return_host_x) host_x = (double*)malloc(Xsz);

    if (!host_A || !host_b || (return_host_x && !host_x)) {
        fprintf(stderr, "Host memory allocation failed\n");
        exit(EXIT_FAILURE);
    }

    // 构造逻辑：你可以在此替换为任意构造方式
    for (int s = 0; s < num_systems; ++s) {
        for (int i = 0; i < n; ++i) {
            for (int j = 0; j < n; ++j) {
                // 示例：对角为 2.0，非对角为 0.0
                host_A[(size_t)s * n * n + i * n + j] = (i == j) ? 2.0 : 0.0;
            }
            // RHS：以系统索引作偏移，方便测试
            host_b[(size_t)s * n + i] = (double)(i + 1 + s);
        }
    }

    // 设备端分配并拷贝
    double *dev_A = nullptr, *dev_b = nullptr, *dev_x = nullptr;
    int *dev_info = nullptr;
    CUDA_CHECK(cudaMalloc(&dev_A, Asz));
    CUDA_CHECK(cudaMalloc(&dev_b, Bsz));
    CUDA_CHECK(cudaMalloc(&dev_x, Xsz));
    CUDA_CHECK(cudaMalloc(&dev_info, num_systems * sizeof(int)));

    CUDA_CHECK(cudaMemcpy(dev_A, host_A, Asz, cudaMemcpyHostToDevice));
    CUDA_CHECK(cudaMemcpy(dev_b, host_b, Bsz, cudaMemcpyHostToDevice));
    CUDA_CHECK(cudaMemset(dev_x, 0, Xsz));
    CUDA_CHECK(cudaMemset(dev_info, 0, num_systems * sizeof(int)));

    // 启动参数
    dim3 grid(num_systems, 1, 1);
    dim3 block(THREADS, 1, 1);
    size_t aug_elems = (size_t)n * (n + 1);
    size_t shared_bytes = sizeof(double) * (aug_elems + THREADS) + sizeof(int) * THREADS;

    // 可选：检查设备 shared memory 是否足够
    int device; CUDA_CHECK(cudaGetDevice(&device));
    cudaDeviceProp prop; CUDA_CHECK(cudaGetDeviceProperties(&prop, device));
    if (shared_bytes > (size_t)prop.sharedMemPerBlock) {
        fprintf(stderr, "Warning: required shared memory %zu > device limit %zu. Kernel may fail.\n",
                shared_bytes, (size_t)prop.sharedMemPerBlock);
    }

    batched_gauss_kernel<<<grid, block, shared_bytes>>>(dev_A, dev_b, dev_x, num_systems, n, dev_info);
    CUDA_CHECK(cudaGetLastError());
    CUDA_CHECK(cudaDeviceSynchronize());

    // 取回 info，且根据 return_host_x 决定是否把解拷回主机
    int* host_info = (int*)malloc(num_systems * sizeof(int));
    CUDA_CHECK(cudaMemcpy(host_info, dev_info, num_systems * sizeof(int), cudaMemcpyDeviceToHost));
    if (return_host_x) CUDA_CHECK(cudaMemcpy(host_x, dev_x, Xsz, cudaMemcpyDeviceToHost));

    // 打印结果示例
    for (int s = 0; s < num_systems; ++s) {
        if (host_info[s] != 0) {
            printf("System %d: pivot failure at column %d\n", s, host_info[s]);
        } else {
            printf("System %d: solved successfully", s);
            if (return_host_x) {
                printf(", x[0..4] = ");
                for (int i = 0; i < 5; ++i) printf("%g ", host_x[s * n + i]);
            }
            printf("\n");
        }
    }

    // 释放
    free(host_A);
    free(host_b);
    if (host_x) free(host_x);
    free(host_info);
    CUDA_CHECK(cudaFree(dev_A));
    CUDA_CHECK(cudaFree(dev_b));
    CUDA_CHECK(cudaFree(dev_x));
    CUDA_CHECK(cudaFree(dev_info));
}

// main：示例调用
int main() {
    int num_systems = 8;            // 你要解的系统数量（示例 8）
    bool return_host_x = true;      // 是否把解拷回主机并打印（true/false）
    build_and_solve_batched_systems(num_systems, return_host_x);
    return 0;
}
