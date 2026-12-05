"""Exact real numbers for expected values.

An X is a small expression over the rationals, pi, square roots, arctangents and
division.
Nothing here uses a float. `enclose(x, bits)` returns two fractions lo <= x <= hi
computed with outward-rounded integer arithmetic, so the result is the same on
every machine and is a proof-grade bound, not an estimate.

Expressions that use only rationals, pi, + and * have a normal form, a polynomial
in pi with rational coefficients (`qpi`). Those are the values the Lean files
re-check.
"""
from fractions import Fraction as Q
from functools import lru_cache
from math import isqrt

__all__ = ["X", "Q", "PI", "q", "sqrt", "atan", "acos", "asin", "enclose", "qpi",
           "decimal", "parse", "show"]


def parse(s):
    """A decimal string, 'a/b' string, int or Fraction -> Fraction. Floats are refused."""
    if isinstance(s, bool) or isinstance(s, float):
        raise TypeError("floats are not allowed here: %r" % (s,))
    if isinstance(s, Q):
        return s
    if isinstance(s, int):
        return Q(s)
    if isinstance(s, str):
        return Q(s)
    raise TypeError(type(s))


class X:
    __slots__ = ("op", "a")

    def __init__(self, op, a):
        self.op = op
        self.a = a

    # --- arithmetic -------------------------------------------------------
    def __add__(self, o):
        o = q(o)
        if self.op == "q" and o.op == "q":
            return X("q", self.a + o.a)
        if self.op == "q" and self.a == 0:
            return o
        if o.op == "q" and o.a == 0:
            return self
        return X("add", (self, o))

    __radd__ = __add__

    def __neg__(self):
        return self * -1

    def __sub__(self, o):
        return self + (-q(o))

    def __rsub__(self, o):
        return q(o) + (-self)

    def __mul__(self, o):
        o = q(o)
        if self.op == "q" and o.op == "q":
            return X("q", self.a * o.a)
        for u, v in ((self, o), (o, self)):
            if u.op == "q" and u.a == 0:
                return u
            if u.op == "q" and u.a == 1:
                return v
        return X("mul", (self, o))

    __rmul__ = __mul__

    def __truediv__(self, o):
        o = q(o)
        if o.op == "q":
            return self * X("q", 1 / o.a)
        return self * X("inv", o)

    def __rtruediv__(self, o):
        return q(o) * X("inv", self)

    def __pow__(self, n):
        if not isinstance(n, int) or n < 0:
            raise TypeError("non-negative integer powers only")
        r = X("q", Q(1))
        for _ in range(n):
            r = r * self
        return r

    def __repr__(self):
        return "X(%s)" % show(self)


def q(v):
    return v if isinstance(v, X) else X("q", parse(v))


PI = X("pi", None)


def sqrt(v):
    v = q(v)
    if v.op == "q":
        if v.a < 0:
            raise ValueError("sqrt of a negative number")
        n, d = v.a.numerator, v.a.denominator
        rn, rd = isqrt(n), isqrt(d)
        if rn * rn == n and rd * rd == d:
            return X("q", Q(rn, rd))
    return X("sqrt", v)


def atan(v):
    v = q(v)
    if v.op == "q" and v.a == 0:
        return v
    if v.op == "q" and v.a == 1:
        return PI / 4
    if v.op == "q" and v.a == -1:
        return PI / -4
    return X("atan", v)


def acos(v):
    """acos of a rational in [-1, 1]."""
    c = parse(v)
    if not -1 <= c <= 1:
        raise ValueError("acos argument outside [-1, 1]")
    if c == 1:
        return q(0)
    if c == 0:
        return PI / 2
    if c == -1:
        return PI
    s = sqrt(1 - c * c)
    if c > 0:
        return atan(s / c)
    return PI + atan(s / c)


def asin(v):
    return PI / 2 - acos(v)


# --- normal form: polynomials in pi ---------------------------------------

def between(lo, hi, why):
    """A real number that is not known in closed form but is proven to lie in [lo, hi].
    `why` names the argument (docs/DERIVATIONS.md has it in full)."""
    return X("between", (q(lo), q(hi), why))


def bounded(x):
    """The reasons of the `between` values inside x: empty for a closed form."""
    x = q(x)
    if x.op == "between":
        return [x.a[2]]
    if x.op in ("add", "mul"):
        return bounded(x.a[0]) + bounded(x.a[1])
    if x.op in ("sqrt", "atan", "inv"):
        return bounded(x.a)
    return []


def qpi(x):
    """{power of pi: coefficient} when x is a polynomial in pi over Q, else None."""
    x = q(x)
    if x.op == "q":
        return {0: x.a} if x.a else {}
    if x.op == "pi":
        return {1: Q(1)}
    if x.op == "add":
        u, v = qpi(x.a[0]), qpi(x.a[1])
        if u is None or v is None:
            return None
        r = dict(u)
        for k, c in v.items():
            r[k] = r.get(k, 0) + c
        return {k: c for k, c in r.items() if c}
    if x.op == "mul":
        u, v = qpi(x.a[0]), qpi(x.a[1])
        if u is None or v is None:
            return None
        r = {}
        for i, c in u.items():
            for j, d in v.items():
                r[i + j] = r.get(i + j, 0) + c * d
        return {k: c for k, c in r.items() if c}
    return None


def show(x):
    """A readable, canonical text form."""
    x = q(x)
    p = qpi(x)
    if p is not None:
        if not p:
            return "0"
        out = []
        for k in sorted(p):
            c = p[k]
            if k == 0:
                out.append(str(c))
            else:
                out.append("%s*pi%s" % (c, "" if k == 1 else "^%d" % k))
        return " + ".join(out).replace("+ -", "- ")
    if x.op == "add":
        return "(%s + %s)" % (show(x.a[0]), show(x.a[1]))
    if x.op == "mul":
        return "(%s * %s)" % (show(x.a[0]), show(x.a[1]))
    if x.op == "sqrt":
        return "sqrt(%s)" % show(x.a)
    if x.op == "atan":
        return "atan(%s)" % show(x.a)
    if x.op == "inv":
        return "1/(%s)" % show(x.a)
    if x.op == "between":
        return "between(%s, %s)" % (show(x.a[0]), show(x.a[1]))
    raise ValueError(x.op)


# --- certified enclosures --------------------------------------------------
# Intervals are pairs of integers (lo, hi) meaning lo/2^p <= value <= hi/2^p.

def _fl(fr, p):
    return (fr.numerator << p) // fr.denominator


def _ce(fr, p):
    return -((-fr.numerator << p) // fr.denominator)


_EPS = Q(1, 1 << 300)


@lru_cache(maxsize=4096)
def _atan_series(t, lower):
    """A lower (or upper) bound of atan(t) for a rational 0 <= t <= 1/2, as a Fraction.

    The series t - t^3/3 + t^5/5 - ... alternates with decreasing terms, so a partial
    sum that ends on a negative term is below the limit and one that ends on a positive
    term is above it. That holds wherever the sum stops; it runs on until the terms are
    under 2^-300 only to make the bound tight.
    """
    if t == 0:
        return Q(0)
    s = Q(0)
    t2 = t * t
    term = t
    k = 0
    while True:
        s += (term if k % 2 == 0 else -term) / (2 * k + 1)
        if term < _EPS and (k % 2 == 1) == lower:
            return s
        term *= t2
        k += 1


def _atan_small(t, lower):
    """A bound of atan(t) for a rational 0 <= t <= 1/2.

    atan(t) = atan(c) + atan((t - c)/(1 + t c)) with c = k/16 just below t, so the
    second argument is under 1/16 and its series needs few terms even when t has a
    long numerator. The series for the 9 values of c are cached.
    """
    c = Q((t.numerator * 16) // t.denominator, 16)
    if c == 0:
        return _atan_series(t, lower)
    return _atan_series(c, lower) + _atan_series((t - c) / (1 + t * c), lower)


_HALF = Q(1, 2)


def _atan_q(t, lower, pi_lo, pi_hi):
    """A bound of atan(t) for any rational t, given bounds of pi (Fractions)."""
    if t < 0:
        return -_atan_q(-t, not lower, pi_lo, pi_hi)
    if t > 1:
        # atan(t) = pi/2 - atan(1/t)
        return (pi_lo if lower else pi_hi) / 2 - _atan_q(1 / t, not lower, pi_lo, pi_hi)
    if t > _HALF:
        # atan(t) = atan(1/2) + atan((2t - 1)/(2 + t)), and the new argument is <= 1/3
        return _atan_series(_HALF, lower) + _atan_small((2 * t - 1) / (2 + t), lower)
    return _atan_small(t, lower)


def _pi_bounds():
    # Machin: pi = 16 atan(1/5) - 4 atan(1/239)
    lo = 16 * _atan_series(Q(1, 5), True) - 4 * _atan_series(Q(1, 239), False)
    hi = 16 * _atan_series(Q(1, 5), False) - 4 * _atan_series(Q(1, 239), True)
    return lo, hi


_PI_LO, _PI_HI = _pi_bounds()
MAX_BITS = 256


def _iv(x, p):
    op = x.op
    if op == "q":
        return _fl(x.a, p), _ce(x.a, p)
    if op == "pi":
        return _fl(_PI_LO, p), _ce(_PI_HI, p)
    if op == "add":
        a, b = _iv(x.a[0], p), _iv(x.a[1], p)
        return a[0] + b[0], a[1] + b[1]
    if op == "mul":
        a, b = _iv(x.a[0], p), _iv(x.a[1], p)
        c = (a[0] * b[0], a[0] * b[1], a[1] * b[0], a[1] * b[1])
        return min(c) >> p, -((-max(c)) >> p)
    if op == "sqrt":
        a = _iv(x.a, p)
        if a[1] < 0:
            raise ValueError("sqrt of a negative number")
        lo = isqrt(max(a[0], 0) << p)
        hi = isqrt(a[1] << p) + 1
        return lo, hi
    if op == "inv":
        a = _iv(x.a, p)
        if a[0] <= 0 <= a[1]:
            raise ArithmeticError("division by an interval that contains zero")
        one = 1 << (2 * p)
        return one // a[1], -((-one) // a[0])
    if op == "atan":
        a = _iv(x.a, p)
        lo = _atan_q(Q(a[0], 1 << p), True, _PI_LO, _PI_HI)
        hi = _atan_q(Q(a[1], 1 << p), False, _PI_LO, _PI_HI)
        return _fl(lo, p), _ce(hi, p)
    if op == "between":
        return _iv(x.a[0], p)[0], _iv(x.a[1], p)[1]
    raise ValueError(op)


def enclose(x, bits=160):
    """Fractions (lo, hi) with lo <= x <= hi, from integer arithmetic at `bits` binary digits."""
    if bits > MAX_BITS:
        raise ValueError("at most %d bits" % MAX_BITS)
    lo, hi = _iv(q(x), bits)
    return Q(lo, 1 << bits), Q(hi, 1 << bits)


def sign(x, bits=160):
    """-1, 0 or 1 when the enclosure decides it (0 only for an exact rational zero)."""
    x = q(x)
    p = qpi(x)
    if p is not None and not p:
        return 0
    lo, hi = enclose(x, bits)
    if lo > 0:
        return 1
    if hi < 0:
        return -1
    raise ArithmeticError("sign not decided at %d bits: %s" % (bits, show(x)))


def decimal(fr, digits, up):
    """fr rounded down (or up) to `digits` significant decimal digits, as a string.

    The string is an exact decimal, so reading it back gives a bound on the same side.
    """
    if fr == 0:
        return "0"
    neg = fr < 0
    a = -fr if neg else fr
    # exponent e with 10^e <= a < 10^(e+1)
    e = len(str(a.numerator)) - len(str(a.denominator))
    while Q(10) ** e > a:
        e -= 1
    while Q(10) ** (e + 1) <= a:
        e += 1
    shift = digits - 1 - e
    scaled = a * Q(10) ** shift
    n = scaled.numerator // scaled.denominator
    exact = n * scaled.denominator == scaled.numerator
    away = up != neg  # rounding away from zero
    if away and not exact:
        n += 1
    v = Q(n) / Q(10) ** shift
    s = _dec_str(v)
    return "-" + s if neg else s


def _dec_str(v):
    """Exact decimal text of a non-negative fraction whose denominator divides a power of 10."""
    n, d = v.numerator, v.denominator
    k = 0
    while d != 1:
        if d % 10 == 0:
            d //= 10
        elif d % 5 == 0:
            d //= 5
            n *= 2
        elif d % 2 == 0:
            d //= 2
            n *= 5
        else:
            raise ValueError("not a finite decimal: %s" % v)
        k += 1
    s = str(n)
    if k == 0:
        return s
    s = s.rjust(k + 1, "0")
    out = s[:-k] + "." + s[-k:]
    return out.rstrip("0").rstrip(".")


def dec(v):
    """Exact decimal text of a fraction (it must be a finite decimal)."""
    v = parse(v)
    return ("-" + _dec_str(-v)) if v < 0 else _dec_str(v)
