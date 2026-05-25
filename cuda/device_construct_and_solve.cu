// Device construct and solve demo
// Construct and solve fixed 69x69 systems on device.
// Original txt: solver_cuda_1.txt

// device_construct_and_solve.cu
// Demonstration: build matrices on device (from device arrays) and solve them on device.
// N = 69 fixed. Each block handles one system. Solutions written directly to user-provided dev_x.

#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <cuda_runtime.h>

#define N 69
#define THREADS 128

#define CUDA_CHECK(call) \
do { \
    cudaError_t e = (call); \
    if (e != cudaSuccess) { \
        fprintf(stderr, "CUDA ERROR %s:%d: %s\n", __FILE__, __LINE__, cudaGetErrorString(e)); \
        exit(EXIT_FAILURE); \
    } \
} while (0)

// Kernel variant A: read full A_all and b_all from device global memory, copy into shared (per-block) and solve.
// A_all layout: num_systems * n * n (row-major per system)
// b_all layout: num_systems * n
__global__
void kernel_solve_from_device_A(const double* __restrict__ A_all,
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

    extern __shared__ double sdata[]; // layout: [aug_elems doubles] [tcount doubles] [tcount ints (via reinterpret)]
    size_t aug_elems = (size_t)n * (n + 1);
    double* s_aug = sdata;
    double* sabs = s_aug + aug_elems;
    int* sidx = reinterpret_cast<int*>(sabs + tcount);

    // copy A_sys and b_sys from global into shared augmented matrix
    for (size_t idx = tx; idx < aug_elems; idx += tcount) {
        size_t row = idx / (n + 1);
        size_t col = idx % (n + 1);
        if (col < (size_t)n) s_aug[idx] = A_sys[row * n + col];
        else s_aug[idx] = b_sys[row];
    }
    __syncthreads();

    if (tx == 0) info_out[sys] = 0;
    __syncthreads();

    // Gaussian elimination with partial pivot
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
                if (sabs[tx + off] > sabs[tx]) {
                    sabs[tx] = sabs[tx + off];
                    sidx[tx] = sidx[tx + off];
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

    // back substitution by thread 0
    if (tx == 0) {
        double x_local[N];
        for (int i = n - 1; i >= 0; --i) {
            double s = s_aug[i * (n + 1) + n];
            for (int j = i + 1; j < n; ++j) s -= s_aug[i * (n + 1) + j] * x_local[j];
            double diag = s_aug[i * (n + 1) + i];
            if (fabs(diag) < 1e-18) { info_out[sys] = i + 1; x_local[i] = 0.0; }
            else x_local[i] = s / diag;
        }
        for (int i = 0; i < n; ++i) x_sys[i] = x_local[i];
    }
}

// Kernel variant B: construct A and b on device from per-system parameter arrays (dev_params_*), then solve.
// Example construction rule (for demo):
//    A[i,i] = param_scale * (1.0 + i*param_mul) + 1.0
//    A[i,j!=i] = small_offdiag (or 0.0)
//    b[i] = param_rhs_offset + (i+1)
// Replace the construction logic with whatever formula you need.
__global__
void kernel_construct_from_params_and_solve(const double* __restrict__ param_scale, // length num_systems
                                            const double* __restrict__ param_mul,   // length num_systems
                                            const double* __restrict__ param_rhs_offset, // length num_systems
                                            double* __restrict__ x_all,
                                            int num_systems,
                                            int n,
                                            int* __restrict__ info_out)
{
    int sys = blockIdx.x;
    if (sys >= num_systems) return;
    int tx = threadIdx.x;
    int tcount = blockDim.x;

    double* x_sys = x_all + (size_t)sys * n;

    extern __shared__ double sdata[];
    size_t aug_elems = (size_t)n * (n + 1);
    double* s_aug = sdata;
    double* sabs = s_aug + aug_elems;
    int* sidx = reinterpret_cast<int*>(sabs + tcount);

    // read parameters for this system (from device arrays)
    double scale = param_scale[sys];
    double mul = param_mul[sys];
    double rhs_off = param_rhs_offset[sys];

    // construct A and b in shared augmented matrix
    // example: diagonal = scale*(1 + i*mul) + 1.0, off-diag = 0.0 (diagonal-dominant)
    for (size_t idx = tx; idx < aug_elems; idx += tcount) {
        size_t row = idx / (n + 1);
        size_t col = idx % (n + 1);
        if (col < (size_t)n) {
            if (row == col) s_aug[idx] = scale * (1.0 + row * mul) + 1.0;
            else s_aug[idx] = 0.0; // you can set off-diagonals to some pattern
        } else {
            s_aug[idx] = rhs_off + (double)(row + 1);
        }
    }
    __syncthreads();

    if (tx == 0) info_out[sys] = 0;
    __syncthreads();

    // same solve routine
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
                if (sabs[tx + off] > sabs[tx]) {
                    sabs[tx] = sabs[tx + off];
                    sidx[tx] = sidx[tx + off];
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

    if (tx == 0) {
        double x_local[N];
        for (int i = n - 1; i >= 0; --i) {
            double s = s_aug[i * (n + 1) + n];
            for (int j = i + 1; j < n; ++j) s -= s_aug[i * (n + 1) + j] * x_local[j];
            double diag = s_aug[i * (n + 1) + i];
            if (fabs(diag) < 1e-18) { info_out[sys] = i + 1; x_local[i] = 0.0; }
            else x_local[i] = s / diag;
        }
        for (int i = 0; i < n; ++i) x_sys[i] = x_local[i];
    }
}

// ---------------- host wrapper and demo main ----------------
int main() {
    int num_systems = 8; // example
    int n = N;
    size_t Xsz = (size_t)num_systems * n * sizeof(double);
    double* host_x = (double*)malloc(Xsz);
    if (!host_x) { fprintf(stderr, "host_x alloc failed\n"); return -1; }

    // User allocates dev_x and will receive solutions there
    double* dev_x = nullptr;
    CUDA_CHECK(cudaMalloc(&dev_x, Xsz));
    CUDA_CHECK(cudaMemset(dev_x, 0, Xsz));

    // Prepare device data for variant A: full A and b on device
    size_t Asz = (size_t)num_systems * n * n * sizeof(double);
    size_t Bsz = (size_t)num_systems * n * sizeof(double);
    double* host_A = (double*)malloc(Asz);
    double* host_b = (double*)malloc(Bsz);
    if (!host_A || !host_b) { fprintf(stderr, "host A/b alloc failed\n"); return -1; }

    // fill host_A / host_b with example matrices (diagonal dominant for safety)
    for (int s = 0; s < num_systems; ++s) {
        for (int i = 0; i < n; ++i) {
            for (int j = 0; j < n; ++j) {
                host_A[(size_t)s*n*n + i*n + j] = (i == j) ? 3.0 + 0.01 * s : 0.001 * ( (i + j + s) % 5 );
            }
            host_b[(size_t)s*n + i] = 1.0 + i + 0.1 * s;
        }
    }
    double* dev_A = nullptr;
    double* dev_b = nullptr;
    CUDA_CHECK(cudaMalloc(&dev_A, Asz));
    CUDA_CHECK(cudaMalloc(&dev_b, Bsz));
    CUDA_CHECK(cudaMemcpy(dev_A, host_A, Asz, cudaMemcpyHostToDevice));
    CUDA_CHECK(cudaMemcpy(dev_b, host_b, Bsz, cudaMemcpyHostToDevice));

    // Prepare device parameter arrays for variant B: param_scale, param_mul, param_rhs_offset
    double* host_scale = (double*)malloc(num_systems * sizeof(double));
    double* host_mul = (double*)malloc(num_systems * sizeof(double));
    double* host_rhs_off = (double*)malloc(num_systems * sizeof(double));
    for (int s = 0; s < num_systems; ++s) {
        host_scale[s] = 1.0 + 0.1 * s;
        host_mul[s] = 0.01 * (s + 1);
        host_rhs_off[s] = 0.5 * s;
    }
    double* dev_scale = nullptr;
    double* dev_mul = nullptr;
    double* dev_rhs_off = nullptr;
    CUDA_CHECK(cudaMalloc(&dev_scale, num_systems * sizeof(double)));
    CUDA_CHECK(cudaMalloc(&dev_mul, num_systems * sizeof(double)));
    CUDA_CHECK(cudaMalloc(&dev_rhs_off, num_systems * sizeof(double)));
    CUDA_CHECK(cudaMemcpy(dev_scale, host_scale, num_systems * sizeof(double), cudaMemcpyHostToDevice));
    CUDA_CHECK(cudaMemcpy(dev_mul, host_mul, num_systems * sizeof(double), cudaMemcpyHostToDevice));
    CUDA_CHECK(cudaMemcpy(dev_rhs_off, host_rhs_off, num_systems * sizeof(double), cudaMemcpyHostToDevice));

    // device info array
    int* dev_info = nullptr;
    CUDA_CHECK(cudaMalloc(&dev_info, num_systems * sizeof(int)));
    CUDA_CHECK(cudaMemset(dev_info, 0, num_systems * sizeof(int)));

    // Launch variant A: use device A and b (already on device)
    {
        dim3 grid(num_systems);
        dim3 block(THREADS);
        size_t aug_elems = (size_t)n * (n + 1);
        size_t shared_bytes = sizeof(double) * (aug_elems + THREADS) + sizeof(int) * THREADS;
        // optional check
        cudaDeviceProp prop; int dev; cudaGetDevice(&dev); cudaGetDeviceProperties(&prop, dev);
        if (shared_bytes > (size_t)prop.sharedMemPerBlock) {
            fprintf(stderr, "Warning: shared memory required %zu > device limit %zu\n", shared_bytes, (size_t)prop.sharedMemPerBlock);
        }

        kernel_solve_from_device_A<<<grid, block, shared_bytes>>>(dev_A, dev_b, dev_x, num_systems, n, dev_info);
        CUDA_CHECK(cudaGetLastError());
        CUDA_CHECK(cudaDeviceSynchronize());

        // copy back results and info
        CUDA_CHECK(cudaMemcpy(host_x, dev_x, Xsz, cudaMemcpyDeviceToHost));
        int* host_info = (int*)malloc(num_systems * sizeof(int));
        CUDA_CHECK(cudaMemcpy(host_info, dev_info, num_systems * sizeof(int), cudaMemcpyDeviceToHost));
        for (int s = 0; s < num_systems; ++s) {
            if (host_info[s] != 0) printf("Variant A: system %d pivot fail at col %d\n", s, host_info[s]);
        }
        // print first 4 entries of first system as example
        printf("Variant A: system 0 x[0..3] = ");
        for (int i = 0; i < 4; ++i) printf("%g ", host_x[i]);
        printf("\n");
        free(host_info);
    }

    // Reset dev_x to zero for next variant
    CUDA_CHECK(cudaMemset(dev_x, 0, Xsz));
    CUDA_CHECK(cudaMemset(dev_info, 0, num_systems * sizeof(int)));

    // Launch variant B: construct from device params and solve entirely on device
    {
        dim3 grid(num_systems);
        dim3 block(THREADS);
        size_t aug_elems = (size_t)n * (n + 1);
        size_t shared_bytes = sizeof(double) * (aug_elems + THREADS) + sizeof(int) * THREADS;

        kernel_construct_from_params_and_solve<<<grid, block, shared_bytes>>>(dev_scale, dev_mul, dev_rhs_off, dev_x, num_systems, n, dev_info);
        CUDA_CHECK(cudaGetLastError());
        CUDA_CHECK(cudaDeviceSynchronize());

        CUDA_CHECK(cudaMemcpy(host_x, dev_x, Xsz, cudaMemcpyDeviceToHost));
        int* host_info = (int*)malloc(num_systems * sizeof(int));
        CUDA_CHECK(cudaMemcpy(host_info, dev_info, num_systems * sizeof(int), cudaMemcpyDeviceToHost));
        for (int s = 0; s < num_systems; ++s) {
            if (host_info[s] != 0) printf("Variant B: system %d pivot fail at col %d\n", s, host_info[s]);
        }
        printf("Variant B: system 0 x[0..3] = ");
        for (int i = 0; i < 4; ++i) printf("%g ", host_x[i]);
        printf("\n");
        free(host_info);
    }

    // cleanup
    CUDA_CHECK(cudaFree(dev_A));
    CUDA_CHECK(cudaFree(dev_b));
    CUDA_CHECK(cudaFree(dev_scale));
    CUDA_CHECK(cudaFree(dev_mul));
    CUDA_CHECK(cudaFree(dev_rhs_off));
    CUDA_CHECK(cudaFree(dev_x));
    CUDA_CHECK(cudaFree(dev_info));
    free(host_A);
    free(host_b);
    free(host_x);
    free(host_scale);
    free(host_mul);
    free(host_rhs_off);

    return 0;
}
