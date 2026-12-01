"""
PyTorch code printer

The :class:`TorchPrinter` converts SymPy expressions into strings of PyTorch
code, i.e. calls of the functions of the ``torch`` module. It is used by
:func:`~.lambdify` when ``modules="torch"`` is given.

PyTorch itself is only needed to evaluate the generated code; printing works
without PyTorch being installed.
"""
from sympy.core.mul import Mul
from sympy.core.numbers import Integer
from sympy.core.singleton import S
from sympy.external import import_module
from sympy.printing.precedence import PRECEDENCE
from sympy.printing.pycode import AbstractPythonCodePrinter, ArrayPrinter


def _torch_mapping():
    """Mapping of SymPy classes to the names of PyTorch functions.

    The imports are done here (and not at module level) so that this module
    can be imported at any time without introducing circular imports.
    """
    from sympy.codegen.cfunctions import (Sqrt, exp2, expm1, log1p, log2,
        log10, hypot, isinf, isnan)
    from sympy.core.relational import (Equality, Unequality,
        StrictGreaterThan, StrictLessThan, LessThan, GreaterThan)
    from sympy.functions.elementary.complexes import (Abs, sign, re, im, arg,
        conjugate)
    from sympy.functions.elementary.exponential import exp, log
    from sympy.functions.elementary.hyperbolic import (cosh, acosh, sinh,
        asinh, tanh, atanh)
    from sympy.functions.elementary.integers import ceiling, floor
    from sympy.functions.elementary.miscellaneous import Max, Min
    from sympy.functions.elementary.trigonometric import (cos, acos, sin,
        asin, tan, atan, atan2)
    from sympy.functions.special.error_functions import (erf, erfc, erfinv,
        erfcinv)
    from sympy.functions.special.gamma_functions import loggamma, digamma
    from sympy.logic.boolalg import And, Or, Not, Xor
    from sympy.matrices.expressions.determinant import Determinant
    from sympy.matrices.expressions.hadamard import HadamardProduct
    from sympy.matrices.expressions.kronecker import KroneckerProduct
    from sympy.matrices.expressions.matadd import MatAdd
    from sympy.matrices.expressions.trace import Trace

    return {
        Abs: "torch.abs",
        sign: "torch.sign",

        # XXX May raise error for ints.
        ceiling: "torch.ceil",
        floor: "torch.floor",
        log: "torch.log",
        exp: "torch.exp",
        Sqrt: "torch.sqrt",
        cos: "torch.cos",
        acos: "torch.acos",
        sin: "torch.sin",
        asin: "torch.asin",
        tan: "torch.tan",
        atan: "torch.atan",
        atan2: "torch.atan2",
        # XXX Also may give NaN for complex results.
        cosh: "torch.cosh",
        acosh: "torch.acosh",
        sinh: "torch.sinh",
        asinh: "torch.asinh",
        tanh: "torch.tanh",
        atanh: "torch.atanh",

        exp2: "torch.exp2",
        expm1: "torch.expm1",
        log1p: "torch.log1p",
        log2: "torch.log2",
        log10: "torch.log10",
        hypot: "torch.hypot",

        re: "torch.real",
        im: "torch.imag",
        arg: "torch.angle",
        conjugate: "torch.conj",

        # XXX May raise error for ints and complexes
        erf: "torch.erf",
        erfc: "torch.erfc",
        erfinv: "torch.erfinv",
        erfcinv: "torch.special.erfcinv",
        loggamma: "torch.lgamma",
        digamma: "torch.digamma",

        isnan: "torch.isnan",
        isinf: "torch.isinf",

        Equality: "torch.eq",
        Unequality: "torch.ne",
        StrictGreaterThan: "torch.gt",
        StrictLessThan: "torch.lt",
        LessThan: "torch.le",
        GreaterThan: "torch.ge",

        And: "torch.logical_and",
        Or: "torch.logical_or",
        Not: "torch.logical_not",
        Xor: "torch.logical_xor",
        Max: "torch.max",
        Min: "torch.min",

        # Matrices
        MatAdd: "torch.add",
        HadamardProduct: "torch.mul",
        KroneckerProduct: "torch.kron",
        Trace: "torch.trace",

        # XXX May raise error for integer matrices.
        Determinant: "torch.det",
    }


class TorchPrinter(ArrayPrinter, AbstractPythonCodePrinter):
    """
    PyTorch printer which handles vectorized piecewise functions,
    logical operators, max/min, relational operators, matrices and
    derivatives (by means of ``torch.autograd``).

    Settings
    ========

    requires_grad : bool, optional
        If ``True``, explicit matrices are printed as tensors with
        ``requires_grad=True``. Default is ``False``.
    dtype : str, optional
        The data type (e.g. ``"torch.float64"``) of the tensors created for
        explicit matrices. Default is ``None``, i.e. the data type is
        inferred by PyTorch.
    torch_version : str, optional
        The version of PyTorch the code is generated for. Default is the
        version of the installed PyTorch, if any.

    Examples
    ========

    >>> from sympy import sin, Matrix, Piecewise, Derivative
    >>> from sympy.abc import x
    >>> from sympy.printing.pytorch import TorchPrinter, torch_code
    >>> TorchPrinter().doprint(sin(x)**2)
    'torch.pow(torch.sin(x), 2)'
    >>> torch_code(Piecewise((x, x < 1), (0, True)))
    'torch.where(torch.lt(x, 1), x, 0)'
    >>> torch_code(Matrix([[1, 2], [3, 4]]), dtype="torch.float64")
    'torch.tensor([[1, 2], [3, 4]], dtype=torch.float64)'
    >>> torch_code(Derivative(sin(x), x))
    'torch.autograd.grad(torch.sin(x), x)[0]'

    """
    printmethod = "_torchcode"
    language = "Python with PyTorch"

    _mapping = None

    _default_settings = dict(
        AbstractPythonCodePrinter._default_settings,
        torch_version=None,
        requires_grad=False,
        dtype=None,
    )

    def __init__(self, settings=None):
        super().__init__(settings)

        version = self._settings['torch_version']
        if version is None:
            torch = import_module('torch')
            if torch is not None:
                version = torch.__version__
        self.torch_version = version
        self.requires_grad = self._settings['requires_grad']
        self.dtype = self._settings['dtype']

    @property
    def mapping(self):
        cls = type(self)
        if cls._mapping is None:
            cls._mapping = _torch_mapping()
        return cls._mapping

    def _print_Function(self, expr):
        op = self.mapping.get(type(expr), None)
        if op is None:
            return super()._print_Basic(expr)
        children = [self._print(arg) for arg in expr.args]
        if len(children) == 1:
            return "%s(%s)" % (
                self._module_format(op),
                children[0]
            )
        else:
            return self._expand_fold_binary_op(op, children)

    _print_Expr = _print_Function
    _print_Application = _print_Function
    _print_MatrixExpr = _print_Function
    _print_Relational = _print_Function
    _print_Not = _print_Function
    _print_And = _print_Function
    _print_Or = _print_Function
    _print_Xor = _print_Function
    _print_HadamardProduct = _print_Function
    _print_KroneckerProduct = _print_Function
    _print_Trace = _print_Function
    _print_Determinant = _print_Function

    def _print_Inverse(self, expr):
        return "{}({})".format(
            self._module_format("torch.linalg.inv"), self._print(expr.arg))

    def _print_Transpose(self, expr):
        return "{}({}, 0, 1)".format(
            self._module_format("torch.transpose"), self._print(expr.arg))

    def _print_Adjoint(self, expr):
        return "{}({}({}, 0, 1))".format(
            self._module_format("torch.conj"),
            self._module_format("torch.transpose"), self._print(expr.arg))

    def _print_Derivative(self, expr):
        # Contrary to the TensorFlow printer, derivatives with respect to
        # several variables and of higher order are supported.
        variable_count = list(expr.variable_count)
        if any(not isinstance(count, (int, Integer)) for _, count in variable_count):
            raise NotImplementedError(
                "Only derivatives of integer order are supported")
        variables = [v for v, count in variable_count for _ in range(count)]

        result = self._print(expr.expr)
        if len(variables) == 1:
            return "%s(%s, %s)[0]" % (
                self._module_format("torch.autograd.grad"),
                result, self._print(variables[0]))
        for variable in variables:
            result = "%s(%s, %s, create_graph=True)[0]" % (
                self._module_format("torch.autograd.grad"),
                result, self._print(variable))
        return result

    def _print_Piecewise(self, expr):
        from sympy.functions.elementary.piecewise import Piecewise
        e, cond = expr.args[0].args
        if len(expr.args) == 1:
            return '{}({}, {}, {})'.format(
                self._module_format("torch.where"),
                self._print(cond),
                self._print(e),
                0)

        return '{}({}, {}, {})'.format(
            self._module_format("torch.where"),
            self._print(cond),
            self._print(e),
            self._print(Piecewise(*expr.args[1:])))

    def _print_Pow(self, expr):
        # XXX May raise error for
        # int**float or int**complex or float**complex
        base, exp = expr.args
        if expr.exp == S.Half:
            return "{}({})".format(
                self._module_format("torch.sqrt"), self._print(base))
        return "{}({}, {})".format(
            self._module_format("torch.pow"),
            self._print(base), self._print(exp))

    def _print_MatMul(self, expr):
        from sympy.matrices.expressions import MatrixExpr
        mat_args = [arg for arg in expr.args if isinstance(arg, MatrixExpr)]
        args = [arg for arg in expr.args if arg not in mat_args]
        if args:
            return "%s*%s" % (
                self.parenthesize(Mul.fromiter(args), PRECEDENCE["Mul"]),
                self._expand_fold_binary_op("torch.matmul", mat_args)
            )
        else:
            return self._expand_fold_binary_op("torch.matmul", mat_args)

    def _print_MatPow(self, expr):
        return "{}({}, {})".format(
            self._module_format("torch.linalg.matrix_power"),
            self._print(expr.base), self._print(expr.exp))

    def _print_HadamardPower(self, expr):
        return "{}({}, {})".format(
            self._module_format("torch.pow"),
            self._print(expr.base), self._print(expr.exp))

    def _print_MatrixBase(self, expr):
        data = "[" + ", ".join(["[" + ", ".join([self._print(j) for j in i]) + "]"
                                for i in expr.tolist()]) + "]"
        params = [data]
        if self.dtype is not None:
            params.append("dtype=%s" % self.dtype)
        if self.requires_grad:
            params.append("requires_grad=True")
        return "{}({})".format(
            self._module_format("torch.tensor"), ", ".join(params))

    def _print_Identity(self, expr):
        return "{}({})".format(
            self._module_format("torch.eye"), self._print(expr.shape[0]))

    def _print_ZeroMatrix(self, expr):
        return "{}({})".format(
            self._module_format("torch.zeros"), self._print(expr.shape))

    def _print_OneMatrix(self, expr):
        return "{}({})".format(
            self._module_format("torch.ones"), self._print(expr.shape))

    def _print_Heaviside(self, expr):
        # torch.heaviside(input, values) expects a tensor for the values at 0
        x, h0 = (expr.args + (S.Half,))[:2]
        return "{}({}, {}({}))".format(
            self._module_format("torch.heaviside"),
            self._print(x),
            self._module_format("torch.tensor"),
            self._print(h0))

    def _print_polygamma(self, expr):
        n, x = expr.args
        if n == 0:
            return "{}({})".format(
                self._module_format("torch.special.digamma"), self._print(x))
        return "{}({}, {})".format(
            self._module_format("torch.special.polygamma"),
            self._print(n), self._print(x))

    def _print_isnan(self, expr):
        return "{}({})".format(
            self._module_format("torch.isnan"), self._print(expr.args[0]))

    def _print_isinf(self, expr):
        return "{}({})".format(
            self._module_format("torch.isinf"), self._print(expr.args[0]))

    def _print_CodeBlock(self, expr):
        return "\n".join(self._print(subexpr) for subexpr in expr.args)

    _module = "torch"
    _einsum = "einsum"
    _add = "add"
    _transpose = "permute"
    _ones = "ones"
    _zeros = "zeros"


def torch_code(expr, requires_grad=False, dtype=None, **settings):
    """Converts ``expr`` to a string of PyTorch code.

    Parameters
    ==========

    expr : Expr
        A SymPy expression.
    requires_grad : bool, optional
        If ``True``, explicit matrices are created as tensors that require
        gradients. Default is ``False``.
    dtype : str, optional
        The data type of the tensors created for explicit matrices, e.g.
        ``"torch.float64"``. Default is ``None`` (inferred by PyTorch).
    settings
        Further settings of :class:`TorchPrinter`.

    Examples
    ========

    >>> from sympy import exp, Matrix
    >>> from sympy.abc import x, y
    >>> from sympy.printing.pytorch import torch_code
    >>> torch_code(exp(x) + y)
    'y + torch.exp(x)'
    >>> torch_code(Matrix([[1, 0], [0, 1]]), requires_grad=True, dtype="torch.float32")
    'torch.tensor([[1, 0], [0, 1]], dtype=torch.float32, requires_grad=True)'

    """
    settings = dict(settings, requires_grad=requires_grad, dtype=dtype)
    printer = TorchPrinter(settings)
    return printer.doprint(expr)
