// Batched Gaussian kernel
// CUDA kernel for solving one dense linear system per block.
// Original txt: cuda.txt

// 核函数：每个 block 求解一个 69×69 系统
// 输入：dev_A, dev_b，输出：dev_x
// n: 方程组大小 (69)，num_systems: 系统数量
// info_out: 可选，存储每个系统的失败信息（0表示成功）
__global__
void kernel_solve_batched(const double* __restrict__ dev_A,
                          const double* __restrict__ dev_b,
                          double* __restrict__ dev_x,
                          int num_systems,
                          int n,
                          int* __restrict__ info_out)
{
    int sys = blockIdx.x;
    if (sys >= num_systems) return;
    int tx = threadIdx.x;
    int tcount = blockDim.x;

    const double* A_sys = dev_A + (size_t)sys * n * n;
    const double* b_sys = dev_b + (size_t)sys * n;
    double* x_sys = dev_x + (size_t)sys * n;

    extern __shared__ double sdata[];
    size_t aug_elems = (size_t)n * (n + 1);
    double* s_aug = sdata;
    double* sabs = s_aug + aug_elems;
    int* sidx = reinterpret_cast<int*>(sabs + tcount);

    // 将增广矩阵拷到 shared memory
    for (size_t idx = tx; idx < aug_elems; idx += tcount) {
        size_t row = idx / (n + 1);
        size_t col = idx % (n + 1);
        s_aug[idx] = (col < (size_t)n) ? A_sys[row * n + col] : b_sys[row];
    }
    __syncthreads();

    if (tx == 0) info_out[sys] = 0;
    __syncthreads();

    // 高斯消去（部分主元）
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

        for (int off = tcount >> 1; off > 0; off >>= 1) {
            if (tx < off) {
                if (sabs[tx + off] > sabs[tx]) { sabs[tx] = sabs[tx + off]; sidx[tx] = sidx[tx + off]; }
            }
            __syncthreads();
        }

        int pivot_row = sidx[0];
        if (tx == 0 && (pivot_row == -1 || sabs[0] == 0.0)) info_out[sys] = k + 1;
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
        for (int j = tx + k; j < n + 1; j += tcount) s_aug[k * (n + 1) + j] /= pivot;
        __syncthreads();

        for (int i = k + 1 + tx; i < n; i += tcount) {
            double factor = s_aug[i * (n + 1) + k];
            for (int j = k; j < n + 1; ++j) s_aug[i * (n + 1) + j] -= factor * s_aug[k * (n + 1) + j];
        }
        __syncthreads();
    }

    // 回代，由 thread 0 完成
    if (tx == 0) {
        double x_local[69];
        for (int i = n - 1; i >= 0; --i) {
            double s = s_aug[i * (n + 1) + n];
            for (int j = i + 1; j < n; ++j) s -= s_aug[i * (n + 1) + j] * x_local[j];
            x_local[i] = s / s_aug[i * (n + 1) + i];
        }
        for (int i = 0; i < n; ++i) x_sys[i] = x_local[i];
    }
}
