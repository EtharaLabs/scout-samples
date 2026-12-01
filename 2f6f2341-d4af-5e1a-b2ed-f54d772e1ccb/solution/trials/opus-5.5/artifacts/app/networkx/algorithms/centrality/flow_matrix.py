# Helpers for current-flow betweenness and current-flow closeness
# Lazy computations for inverse Laplacian and flow-matrix rows.
import networkx as nx


@nx._dispatchable(edge_attrs="weight")
def flow_matrix_row(G, weight=None, dtype=float, solver="lu"):
    # Generate a row of the current-flow matrix
    import numpy as np

    solvername = {
        "full": FullInverseLaplacian,
        "lu": SuperLUInverseLaplacian,
        "cg": CGInverseLaplacian,
    }
    n = G.number_of_nodes()
    L = nx.laplacian_matrix(G, nodelist=range(n), weight=weight).asformat("csc")
    L = L.astype(dtype)
    C = solvername[solver](L, dtype=dtype)  # initialize solver
    w = C.w  # w is the Laplacian matrix width
    # row-by-row flow matrix
    for u, v in sorted(sorted((u, v)) for u, v in G.edges()):
        B = np.zeros(w, dtype=dtype)
        c = G[u][v].get(weight, 1.0)
        B[u % w] = c
        B[v % w] = -c
        # get only the rows needed in the inverse laplacian
        # and multiply to get the flow matrix row
        row = B @ C.get_rows(u, v)
        yield row, (u, v)


# Class to compute the inverse laplacian only for specified rows
# Allows computation of the current-flow matrix without storing entire
# inverse laplacian matrix
class InverseLaplacian:
    def __init__(self, L, width=None, dtype=None):
        global np
        import numpy as np

        (n, n) = L.shape
        self.dtype = dtype
        self.n = n
        if width is None:
            self.w = self.width(L)
        else:
            self.w = width
        self.C = np.zeros((self.w, n), dtype=dtype)
        self.L1 = L[1:, 1:]
        self.init_solver(L)

    def init_solver(self, L):
        pass

    def solve(self, r):
        raise nx.NetworkXError("Implement solver")

    def solve_inverse(self, r):
        raise nx.NetworkXError("Implement solver")

    def get_rows(self, r1, r2):
        for r in range(r1, r2 + 1):
            self.C[r % self.w, 1:] = self.solve_inverse(r)
        return self.C

    def get_row(self, r):
        self.C[r % self.w, 1:] = self.solve_inverse(r)
        return self.C[r % self.w]

    def width(self, L):
        m = 0
        for i, row in enumerate(L):
            w = 0
            y = np.nonzero(row)[-1]
            if len(y) > 0:
                v = y - i
                w = v.max() - v.min() + 1
                m = max(w, m)
        return m


class FullInverseLaplacian(InverseLaplacian):
    def init_solver(self, L):
        self.IL = np.zeros(L.shape, dtype=self.dtype)
        self.IL[1:, 1:] = np.linalg.inv(self.L1.todense())

    def solve(self, rhs):
        s = np.zeros(rhs.shape, dtype=self.dtype)
        s = self.IL @ rhs
        return s

    def solve_inverse(self, r):
        return self.IL[r, 1:]


class SuperLUInverseLaplacian(InverseLaplacian):
    def init_solver(self, L):
        import scipy as sp

        self.lusolve = sp.sparse.linalg.factorized(self.L1.tocsc())

    def solve_inverse(self, r):
        rhs = np.zeros(self.n, dtype=self.dtype)
        rhs[r] = 1
        return self.lusolve(rhs[1:])

    def solve(self, rhs):
        s = np.zeros(rhs.shape, dtype=self.dtype)
        s[1:] = self.lusolve(rhs[1:])
        return s


class CGInverseLaplacian(InverseLaplacian):
    # Maximum number of calls to the conjugate gradient method to reach the
    # target relative residual (iterative refinement).
    max_refinements = 10

    def init_solver(self, L):
        global sp
        import scipy as sp

        # The conjugate gradient method requires a symmetric positive definite
        # preconditioner, which an incomplete LU factorization is not in
        # general: with it, the method may fail to converge and return a
        # wrong solution. Use the (symmetric) Jacobi preconditioner instead.
        diag = self.L1.diagonal()
        inv_diag = np.divide(1, diag, out=np.ones_like(diag), where=diag != 0)
        # Target relative residual of the solutions, within reach of dtype.
        if np.issubdtype(diag.dtype, np.inexact):
            eps = np.finfo(diag.dtype).eps
        else:
            eps = np.finfo(float).eps
        self.rtol = max(1e-10, 100 * eps)
        n = self.n - 1
        self.M = sp.sparse.linalg.LinearOperator(
            shape=(n, n), matvec=lambda x: inv_diag * x.ravel(), dtype=self.dtype
        )

    def _cg(self, b):
        """Solve ``L1 x = b`` with the conjugate gradient method.

        The solution is refined until the residual is small compared to `b`,
        whatever the default tolerance of the conjugate gradient method.
        """
        bnorm = np.linalg.norm(b)
        x = np.zeros(b.shape, dtype=self.dtype)
        if bnorm == 0:
            return x
        r = b
        for _ in range(self.max_refinements):
            dx, _ = sp.sparse.linalg.cg(self.L1, r, M=self.M, atol=0)
            x = x + dx
            r = b - self.L1 @ x
            if np.linalg.norm(r) <= self.rtol * bnorm:
                return x
        # The conjugate gradient method did not converge: solve directly.
        return sp.sparse.linalg.spsolve(self.L1.tocsc(), b)

    def solve(self, rhs):
        s = np.zeros(rhs.shape, dtype=self.dtype)
        s[1:] = self._cg(rhs[1:])
        return s

    def solve_inverse(self, r):
        rhs = np.zeros(self.n, self.dtype)
        rhs[r] = 1
        return self._cg(rhs[1:])
