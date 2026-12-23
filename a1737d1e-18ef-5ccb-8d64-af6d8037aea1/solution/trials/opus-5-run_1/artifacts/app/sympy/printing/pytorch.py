"""
PyTorch code printer.

This module provides :class:`TorchPrinter`, a code printer that renders SymPy
expressions as calls into the `PyTorch <https://pytorch.org>`_ tensor library,
together with the convenience function :func:`torch_code`.
"""

from collections.abc import Iterable

from sympy.core.mul import Mul
from sympy.core.singleton import S
from sympy.codegen.cfunctions import Sqrt
from sympy.external import import_module
from sympy.printing.precedence import PRECEDENCE
from sympy.printing.pycode import AbstractPythonCodePrinter, ArrayPrinter
import sympy

torch = import_module('torch')


class TorchPrinter(ArrayPrinter, AbstractPythonCodePrinter):
    """
    Printer that emits PyTorch code.

    It handles vectorized piecewise functions, logical operators, max/min and
    relational operators.
    """
    printmethod = "_torchcode"

    mapping = {
        sympy.Abs: "torch.abs",
        sympy.sign: "torch.sign",
        sympy.ceiling: "torch.ceil",
        sympy.floor: "torch.floor",
        sympy.log: "torch.log",
        sympy.exp: "torch.exp",
        Sqrt: "torch.sqrt",
        sympy.cos: "torch.cos",
        sympy.acos: "torch.acos",
        sympy.sin: "torch.sin",
        sympy.asin: "torch.asin",
        sympy.tan: "torch.tan",
        sympy.atan: "torch.atan",
        sympy.atan2: "torch.atan2",
        sympy.cosh: "torch.cosh",
        sympy.acosh: "torch.acosh",
        sympy.sinh: "torch.sinh",
        sympy.asinh: "torch.asinh",
        sympy.tanh: "torch.tanh",
        sympy.atanh: "torch.atanh",

        sympy.re: "torch.real",
        sympy.im: "torch.imag",
        sympy.arg: "torch.angle",

        sympy.erf: "torch.erf",
        sympy.erfc: "torch.erfc",
        sympy.loggamma: "torch.lgamma",
        sympy.digamma: "torch.digamma",

        sympy.Eq: "torch.eq",
        sympy.Ne: "torch.ne",
        sympy.StrictGreaterThan: "torch.gt",
        sympy.StrictLessThan: "torch.lt",
        sympy.LessThan: "torch.le",
        sympy.GreaterThan: "torch.ge",

        sympy.And: "torch.logical_and",
        sympy.Or: "torch.logical_or",
        sympy.Not: "torch.logical_not",
        sympy.Max: "torch.maximum",
        sympy.Min: "torch.minimum",

        # Matrices
        sympy.MatAdd: "torch.add",
        sympy.HadamardProduct: "torch.mul",
        sympy.Trace: "torch.trace",
        sympy.Determinant: "torch.linalg.det",
    }

    _default_settings = dict(
        AbstractPythonCodePrinter._default_settings,
        torch_version=None,
        requires_grad=False,
        dtype=None,
    )

    def __init__(self, settings=None):
        super().__init__(settings)

        version = self._settings['torch_version']
        if version is None and torch:
            version = torch.__version__
        self.torch_version = version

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
    # TODO: a better class structure would avoid this mess:
    _print_Relational = _print_Function
    _print_Not = _print_Function
    _print_And = _print_Function
    _print_Or = _print_Function
    _print_HadamardProduct = _print_Function
    _print_Trace = _print_Function
    _print_Determinant = _print_Function

    def _print_Inverse(self, expr):
        op = self._module_format('torch.linalg.inv')
        return "{}({})".format(op, self._print(expr.arg))

    def _print_Transpose(self, expr):
        op = self._module_format('torch.transpose')
        return "{}({}, -2, -1)".format(op, self._print(expr.arg))

    def _print_Derivative(self, expr):
        variables = expr.variables
        if any(isinstance(i, Iterable) for i in variables):
            raise NotImplementedError(
                "derivation by multiple variables is not supported")

        def unfold(expr, args):
            if not args:
                return self._print(expr)
            return "%s(%s, %s)[0]" % (
                self._module_format("torch.autograd.grad"),
                unfold(expr, args[:-1]),
                self._print(args[-1]),
            )
        return unfold(expr.expr, variables)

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
        base, exp = expr.args
        if expr.exp == S.Half:
            return "{}({})".format(
                self._module_format("torch.sqrt"), self._print(base))
        return "{}({}, {})".format(
            self._module_format("torch.pow"),
            self._print(base), self._print(exp))

    def _tensor_options(self):
        options = []
        dtype = self._settings['dtype']
        if dtype is not None:
            if not isinstance(dtype, str):
                dtype = str(dtype)
            if not dtype.startswith('torch.'):
                dtype = 'torch.' + dtype
            options.append("dtype=%s" % self._module_format(dtype))
        if self._settings['requires_grad']:
            options.append("requires_grad=True")
        return options

    def _print_MatrixBase(self, expr):
        data = "[" + ", ".join(
            ["[" + ", ".join([self._print(j) for j in i]) + "]"
             for i in expr.tolist()]) + "]"
        args = [data] + self._tensor_options()
        return "%s(%s)" % (
            self._module_format("torch.tensor"),
            ", ".join(args),
        )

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
        return self._expand_fold_binary_op("torch.matmul", [expr.base]*expr.exp)

    def _print_CodeBlock(self, expr):
        return "\n".join([self._print(subexpr) for subexpr in expr.args])

    def _print_isnan(self, expr):
        return "%s(%s)" % (self._module_format("torch.isnan"),
                           self._print(*expr.args))

    def _print_isinf(self, expr):
        return "%s(%s)" % (self._module_format("torch.isinf"),
                           self._print(*expr.args))

    _module = "torch"
    _einsum = "einsum"
    _add = "add"
    _transpose = "transpose"
    _ones = "ones"
    _zeros = "zeros"


def torch_code(expr, requires_grad=False, dtype=None, **settings):
    """Return a string of PyTorch code for ``expr``.

    Parameters
    ==========

    expr : Expr
        The expression to print.
    requires_grad : bool, optional
        When ``True`` tensors created by the printer are tagged with
        ``requires_grad=True`` so that they take part in autograd.
    dtype : optional
        The ``torch`` dtype used for tensors created by the printer, e.g.
        ``"float64"`` or ``"torch.float64"``.

    """
    printer = TorchPrinter(dict(settings, requires_grad=requires_grad,
                                dtype=dtype))
    return printer.doprint(expr)
