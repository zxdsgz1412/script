! Fortran solve69
! Fortran subroutine for solving a 69x69 system with partial pivoting.
! Original txt: solver.txt

! --------------------------------------------------------------------
! 独立子程序： solve69
! 功能：用带部分主元的高斯消去法求解 69x69 线性方程组 A*x = b
! 说明：
!   - 将 A, b 作为输入（子程序内部会复制到工作数组，不修改调用者的 A,b）
!   - 返回解向量 x（长度 69）和 info（0 成功；>0 表示第 info 列主元近似为 0）
! 使用方式示例（在你的主程序中）：
!   real(kind=dp) :: A(69,69), b(69), x(69)
!   integer :: info
!   ! ... 填 A, b ...
!   call solve69(A, b, x, info)
! --------------------------------------------------------------------
subroutine solve69(A, b, x, info)
  implicit none
  integer, parameter :: n = 69
  integer, parameter :: dp = selected_real_kind(15, 307)
  integer, intent(out) :: info
  real(kind=dp), intent(in)  :: A(n,n)
  real(kind=dp), intent(in)  :: b(n)
  real(kind=dp), intent(out) :: x(n)

  ! 局部工作数组（复制输入以免修改调用者数据）
  real(kind=dp) :: AA(n,n)
  real(kind=dp) :: bb(n)
  integer :: i, j, k, piv_row
  real(kind=dp) :: maxval, factor, tol

  ! 复制
  AA = A
  bb = b
  info = 0

  ! 容错阈值（可按需要调整）
  tol = 1.0e-14_dp

  ! 高斯消去（部分主元，行交换）
  do i = 1, n-1
    piv_row = i
    maxval = abs(AA(i,i))
    do k = i+1, n
      if (abs(AA(k,i)) > maxval) then
        maxval = abs(AA(k,i))
        piv_row = k
      end if
    end do

    if (maxval <= tol) then
      info = i
      return
    end if

    if (piv_row /= i) then
      do j = 1, n
        factor = AA(i,j)
        AA(i,j) = AA(piv_row,j)
        AA(piv_row,j) = factor
      end do
      factor = bb(i)
      bb(i) = bb(piv_row)
      bb(piv_row) = factor
    end if

    do j = i+1, n
      factor = AA(j,i) / AA(i,i)
      if (factor /= 0.0_dp) then
        AA(j,i) = 0.0_dp
        if (i < n) AA(j,i+1:n) = AA(j,i+1:n) - factor * AA(i,i+1:n)
        bb(j) = bb(j) - factor * bb(i)
      end if
    end do
  end do

  ! 检查最后一个主元
  if (abs(AA(n,n)) <= tol) then
    info = n
    return
  end if

  ! 回代
  x = 0.0_dp
  do i = n, 1, -1
    factor = bb(i)
    if (i < n) factor = factor - sum(AA(i,i+1:n) * x(i+1:n))
    x(i) = factor / AA(i,i)
  end do

  info = 0
end subroutine solve69
