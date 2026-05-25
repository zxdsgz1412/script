// Batched matrix solver kernel
// Replacement CUDA kernel for 69x69 row-major batched systems.
// Original txt: matrix.txt

// Replace your old kernel with this one.
// Each block solves one 69x69 system. Assumes dev_A layout: num_systems * n * n (row-major per system),
// dev_b: num_systems * n, dev_x: num_systems * n, dev_info: num_systems ints (optional).
#include <stdint.h>

__global__
void kernel_solve_batched_double(double* dev_A, double* dev_b, double* dev_x,
                                 int num_systems, int n, int* dev_info)
{
    int sys = blockIdx.x;
    if (sys >= num_systems) return;

    int tx = threadIdx.x;
    int tcount = blockDim.x;

    // compute per-system pointers
    double* A_sys = dev_A + (size_t)sys * n * n;
    double* b_sys = dev_b + (size_t)sys * n;
    double* x_sys = dev_x + (size_t)sys * n;

    // Shared memory layout (bytes):
    // [ aug_elems * sizeof(double) ]  -- augmented matrix (n*(n+1) doubles)
    // [ tcount * sizeof(double) ]    -- reduction values (sabs)
    // [ tcount * sizeof(int) ]       -- reduction indices (sidx)
    extern __shared__ unsigned char shm[]; // byte-addressable shared memory
    size_t aug_elems = (size_t)n * (n + 1);
    size_t bytes_aug = aug_elems * sizeof(double);
    size_t bytes_sabs = (size_t)tcount * sizeof(double);
    size_t bytes_sidx = (size_t)tcount * sizeof(int);

    // pointers into shared memory (properly offset in bytes)
    double* s_aug = reinterpret_cast<double*>(shm);                        // bytes [0 .. bytes_aug)
    double* sabs  = reinterpret_cast<double*>(shm + bytes_aug);           // bytes [bytes_aug .. bytes_aug+bytes_sabs)
    int*    sidx  = reinterpret_cast<int*>(   shm + bytes_aug + bytes_sabs); // bytes [.. + bytes_sidx)

    // 1) copy A_sys and b_sys into s_aug (shared)
    for (size_t idx = tx; idx < aug_elems; idx += tcount) {
        size_t row = idx / (n + 1);
        size_t col = idx % (n + 1);
        if (col < (size_t)n) {
            s_aug[idx] = A_sys[row * n + col];
        } else {
            s_aug[idx] = b_sys[row];
        }
    }
    __syncthreads();

    if (tx == 0 && dev_info) dev_info[sys] = 0;
    __syncthreads();

    const double EPS = 1e-18;

    // 2) Gaussian elimination with partial pivoting
    for (int k = 0; k < n; ++k) {
        // each thread finds local max in column k
        double local_max = 0.0;
        int local_idx = -1;
        for (int r = k + tx; r < n; r += tcount) {
            double v = fabs(s_aug[r * (n + 1) + k]);
            if (v > local_max) { local_max = v; local_idx = r; }
        }
        sabs[tx] = local_max;
        sidx[tx] = local_idx;
        __syncthreads();

        // parallel reduction to find global max and index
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
        double pivot_abs = sabs[0];

        if (tx == 0) {
            if (pivot_row == -1 || pivot_abs <= EPS) {
                if (dev_info) dev_info[sys] = k + 1; // 1-based fail index
            }
        }
        __syncthreads();
        if (dev_info && dev_info[sys] != 0) return;

        // swap rows k and pivot_row (if needed)
        if (pivot_row != k) {
            for (int j = tx; j < n + 1; j += tcount) {
                double tmp = s_aug[k * (n + 1) + j];
                s_aug[k * (n + 1) + j] = s_aug[pivot_row * (n + 1) + j];
                s_aug[pivot_row * (n + 1) + j] = tmp;
            }
        }
        __syncthreads();

        // get pivot and check again (safety)
        double pivot = s_aug[k * (n + 1) + k];
        if (fabs(pivot) <= EPS) {
            if (tx == 0 && dev_info) dev_info[sys] = k + 1;
            return;
        }

        // normalize pivot row (from col k to n)
        for (int j = tx + k; j < n + 1; j += tcount) {
            s_aug[k * (n + 1) + j] /= pivot;
        }
        __syncthreads();

        // eliminate rows below
        for (int i = k + 1 + tx; i < n; i += tcount) {
            double factor = s_aug[i * (n + 1) + k];
            if (factor != 0.0) {
                // perform column updates sequentially for this row
                for (int j = k; j < n + 1; ++j) {
                    s_aug[i * (n + 1) + j] -= factor * s_aug[k * (n + 1) + j];
                }
            }
        }
        __syncthreads();
    }

    // 3) back substitution by thread 0
    if (tx == 0) {
        double x_local[/*69*/ 69];
        for (int i = n - 1; i >= 0; --i) {
            double s = s_aug[i * (n + 1) + n];
            for (int j = i + 1; j < n; ++j) s -= s_aug[i * (n + 1) + j] * x_local[j];
            double diag = s_aug[i * (n + 1) + i];
            if (fabs(diag) <= EPS) {
                if (dev_info) dev_info[sys] = i + 1;
                x_local[i] = 0.0;
            } else {
                x_local[i] = s / diag;
            }
        }
        // write solution back to global memory
        for (int i = 0; i < n; ++i) x_sys[i] = x_local[i];
    }
}



int n = 69;
int threads = 128; // blockDim.x
size_t aug_elems = (size_t)n * (n + 1); // 69*70 = 4830
size_t shared_bytes = aug_elems * sizeof(double)        // aug matrix
                    + threads * sizeof(double)          // sabs
                    + threads * sizeof(int);            // sidx

// check device limit (recommended)
int dev; cudaGetDevice(&dev);
cudaDeviceProp prop; cudaGetDeviceProperties(&prop, dev);
if (shared_bytes > (size_t)prop.sharedMemPerBlock) {
    fprintf(stderr, "Required shared mem %zu > device limit %zu\n", shared_bytes, (size_t)prop.sharedMemPerBlock);
}

// launch
dim3 grid(num_systems);
dim3 block(threads);
kernel_solve_batched_double<<<grid, block, shared_bytes>>>(dev_A, dev_b, dev_x, num_systems, n, dev_info);
cudaDeviceSynchronize();
