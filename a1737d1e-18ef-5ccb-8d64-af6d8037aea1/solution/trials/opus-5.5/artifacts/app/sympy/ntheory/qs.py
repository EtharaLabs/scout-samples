from math import log, prod

from sympy.core.random import _randint
from sympy.external.gmpy import bit_scan1, gcd, invert, remove, sqrt as isqrt
from sympy.utilities.misc import as_int
from .factor_ import _perfect_power
from .generate import sieve
from .primetest import isprime
from .residue_ntheory import _sqrt_mod_prime_power


class SievePolynomial:
    def __init__(self, a, b, N):
        """This class denotes the sieve polynomial.
        Provide methods to compute ``(a*x + b)**2 - N`` and
        ``a*x + b`` when given ``x``.

        ``(a*x + b)**2 - N`` is expanded as ``a**2*x**2 + 2*a*b*x + b**2 - N``
        and the coefficients are stored, so that the evaluation only needs
        a few multiplications.

        Parameters
        ==========

        a : parameter of the sieve polynomial
        b : parameter of the sieve polynomial
        N : number to be factored

        For backwards compatibility the coefficients can also be given
        explicitly as ``SievePolynomial([a**2, 2*a*b, b**2 - N], a, b)``.

        Examples
        ========

        >>> from sympy.ntheory.qs import SievePolynomial
        >>> g = SievePolynomial(10, 80, 10009202107)
        >>> g.eval_u(10)
        180
        >>> g.eval_v(10)
        -10009169707

        """
        if isinstance(a, (list, tuple)):
            # old signature: SievePolynomial(modified_coeff, a, b)
            (self.a2, self.ab, self.b2), a, b = a, b, N
        else:
            self.a2 = a**2
            self.ab = 2*a*b
            self.b2 = b**2 - N
        self.a = a
        self.b = b

    @property
    def modified_coeff(self):
        """The coefficients ``[a**2, 2*a*b, b**2 - N]``."""
        return [self.a2, self.ab, self.b2]

    def eval(self, x):
        """Compute ``(a*x + b)**2 - N`` (same as :meth:`eval_v`)."""
        return self.eval_v(x)

    def eval_u(self, x):
        """Compute ``a*x + b``."""
        return self.a*x + self.b

    def eval_v(self, x):
        """Compute ``(a*x + b)**2 - N``."""
        return (self.a2*x + self.ab)*x + self.b2


class FactorBaseElem:
    """This class stores an element of the `factor_base`.
    """
    def __init__(self, prime, tmem_p, log_p):
        """
        Initialization of factor_base_elem.

        Parameters
        ==========

        prime : prime number of the factor_base
        tmem_p : Integer square root of x**2 = n mod prime
        log_p : Compute Natural Logarithm of the prime
        """
        self.prime = prime
        self.tmem_p = tmem_p
        self.log_p = log_p
        # `soln1` and `soln2` are the solutions of
        # ``(a*x + b)**2 - N = 0 (mod prime)`` for the current sieve
        # polynomial. They are ``None`` if the prime divides `a`.
        self.soln1 = None
        self.soln2 = None
        self.a_inv = None
        self.b_ainv = None


def _generate_factor_base(prime_bound, n):
    """Generate `factor_base` for Quadratic Sieve. The `factor_base`
    consists of all the points whose ``legendre_symbol(n, p) == 1``
    and ``p < num_primes``. Along with the prime `factor_base` also stores
    natural logarithm of prime and the residue n modulo p.
    It also returns the of primes numbers in the `factor_base` which are
    close to 1000 and 5000.

    Parameters
    ==========

    prime_bound : upper prime bound of the factor_base
    n : integer to be factored
    """
    factor_base = []
    idx_1000, idx_5000 = None, None
    for prime in sieve.primerange(1, prime_bound):
        if pow(n, (prime - 1) // 2, prime) == 1:
            if prime > 1000 and idx_1000 is None:
                idx_1000 = len(factor_base) - 1
            if prime > 5000 and idx_5000 is None:
                idx_5000 = len(factor_base) - 1
            residue = _sqrt_mod_prime_power(n, prime, 1)[0]
            log_p = round(log(prime)*2**10)
            factor_base.append(FactorBaseElem(prime, residue, log_p))
    return idx_1000, idx_5000, factor_base


def _choose_a(N, M, factor_base, idx_1000, idx_5000, randint, used=()):
    """Choose the coefficient `a` of the sieve polynomial as a product of
    primes of the `factor_base` (taken between 1000 and 5000 when possible)
    such that `a` is close to ``sqrt(2*N) / M``. Return ``(a, q)`` where `q`
    is the list of the indices of the primes dividing `a`, or ``(None, None)``
    if no suitable `a` (not in ``used``) could be found.

    The comparison is done with logarithms so that huge `N` can be handled.
    """
    # log(sqrt(2*N) / M)
    approx_val = log(2*int(N))/2 - log(M)
    start = 0 if idx_1000 is None else idx_1000
    end = len(factor_base) - 1 if idx_5000 is None else idx_5000
    # the prime 2 (index 0) is never used to build `a`
    pool = end - start + 1 - (start == 0)
    if pool < 1:
        return None, None
    best_a, best_q, best_ratio = None, None, None
    for _ in range(50):
        a = 1
        q = []
        while (not q or log(a) < approx_val) and len(q) < pool:
            rand_p = 0
            while rand_p == 0 or rand_p in q:
                rand_p = randint(start, end)
            a *= factor_base[rand_p].prime
            q.append(rand_p)
        if a in used:
            continue
        ratio = abs(log(a) - approx_val)
        if best_ratio is None or ratio < best_ratio:
            best_a, best_q, best_ratio = a, q, ratio
    return best_a, best_q


def _first_polynomial(N, factor_base, a, q):
    """Return the first sieve polynomial ``(a*x + b)**2 - N`` for the
    coefficient `a` (whose prime factors are ``factor_base[i]`` for `i` in
    `q`) together with the list `B` used to switch to the next polynomials.
    The solutions `soln1`, `soln2` and the values `a_inv`, `b_ainv` of the
    elements of the `factor_base` are updated in place.
    """
    B = []
    for val in q:
        q_l = factor_base[val].prime
        gamma = factor_base[val].tmem_p * invert(a // q_l, q_l) % q_l
        if 2*gamma > q_l:
            gamma = q_l - gamma
        B.append(a//q_l*gamma)
    b = sum(B)
    g = SievePolynomial(a, b, N)
    for fb in factor_base:
        if a % fb.prime == 0:
            fb.soln1 = fb.soln2 = fb.a_inv = fb.b_ainv = None
            continue
        a_inv = invert(a, fb.prime)
        fb.a_inv = a_inv
        fb.b_ainv = [2*b_elem*a_inv % fb.prime for b_elem in B]
        fb.soln1 = (a_inv*(fb.tmem_p - b)) % fb.prime
        fb.soln2 = (a_inv*(-fb.tmem_p - b)) % fb.prime
    return g, B


def _next_polynomial(N, factor_base, i, g, B):
    """Return the ``(i + 1)``-th sieve polynomial having the same `a` as
    the `i`-th polynomial `g` (``1 <= i < 2**(len(B) - 1)``), using the
    Gray code. The solutions of the `factor_base` are updated in place.
    """
    v = bit_scan1(i)
    neg_pow = 2*((i >> (v + 1)) % 2) - 1
    b = g.b + 2*neg_pow*B[v]
    g = SievePolynomial(g.a, b, N)
    for fb in factor_base:
        if fb.soln1 is None:  # The prime divides a
            continue
        fb.soln1 = (fb.soln1 - neg_pow*fb.b_ainv[v]) % fb.prime
        fb.soln2 = (fb.soln2 - neg_pow*fb.b_ainv[v]) % fb.prime
    return g


def _generate_polynomial(N, M, factor_base, idx_1000, idx_5000, randint):
    """Generate sieve polynomials indefinitely.
    Information such as `soln1` in the `factor_base` associated with
    the polynomial is modified in place.

    Here `a` is selected as a product of several primes of the `factor_base`
    such that `a` is about to ``sqrt(2*N) / M``, and `b` is chosen such that
    ``b**2 = N (mod a)``. We also ensure that the `factor_base` primes which
    make `a` are between 1000 and 5000 (if possible). For a given `a` there
    are ``2**(j - 1)`` possible choices of `b`, where `j` is the number of
    prime factors of `a`, and we switch between them quickly using the
    Gray code. After that a new `a` is chosen.

    The generator stops if no new value of `a` can be found.

    Parameters
    ==========

    N : Number to be factored
    M : sieve interval
    factor_base : factor_base primes
    idx_1000 : index of prime number in the factor_base near 1000
    idx_5000 : index of prime number in the factor_base near to 5000
    randint : A function that accepts two integers a and b
              and returns a random integer in the interval [a, b]

    Examples
    ========

    >>> from sympy.core.random import _randint
    >>> from sympy.ntheory.qs import _generate_factor_base, _generate_polynomial
    >>> n = 10009202107
    >>> idx_1000, idx_5000, factor_base = _generate_factor_base(2000, n)
    >>> it = _generate_polynomial(n, 50, factor_base, idx_1000, idx_5000, _randint(0))
    >>> g = next(it)
    >>> g.a, g.b
    (1133107, 682543)
    >>> g = next(it)
    >>> g.a, g.b
    (1133107, 136765)

    """
    used = set()
    while True:
        for _ in range(10):
            a, q = _choose_a(N, M, factor_base, idx_1000, idx_5000, randint, used)
            if a is not None:
                break
        else:
            return
        used.add(a)
        g, B = _first_polynomial(N, factor_base, a, q)
        yield g
        # Update `b` with Gray code
        for i in range(1, 2**(len(B) - 1)):
            g = _next_polynomial(N, factor_base, i, g, B)
            yield g


def _initialize_first_polynomial(N, M, factor_base, idx_1000, idx_5000, seed=None):
    """This step is the initialization of the 1st sieve polynomial.
    Return the polynomial and the list `B` needed by ``_initialize_ith_poly``.

    This is kept for backward compatibility, use ``_generate_polynomial``
    instead.

    Parameters
    ==========

    N : Number to be factored
    M : sieve interval
    factor_base : factor_base primes
    idx_1000 : index of prime number in the factor_base near 1000
    idx_5000 : index of prime number in the factor_base near to 5000
    seed : Generate pseudoprime numbers
    """
    a, q = _choose_a(N, M, factor_base, idx_1000, idx_5000, _randint(seed))
    if a is None:
        raise ValueError("factor_base is too small")
    return _first_polynomial(N, factor_base, a, q)


def _initialize_ith_poly(N, factor_base, i, g, B):
    """Initialization stage of the (i + 1)-th polynomial from the i-th
    polynomial `g` (``1 <= i <= 2**(j - 1) - 1`` where `j` is the number of
    prime factors of the coefficient `a`).

    This is kept for backward compatibility, use ``_generate_polynomial``
    instead.

    Parameters
    ==========

    N : number to be factored
    factor_base : factor_base primes
    i : integer denoting ith polynomial
    g : (i - 1)th polynomial
    B : array that stores a//q_l*gamma
    """
    return _next_polynomial(N, factor_base, i, g, B)


def _gen_sieve_array(M, factor_base):
    """Sieve Stage of the Quadratic Sieve. For every prime in the factor_base
    that does not divide the coefficient `a` we add log_p over the sieve_array
    such that ``-M <= soln1 + i*p <=  M`` and ``-M <= soln2 + i*p <=  M`` where `i`
    is an integer. When p = 2 then log_p is only added using
    ``-M <= soln1 + i*p <=  M``.

    Parameters
    ==========

    M : sieve interval
    factor_base : factor_base primes
    """
    sieve_array = [0]*(2*M + 1)
    for factor in factor_base:
        if factor.soln1 is None: #The prime does not divides a
            continue
        for idx in range((M + factor.soln1) % factor.prime, 2*M, factor.prime):
            sieve_array[idx] += factor.log_p
        if factor.prime == 2:
            continue
        #if prime is 2 then sieve only with soln_1_p
        for idx in range((M + factor.soln2) % factor.prime, 2*M, factor.prime):
            sieve_array[idx] += factor.log_p
    return sieve_array


def _divide_by_factor_base(num, factor_base):
    """Divide the nonzero integer `num` by the primes of the `factor_base`.
    Return ``(sign, odd, rest)`` where ``sign`` is 1 if ``num < 0`` (else 0),
    ``odd`` is the list of the indices ``i`` (starting at 1) such that
    ``factor_base[i - 1].prime`` divides `num` an odd number of times
    and ``rest`` is the part of ``abs(num)`` not divisible by these primes.
    """
    sign = 0
    if num < 0:
        sign = 1
        num = -num
    odd = []
    for i, factor in enumerate(factor_base, 1):
        p = factor.prime
        if num % p:
            continue
        num //= p
        factor_exp = 1
        while num % p == 0:
            num //= p
            factor_exp += 1
        if factor_exp % 2:
            odd.append(i)
    return sign, odd, num


def _exponent_vector(sign, odd, length):
    """Return the vector of exponents modulo 2 of length ``length``
    (the first element corresponds to the sign)."""
    vec = [0]*length
    vec[0] = sign
    for i in odd:
        vec[i] = 1
    return vec


def _check_smoothness(num, factor_base):
    """Here we check that if `num` is a smooth number or not. If `a` is a smooth
    number then it returns a vector of prime exponents modulo 2. For example
    if a = 2 * 5**2 * 7**3 and the factor base contains {2, 3, 5, 7} then
    `a` is a smooth number and this function returns ([1, 0, 0, 1], True). If
    `a` is a partial relation which means that `a` a has one prime factor
    greater than the `factor_base` then it returns `(a, False)` which denotes `a`
    is a partial relation.

    Parameters
    ==========

    a : integer whose smootheness is to be checked
    factor_base : factor_base primes
    """
    if num == 0:
        return None, None
    #-1 is not included in factor_base add -1 in vector
    sign, odd, num = _divide_by_factor_base(num, factor_base)
    if num == 1:
        return _exponent_vector(sign, odd, len(factor_base) + 1), True
    if isprime(num):
        return num, False
    return None, None


def _trial_division_stage(N, M, factor_base, sieve_array, sieve_poly, partial_relations, ERROR_TERM):
    """Trial division stage. Here we trial divide the values generetated
    by sieve_poly in the sieve interval and if it is a smooth number then
    it is stored in `smooth_relations`. Moreover, if we find two partial relations
    with same large prime then they are combined to form a smooth relation.
    First we iterate over sieve array and look for values which are greater
    than accumulated_val, as these values have a high chance of being smooth
    number. Then using these values we find smooth relations.
    In general, let ``t**2 = u*p modN`` and ``r**2 = v*p modN`` be two partial relations
    with the same large prime p. Then they can be combined ``(t*r/p)**2 = u*v modN``
    to form a smooth relation.

    Parameters
    ==========

    N : Number to be factored
    M : sieve interval
    factor_base : factor_base primes
    sieve_array : stores log_p values
    sieve_poly : polynomial from which we find smooth relations
    partial_relations : stores partial relations with one large prime
    ERROR_TERM : error term for accumulated_val
    """
    sqrt_n = int(isqrt(N))
    accumulated_val = log(M * sqrt_n)*2**10 - ERROR_TERM
    smooth_relations = []
    proper_factor = set()
    partial_relation_upper_bound = 128*factor_base[-1].prime
    length = len(factor_base) + 1
    # product of the primes of the factor base
    P = prod(fb.prime for fb in factor_base)
    for x, val in enumerate(sieve_array, -M):
        if val < accumulated_val:
            continue
        v = sieve_poly.eval_v(x)
        if v == 0:
            continue
        # This is equivalent to `_check_smoothness(v, factor_base)`.
        # Since the exponents of the primes in `v` are less than
        # `E = v.bit_length()`, ``gcd(P**E, v)`` is the part of `v`
        # composed of the primes of the factor base.
        w = abs(v)
        large_prime = w // gcd(pow(P, w.bit_length(), w), w)
        u = sieve_poly.eval_u(x)
        if large_prime == 1:
            sign, odd, _ = _divide_by_factor_base(v, factor_base)
            vec = _exponent_vector(sign, odd, length)
        else:
            #Consider the large_primes under 128*F
            if large_prime > partial_relation_upper_bound or \
                    not isprime(large_prime):
                continue#Neither smooth nor partial
            # Update the partial relation
            # If 2 partial relation with same large prime is found then generate smooth relation
            if large_prime not in partial_relations:
                partial_relations[large_prime] = (u, v)
                continue
            u_prev, v_prev = partial_relations.pop(large_prime)
            try:
                large_prime_inv = invert(large_prime, N)
            except ZeroDivisionError:#if large_prime divides N
                proper_factor.add(large_prime)
                continue
            u = u*u_prev*large_prime_inv
            v = v*v_prev // (large_prime*large_prime)
            vec, _ = _check_smoothness(v, factor_base)
        #assert u*u % N == v % N
        smooth_relations.append((u, v, vec))
    return smooth_relations, proper_factor


#LINEAR ALGEBRA STAGE
def _build_matrix(smooth_relations):
    """Build a 2D matrix from smooth relations.

    Parameters
    ==========

    smooth_relations : Stores smooth relations
    """
    return [s_relation[2] for s_relation in smooth_relations]


def _gauss_mod_2(A):
    """Fast gaussian reduction for modulo 2 matrix.

    Parameters
    ==========

    A : Matrix

    Examples
    ========

    >>> from sympy.ntheory.qs import _gauss_mod_2
    >>> _gauss_mod_2([[0, 1, 1], [1, 0, 1], [0, 1, 0], [1, 1, 1]])
    ([[[1, 0, 1], 3]],
     [True, True, True, False],
     [[0, 1, 0], [1, 0, 0], [0, 0, 1], [1, 0, 1]])

    Reference
    ==========

    .. [1] A fast algorithm for gaussian elimination over GF(2) and
    its implementation on the GAPP. Cetin K.Koc, Sarath N.Arachchige"""
    matrix = [list(r) for r in A]
    row = len(matrix)
    col = len(matrix[0])
    mark = [False]*row
    for c in range(col):
        for r in range(row):
            if matrix[r][c] == 1:
                break
        mark[r] = True
        for c1 in range(col):
            if c1 == c:
                continue
            if matrix[r][c1] == 1:
                for r2 in range(row):
                    matrix[r2][c1] = (matrix[r2][c1] + matrix[r2][c]) % 2
    dependent_row = []
    for idx, val in enumerate(mark):
        if val == False:
            dependent_row.append([matrix[idx], idx])
    return dependent_row, mark, matrix


def _find_factor(dependent_rows, mark, gauss_matrix, index, smooth_relations, N):
    """Finds proper factor of N. Here, transform the dependent rows as a
    combination of independent rows of the gauss_matrix to form the desired
    relation of the form ``X**2 = Y**2 modN``. After obtaining the desired relation
    we obtain a proper factor of N by `gcd(X - Y, N)`.

    Parameters
    ==========

    dependent_rows : denoted dependent rows in the reduced matrix form
    mark : boolean array to denoted dependent and independent rows
    gauss_matrix : Reduced form of the smooth relations matrix
    index : denoted the index of the dependent_rows
    smooth_relations : Smooth relations vectors matrix
    N : Number to be factored
    """
    idx_in_smooth = dependent_rows[index][1]
    independent_u = [smooth_relations[idx_in_smooth][0]]
    independent_v = [smooth_relations[idx_in_smooth][1]]
    dept_row = dependent_rows[index][0]

    for idx, val in enumerate(dept_row):
        if val == 1:
            for row in range(len(gauss_matrix)):
                if gauss_matrix[row][idx] == 1 and mark[row] == True:
                    independent_u.append(smooth_relations[row][0])
                    independent_v.append(smooth_relations[row][1])
                    break

    u = 1
    v = 1
    for i in independent_u:
        u *= i
    for i in independent_v:
        v *= i
    #assert u**2 % N == v % N
    v = isqrt(v)
    return gcd(u - v, N)


def _refine_factors(pieces, d):
    """Refine ``pieces``, a dict ``{m: e}`` of pairwise coprime integers
    ``m > 1``, with a divisor `d` of their product, so that the result is a
    dict of pairwise coprime integers with the same product
    ``prod(m**e)`` and such that each of them is either coprime to `d` or
    divides a power of `d`.
    """
    work = []
    for m, e in pieces.items():
        g = gcd(m, d)
        if g == 1 or g == m:
            work.append((m, e))
        else:
            work.extend([(g, e), (m // g, e)])
    # factor refinement: make the elements pairwise coprime
    result = []
    while work:
        x, e = work.pop()
        for i, (y, f) in enumerate(result):
            g = gcd(x, y)
            if g > 1:
                result[i] = result[-1]
                result.pop()
                work.append((g, e + f))
                if x != g:
                    work.append((x // g, e))
                if y != g:
                    work.append((y // g, f))
                break
        else:
            result.append((x, e))
    return dict(result)


def _is_prime_power(n):
    """Return True if `n` is a prime or a power of a prime."""
    if isprime(n):
        return True
    pp = _perfect_power(n)
    return bool(pp) and isprime(pp[0])


def _qs_divisors(N, prime_bound, M, ERROR_TERM, randint):
    """Run the Self-Initializing Quadratic Sieve on `N` and return a set of
    nontrivial divisors of `N` that were found (possibly empty).

    It is assumed that `N` is an odd composite number which is not a perfect
    power and which has no prime factor less than `prime_bound`.
    ``ERROR_TERM`` must already be multiplied by ``2**10``.
    """
    N = int(N)
    divisors = set()
    idx_1000, idx_5000, factor_base = _generate_factor_base(prime_bound, N)
    if len(factor_base) < 2:
        return divisors
    polynomials = _generate_polynomial(N, M, factor_base, idx_1000, idx_5000, randint)
    smooth_relations = []
    seen = set()
    partial_relations = {}
    extra = max(5*len(factor_base) // 100, 5)
    num_relations = len(factor_base) + extra
    num_polys = 0
    stall = 0
    for _ in range(5):
        # Sieving stage: collect smooth relations
        prev = len(smooth_relations)
        for g in polynomials:
            sieve_array = _gen_sieve_array(M, factor_base)
            s_rel, p_f = _trial_division_stage(N, M, factor_base, sieve_array,
                                               g, partial_relations, ERROR_TERM)
            divisors.update(p for p in p_f if 1 < p < N)
            num_polys += 1
            stall += 1
            for rel in s_rel:
                # identical relations are useless
                if rel[0] not in seen:
                    seen.add(rel[0])
                    smooth_relations.append(rel)
                    stall = 0
            if len(smooth_relations) >= num_relations:
                break
            # Give up if no new relation has been found for a long time
            # (compared to the average), i.e., the parameters are not
            # suitable for `N`.
            if stall > 1000 and (not smooth_relations or
                    stall > 10*(num_polys - stall) // len(smooth_relations)):
                break
        if len(smooth_relations) == prev:
            break
        # Linear algebra stage: find X**2 = Y**2 (mod N)
        matrix = _build_matrix(smooth_relations)
        dependent_row, mark, gauss_matrix = _gauss_mod_2(matrix)
        pieces = {N: 1}
        for d in divisors:
            pieces = _refine_factors(pieces, d)
        for index in range(len(dependent_row)):
            factor = _find_factor(dependent_row, mark, gauss_matrix, index,
                                  smooth_relations, N)
            if 1 < factor < N:
                divisors.add(factor)
                pieces = _refine_factors(pieces, factor)
                if all(_is_prime_power(m) for m in pieces):
                    break
        if divisors or len(smooth_relations) < num_relations:
            break
        # Every dependency was trivial. Collect more relations.
        num_relations = len(smooth_relations) + extra
    return divisors


def qs_factor(N, prime_bound, M, ERROR_TERM=25, seed=1234):
    """Performs factorization using Self-Initializing Quadratic Sieve
    and returns the factorization of `N` with multiplicities.

    The prime factors of `N` less than ``prime_bound`` are found by trial
    division and perfect powers are detected. The remaining composite parts
    are split with the Self-Initializing Quadratic Sieve (see ``qs``), and
    the process is repeated on the parts until they are prime.

    Parameters
    ==========

    N : Number to be Factored
    prime_bound : upper bound for primes in the factor base
    M : Sieve Interval
    ERROR_TERM : Error term for checking smoothness
    seed : seed of random number generator

    Returns
    =======

    dict[int, int] : Factors of `N` as keys and their multiplicities as values.
                     If the sieve fails to split a composite part of `N`
                     (e.g. if the parameters are not suitable for `N`), that
                     part is returned as a key. So note that the key is not
                     always a prime number.

    Examples
    ========

    >>> from sympy.ntheory import qs_factor
    >>> qs_factor(1009 * 100003, 2000, 10000)
    {1009: 1, 100003: 1}
    >>> qs_factor(25645121643901801, 2000, 10000)
    {5394769: 1, 4753701529: 1}

    Multiplicities are found, too:

    >>> qs_factor(2 * 3**2 * 10007**3 * 10009**2 * 10037, 1000, 2000)
    {2: 1, 3: 2, 10007: 3, 10009: 2, 10037: 1}

    See Also
    ========

    qs

    References
    ==========

    .. [1] https://pdfs.semanticscholar.org/5c52/8a975c1405bd35c65993abf5a4edb667c1db.pdf
    .. [2] https://www.rieselprime.de/ziki/Self-initializing_quadratic_sieve
    """
    N = as_int(N)
    prime_bound = as_int(prime_bound)
    M = as_int(M)
    if N < 2:
        raise ValueError("N should be greater than 1")
    if M < 1:
        raise ValueError("M should be a positive integer")
    ERROR_TERM *= 2**10
    randint = _randint(seed)
    factors = {}
    # The primes dividing N are not in the factor base, so remove the
    # small ones by trial division.
    for p in sieve.primerange(2, prime_bound):
        if N % p == 0:
            N, e = remove(N, p)
            N = int(N)
            factors[p] = int(e)
            if N == 1:
                break
    # `pending` holds pairwise coprime parts `n` (with multiplicities)
    # which have no prime factor less than `bound`.
    bound = max(prime_bound, 2)
    pending = {N: 1} if N > 1 else {}
    while pending:
        n, e = pending.popitem()
        if n < bound**2 or isprime(n):
            factors[n] = factors.get(n, 0) + e
            continue
        pp = _perfect_power(n, bound)
        if pp:
            b, k = pp
            pending[int(b)] = pending.get(int(b), 0) + e*k
            continue
        pieces = {n: 1}
        for d in sorted(_qs_divisors(n, prime_bound, M, ERROR_TERM, randint)):
            pieces = _refine_factors(pieces, d)
        if len(pieces) == 1 and n in pieces:
            # The sieve failed to split `n`
            factors[n] = factors.get(n, 0) + e
            continue
        for m, k in pieces.items():
            pending[int(m)] = pending.get(int(m), 0) + e*k
    return {int(p): factors[p] for p in sorted(factors)}


def qs(N, prime_bound, M, ERROR_TERM=25, seed=1234):
    """Performs factorization using Self-Initializing Quadratic Sieve.
    In SIQS, let N be a number to be factored, and this N should not be a
    perfect power. If we find two integers such that ``X**2 = Y**2 modN`` and
    ``X != +-Y modN``, then `gcd(X + Y, N)` will reveal a proper factor of N.
    In order to find these integers X and Y we try to find relations of form
    t**2 = u modN where u is a product of small primes. If we have enough of
    these relations then we can form ``(t1*t2...ti)**2 = u1*u2...ui modN`` such that
    the right hand side is a square, thus we found a relation of ``X**2 = Y**2 modN``.

    Here, several optimizations are done like using multiple polynomials for
    sieving, fast changing between polynomials and using partial relations.
    The use of partial relations can speeds up the factoring by 2 times.

    Small prime factors (less than ``prime_bound``) and perfect powers are
    handled separately, and the proper factors found by the sieve are
    factored again, see ``qs_factor``.

    Parameters
    ==========

    N : Number to be Factored
    prime_bound : upper bound for primes in the factor base
    M : Sieve Interval
    ERROR_TERM : Error term for checking smoothness
    seed : seed of random number generator

    Returns
    =======

    set(int) : A set of factors of N without considering multiplicity.
               Returns ``{N}`` if factorization fails.
               These are the keys of ``qs_factor(N, prime_bound, M, ERROR_TERM, seed)``.

    Examples
    ========

    >>> from sympy.ntheory import qs
    >>> qs(25645121643901801, 2000, 10000)
    {5394769, 4753701529}
    >>> qs(9804659461513846513, 2000, 10000)
    {4641991, 2112166839943}

    See Also
    ========

    qs_factor

    References
    ==========

    .. [1] https://pdfs.semanticscholar.org/5c52/8a975c1405bd35c65993abf5a4edb667c1db.pdf
    .. [2] https://www.rieselprime.de/ziki/Self-initializing_quadratic_sieve
    """
    return set(qs_factor(N, prime_bound, M, ERROR_TERM, seed))
