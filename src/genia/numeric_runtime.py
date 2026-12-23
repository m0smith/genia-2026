"""R22 exact numeric runtime values.

Implements docs/design/r22-exact-numeric-runtime-contract.md:

- section 2 (Decimal value), E22-1: a genuine arbitrary-precision Decimal
  runtime value, materialized from R21's tagged Decimal `IrLiteral`
  payload without ever transiting host binary64.
- section 3 (Rational value), E22-2: an exact reduced ratio of two
  arbitrary-precision Integers, via `rational_from_integers`.
- section 6 (exact arithmetic), E22-3: `+`, `-`, `*`, and unary negation
  across the full `Integer < Decimal < Rational` promotion lattice.

Division and floor remainder (E22-4), explicit Float64 conversions and
mixed-domain detection (E22-5/E22-6), and numeric ordering (E22-7) are also
implemented here. The evaluator owns operator dispatch and mixed-domain
rejection; equality.py owns Genia mathematical equality and map-key buckets.
Python dunder equality/hashes below are limited host integration, not that
complete language relation. Decimal and Rational construction assume validated
host integer inputs; factories and helpers document their narrower checks.
The private resource bound and test seam do not define portable numeric limits.

Display/debug text for GeniaDecimal/GeniaRational, plus `format_float64`
below, implement docs/design/r23-numeric-representation-interchange-
contract.md section 2 (E23-1): the canonical Decimal/Rational/Float64
rendering atoms. Integer canonical rendering (contract section 2.1) needs
no dedicated helper here -- Python's own `str(int)` already matches it.
"""
from __future__ import annotations

import contextlib
import sys
import decimal as _decimal_module
import math
from dataclasses import dataclass
from typing import Any


class NumericResourceLimitError(Exception):
    """Deterministic R22 numeric-resource-limit failure (contract section 11).

    Arbitrary precision remains the language's mathematical domain; this
    is never presented as numeric overflow or a smaller domain, only as
    this host's own implementation resource bound being reached. The
    bound itself (see `_numeric_resource_limit_test_seam` below) is a
    private host/test detail, not portable Genia semantics -- shared
    conformance never depends on its exact value.
    """


# Default bound (in bits) on an exact value's coefficient/numerator/
# denominator magnitude. High enough that no ordinary arbitrary-precision
# program should ever reach it, and deliberately kept below CPython's own
# int-to-decimal-text conversion guard (sys.get_int_max_str_digits(),
# 4300 digits / ~14286 bits by default) so canonicalization/display always
# fails with this project's own clean numeric-resource-limit diagnostic
# instead of a raw Python ValueError mentioning sys.set_int_max_str_digits.
# This exists only so the numeric-resource-limit failure path has
# deterministic test coverage without depending on genuinely exhausting
# machine memory. Never exposed to Genia source and never documented as
# public Genia semantics.
_DEFAULT_MAX_MAGNITUDE_BITS = 14_000
_max_magnitude_bits = _DEFAULT_MAX_MAGNITUDE_BITS


@contextlib.contextmanager
def _numeric_resource_limit_test_seam(max_bits: int):
    """Private test-only seam: temporarily lower the resource bound.

    Not reachable from Genia source and not part of any public API. See
    contract section 11's own allowance for a private test seam whose
    threshold does not become public Genia semantics. Restores the previous
    module-global bound even if the body raises. This is not thread-local;
    callers must avoid overlapping uses in concurrent tests.
    """
    global _max_magnitude_bits
    previous = _max_magnitude_bits
    _max_magnitude_bits = max_bits
    try:
        yield
    finally:
        _max_magnitude_bits = previous


def format_integer(value: int) -> str:
    """Render an Integer as decimal text, or raise NumericResourceLimitError (#1418).

    Integer arithmetic does not apply the bit bound above, so an Integer can
    grow past the host's own int-to-text limit (4,300 digits on CPython). Its
    ValueError names host functions, so it is replaced by the Genia
    numeric-resource-limit failure.
    """
    try:
        # int.__repr__ ignores a host subclass's own __str__/__repr__.
        return int.__repr__(value)
    except ValueError:
        raise NumericResourceLimitError("numeric-resource-limit") from None


def check_integer_text(value: int) -> None:
    """Raise NumericResourceLimitError when the host could not render `value` as text.

    Cheap for ordinary Integers: below 3 bits per allowed digit the host's
    current int-to-text limit cannot be reached, so no conversion is done.
    """
    limit = sys.get_int_max_str_digits()
    if limit and value.bit_length() > limit * 3:
        format_integer(value)


def _check_resource_limit(*magnitudes: int) -> None:
    """Raise NumericResourceLimitError when any integer magnitude exceeds the private bit bound.

    Callers supply integers; signs do not affect bit_length. This host guard is
    not numeric overflow or a portable bound on the mathematical domain.
    """
    for value in magnitudes:
        if value.bit_length() > _max_magnitude_bits:
            raise NumericResourceLimitError("numeric-resource-limit")


def _canonical_decimal_text(coefficient: int, exponent: int) -> str:
    """Render `coefficient * 10**exponent` per R23 contract section 2.2.

    `coefficient`/`exponent` must already be in GeniaDecimal canonical form
    (see `_canonicalize`): zero is exactly `(0, 0)`, and a nonzero
    coefficient's magnitude has no trailing base-10 zeros. Reused verbatim
    by `format_float64` below (with the shortest-roundtrip coefficient/
    exponent for the float's exact decimal spelling) so Decimal and Float64
    share one fixed/scientific formatting rule instead of two.
    """
    sign = "-" if coefficient < 0 else ""
    digits = str(abs(coefficient)) if coefficient != 0 else "0"
    n = len(digits)
    adjusted_exponent = n + exponent - 1
    if -6 <= adjusted_exponent <= 20:
        point_pos = n + exponent
        if point_pos <= 0:
            body = "0." + "0" * (-point_pos) + digits
        elif point_pos >= n:
            body = digits + "0" * (point_pos - n) + ".0"
        else:
            body = digits[:point_pos] + "." + digits[point_pos:]
        return sign + body
    rest = digits[1:]
    mantissa = digits[0] + "." + (rest if rest else "0")
    exp_sign = "+" if adjusted_exponent >= 0 else "-"
    return f"{sign}{mantissa}e{exp_sign}{abs(adjusted_exponent)}"


def _canonicalize(coefficient: int, exponent: int) -> tuple[int, int]:
    """Canonicalize per contract section 2.

    zero -> (0, 0); otherwise strip trailing base-10 zeros from the
    magnitude of coefficient, increasing exponent by the count removed.
    Sign is carried by coefficient. No negative-zero identity.
    """
    if coefficient == 0:
        return 0, 0
    sign = -1 if coefficient < 0 else 1
    magnitude = abs(coefficient)
    text = str(magnitude)
    stripped = text.rstrip("0")
    if stripped == "":
        # magnitude was a power of ten with no nonzero digits left, e.g. 100
        return 0, 0
    removed = len(text) - len(stripped)
    return sign * int(stripped), exponent + removed


@dataclass(frozen=True, eq=False)
class GeniaDecimal:
    """Exact runtime Decimal value: coefficient * 10**exponent.

    Both fields are arbitrary-precision Python ints. Construct only
    through this class's __init__ (never mutate fields) so the
    canonical-form invariant always holds.
    """

    coefficient: int
    exponent: int

    def __init__(self, coefficient: int, exponent: int) -> None:
        # Checked on the raw input, before canonicalization: canonicalization
        # itself converts the magnitude to base-10 text (to strip trailing
        # zeros), which is exactly the kind of expensive operation this
        # bound exists to gate -- bit_length() is cheap regardless of
        # magnitude, so this pre-check never itself does the expensive work.
        """Initialize immutable canonical coefficient/exponent fields from host integers.

        Check both raw inputs against the private resource bound before decimal-text
        canonicalization. Zero becomes (0, 0); trailing coefficient zeros shift into
        the exponent. Caller-side type validation is required; no float conversion
        or public input coercion is performed.
        """
        _check_resource_limit(coefficient, exponent)
        coefficient, exponent = _canonicalize(coefficient, exponent)
        object.__setattr__(self, "coefficient", coefficient)
        object.__setattr__(self, "exponent", exponent)

    # -- exact rational value, used internally for arithmetic/compat only --
    def _as_fraction(self) -> tuple[int, int]:
        """Return (numerator, denominator) with denominator a positive power of ten.

        `__init__`'s own `_check_resource_limit` bounds `coefficient` and
        `exponent` as stored integers, but a small-magnitude `exponent`
        (e.g. 999999999, comfortably under any bit-length bound) still
        expands to a `10 ** exponent` result with roughly `exponent *
        3.32` bits -- astronomically larger than the stored exponent
        itself. Without its own guard here, that expansion is a direct
        resource-exhaustion path reachable from Genia source via ordinary
        arithmetic and, in particular, via `json_decode`/`json_encode` on
        an attacker-controlled fraction/exponent number token (R23
        contract sections 4-5's `stable_json_decimal`, which calls this
        method, is exactly such a boundary). Checking `abs(exponent)`
        directly against the same bound is cheap and conservative: it
        guarantees the expanded result cannot exceed roughly
        `_max_magnitude_bits * 3.32` bits before the expansion is even
        attempted.
        """
        if abs(self.exponent) * 4 > _max_magnitude_bits:
            raise NumericResourceLimitError("numeric-resource-limit")
        if self.exponent >= 0:
            return self.coefficient * (10**self.exponent), 1
        return self.coefficient, 10 ** (-self.exponent)

    def is_zero(self) -> bool:
        """Test the canonical coefficient for exact zero, without expanding the exponent."""
        return self.coefficient == 0

    # -- same-kind / Integer-interop arithmetic (see module docstring) --
    #
    # E22-3 (docs/design/r22-exact-numeric-runtime-contract.md section 6):
    # Rational is the top of the exact promotion lattice, so any operand
    # that is a GeniaRational is NotImplemented here and delegated to
    # GeniaRational's reflected method via Python's normal binary-operator
    # protocol, rather than handled in this class.
    def __add__(self, other):
        """Add an Integer/Decimal exactly, retaining Decimal kind even for integral results.

        Return NotImplemented for Rational so its reflected operator owns promotion.
        Other types (including bool/Float64) raise TypeError; resource failures
        propagate from fraction expansion or result construction.
        """
        if isinstance(other, GeniaRational):
            return NotImplemented
        return _decimal_binop(self, other, lambda a, b: a + b)

    __radd__ = __add__

    def __sub__(self, other):
        """Subtract Integer/Decimal exactly; delegate Rational promotion with NotImplemented.

        Other operand types raise TypeError. Decimal kind is retained, and resource
        failures propagate from expansion or construction.
        """
        if isinstance(other, GeniaRational):
            return NotImplemented
        return _decimal_binop(self, other, lambda a, b: a - b)

    def __rsub__(self, other):
        """Compute Integer/Decimal minus this Decimal, preserving operand order.

        Rational receives NotImplemented; other unsupported inputs raise TypeError.
        The result remains Decimal and resource failures propagate.
        """
        if isinstance(other, GeniaRational):
            return NotImplemented
        return _decimal_binop(_as_decimal(other), self, lambda a, b: a - b)

    def __mul__(self, other):
        """Multiply Integer/Decimal coefficients exactly and add exponents.

        Retain Decimal kind; Rational receives NotImplemented for reflected
        promotion. Unsupported types raise TypeError and result resource failures
        propagate.
        """
        if isinstance(other, GeniaRational):
            return NotImplemented
        return _decimal_mul(self, other)

    __rmul__ = __mul__

    def __neg__(self):
        """Construct a canonical Decimal with negated coefficient; resource failures propagate."""
        return GeniaDecimal(-self.coefficient, self.exponent)

    def __pos__(self):
        """Return this immutable Decimal unchanged, preserving object identity."""
        return self

    def __eq__(self, other):
        """Provide limited host equality for canonical Decimal fields and selected Integers.

        Decimal comparison uses the canonical field pair. Non-bool Integers match
        only a zero exponent/coefficient pair or canonical zero. Other kinds return
        NotImplemented. This is not the Genia mathematical equality relation;
        equality.py handles cross-kind equality and integral Decimal reconciliation.
        """
        if isinstance(other, GeniaDecimal):
            return self.coefficient == other.coefficient and self.exponent == other.exponent
        if isinstance(other, int) and not isinstance(other, bool):
            return self.coefficient == other and self.exponent == 0 or (self.coefficient == 0 and other == 0)
        return NotImplemented

    def __hash__(self):
        """Hash a host type-tagged canonical field tuple, not a Genia numeric map-key bucket.

        Use equality.py for language map-key reconciliation across equal kinds.
        """
        return hash((GeniaDecimal, self.coefficient, self.exponent))

    # E22-7 (contract section 10): ordering recognizes Integer, Decimal,
    # Rational, and Float64 (the exact/Float64 bridge). See numeric_order.
    def __lt__(self, other):
        """Test whether this value is less than the other numeric value.

        Delegate exact/Float64 comparison to numeric_order without rounding the
        exact operand. NaN yields False; a TypeError becomes NotImplemented for
        Python operator fallback. Resource-limit failures propagate.
        """
        try:
            order = numeric_order(self, other)
        except TypeError:
            return NotImplemented
        return False if order is None else order < 0

    def __le__(self, other):
        """Test whether this value is less than or equal to the other numeric value.

        Delegate exact/Float64 comparison to numeric_order without rounding the
        exact operand. NaN yields False; a TypeError becomes NotImplemented for
        Python operator fallback. Resource-limit failures propagate.
        """
        try:
            order = numeric_order(self, other)
        except TypeError:
            return NotImplemented
        return False if order is None else order <= 0

    def __gt__(self, other):
        """Test whether this value is greater than the other numeric value.

        Delegate exact/Float64 comparison to numeric_order without rounding the
        exact operand. NaN yields False; a TypeError becomes NotImplemented for
        Python operator fallback. Resource-limit failures propagate.
        """
        try:
            order = numeric_order(self, other)
        except TypeError:
            return NotImplemented
        return False if order is None else order > 0

    def __ge__(self, other):
        """Test whether this value is greater than or equal to the other numeric value.

        Delegate exact/Float64 comparison to numeric_order without rounding the
        exact operand. NaN yields False; a TypeError becomes NotImplemented for
        Python operator fallback. Resource-limit failures propagate.
        """
        try:
            order = numeric_order(self, other)
        except TypeError:
            return NotImplemented
        return False if order is None else order >= 0

    def __repr__(self) -> str:
        # R23 contract section 2.2: canonical Decimal display/debug atom.
        """Return the R23 canonical Decimal atom using fixed/scientific exponent rules."""
        return _canonical_decimal_text(self.coefficient, self.exponent)

    __str__ = __repr__


def _as_decimal(value) -> GeniaDecimal:
    """Preserve Decimal identity or construct an exact Decimal from a non-bool Integer.

    Other kinds raise TypeError; Integer construction can raise the private
    resource-limit failure. No Rational/Float64 conversion is attempted.
    """
    if isinstance(value, GeniaDecimal):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return GeniaDecimal(value, 0)
    raise TypeError(f"cannot combine GeniaDecimal with {type(value).__name__}")


def _decimal_binop(left, right, op):
    """Apply an integer operation to aligned Integer/Decimal fractions and return Decimal.

    op is the caller-supplied numerator addition/subtraction operation. Both
    operands must be Integer/Decimal, excluding bool; other types raise TypeError.
    Fraction expansion, callback and result-construction failures propagate.
    """
    if isinstance(right, bool) or (not isinstance(right, (GeniaDecimal, int))):
        raise TypeError("unsupported operand type for exact Decimal arithmetic")
    left_d = _as_decimal(left)
    right_d = _as_decimal(right)
    ln, ld = left_d._as_fraction()
    rn, rd = right_d._as_fraction()
    # common power-of-ten denominator
    if ld == rd:
        num, den_exp = op(ln, rn), -_log10(ld)
    elif ld < rd:
        scale = rd // ld
        num, den_exp = op(ln * scale, rn), -_log10(rd)
    else:
        scale = ld // rd
        num, den_exp = op(ln, rn * scale), -_log10(ld)
    return GeniaDecimal(num, den_exp)


def _decimal_mul(left, right):
    """Multiply Integer/Decimal fields without expanding powers of ten.

    Reject other kinds (including bool) with TypeError; constructor resource
    failures propagate. The canonical result retains Decimal kind.
    """
    if isinstance(right, bool) or (not isinstance(right, (GeniaDecimal, int))):
        raise TypeError("unsupported operand type for exact Decimal arithmetic")
    left_d = _as_decimal(left)
    right_d = _as_decimal(right)
    return GeniaDecimal(left_d.coefficient * right_d.coefficient, left_d.exponent + right_d.exponent)


def _log10(power_of_ten: int) -> int:
    """Count divisions by ten for a caller-guaranteed positive power of ten.

    Returns zero for one. This helper does not validate its precondition and is
    not a general integer logarithm.
    """
    n = power_of_ten
    exp = 0
    while n > 1:
        n //= 10
        exp += 1
    return exp


def decimal_as_fraction(value: GeniaDecimal) -> tuple[int, int]:
    """Public accessor for a GeniaDecimal's exact (numerator, denominator).

    Denominator is always a positive power of ten. Used by R18 equality/key
    reconciliation (equality.py) to compare/bucket GeniaDecimal exactly
    against Integer and against itself, without duplicating the
    coefficient/exponent-to-fraction conversion.
    """
    return value._as_fraction()


def make_decimal_from_payload(coefficient: str, exponent: str) -> GeniaDecimal:
    """Materialize a GeniaDecimal from an R21 tagged Decimal IrLiteral payload.

    Consumes already-canonical base-10 strings; never constructs or
    consults a host binary float.
    """
    return GeniaDecimal(int(coefficient), int(exponent))


# ---------------------------------------------------------------------------
# E22-2: exact Rational runtime value (contract section 3)
# ---------------------------------------------------------------------------


def _gcd(a: int, b: int) -> int:
    """Return the positive Euclidean gcd of host integers, with (0, 0) mapped to one.

    The nonzero fallback supports fraction reduction; input types are assumed
    validated by callers.
    """
    a, b = abs(a), abs(b)
    while b:
        a, b = b, a % b
    return a or 1


@dataclass(frozen=True, eq=False)
class GeniaRational:
    """Exact reduced ratio of two arbitrary-precision Integers.

    Construct only through ``rational_from_integers`` (never directly),
    which enforces the canonical-form invariant: nonzero, gcd-reduced,
    positive denominator strictly greater than 1 (a reduced denominator
    of 1 collapses to a plain Integer and is never represented as
    GeniaRational -- see ``rational_from_integers``).
    """

    numerator: int
    denominator: int

    def __eq__(self, other):
        """Compare canonical numerator/denominator fields with another host Rational.

        Other kinds receive NotImplemented; equality.py owns Genia cross-kind
        mathematical equality rather than this limited Python dunder.
        """
        if isinstance(other, GeniaRational):
            return (
                self.numerator == other.numerator
                and self.denominator == other.denominator
            )
        return NotImplemented

    def __hash__(self):
        """Hash a type-tagged canonical host fraction tuple; Genia map keys use equality.py."""
        return hash((GeniaRational, self.numerator, self.denominator))

    def __repr__(self) -> str:
        # R23 contract section 2.3: canonical Rational display/debug atom
        # (`<numerator>/<denominator>`, no spaces, display == debug).
        """Return numerator/denominator without spaces, assuming canonical construction."""
        return f"{self.numerator}/{self.denominator}"

    __str__ = __repr__

    # -- E22-3 exact arithmetic: Rational is the top of the promotion
    # lattice (Integer < Decimal < Rational), so these accept Integer,
    # GeniaDecimal, and GeniaRational operands directly rather than
    # delegating anywhere -- see module docstring and _to_exact_fraction.
    def __add__(self, other):
        """Add exact-family operands and reduce to Rational or denominator-one Integer.

        Unsupported operands return NotImplemented; expansion/resource failures
        propagate. No Float64 coercion occurs.
        """
        return _rational_binop(self, other, lambda a, b: a + b)

    __radd__ = __add__

    def __sub__(self, other):
        """Subtract an exact-family operand and reduce the result, collapsing integral values.

        Unsupported operands return NotImplemented; expansion/resource failures
        propagate.
        """
        return _rational_binop(self, other, lambda a, b: a - b)

    def __rsub__(self, other):
        """Compute an exact-family operand minus this Rational in the original order.

        Reduce and collapse integral results; unsupported operands return
        NotImplemented and resource failures propagate.
        """
        return _rational_binop(other, self, lambda a, b: a - b)

    def __mul__(self, other):
        """Multiply exact-family fractions, reduce, and collapse denominator-one results.

        Unsupported operands return NotImplemented; expansion/resource failures
        propagate.
        """
        return _rational_mul(self, other)

    __rmul__ = __mul__

    def __neg__(self):
        # Negating the numerator alone preserves the gcd(numerator,
        # denominator) == 1 and denominator > 0 invariants, so direct
        # construction (bypassing rational_from_integers) is still canonical.
        """Return a Rational with negated numerator, preserving the canonical invariant.

        For an already canonical instance this needs no new reduction/resource check.
        """
        return GeniaRational(-self.numerator, self.denominator)

    def __pos__(self):
        """Return this immutable Rational unchanged, preserving object identity."""
        return self

    # E22-7 (contract section 10): ordering recognizes Integer, Decimal,
    # Rational, and Float64 (the exact/Float64 bridge). See numeric_order.
    def __lt__(self, other):
        """Test whether this value is less than the other numeric value.

        Delegate exact/Float64 comparison to numeric_order without rounding the
        exact operand. NaN yields False; a TypeError becomes NotImplemented for
        Python operator fallback. Resource-limit failures propagate.
        """
        try:
            order = numeric_order(self, other)
        except TypeError:
            return NotImplemented
        return False if order is None else order < 0

    def __le__(self, other):
        """Test whether this value is less than or equal to the other numeric value.

        Delegate exact/Float64 comparison to numeric_order without rounding the
        exact operand. NaN yields False; a TypeError becomes NotImplemented for
        Python operator fallback. Resource-limit failures propagate.
        """
        try:
            order = numeric_order(self, other)
        except TypeError:
            return NotImplemented
        return False if order is None else order <= 0

    def __gt__(self, other):
        """Test whether this value is greater than the other numeric value.

        Delegate exact/Float64 comparison to numeric_order without rounding the
        exact operand. NaN yields False; a TypeError becomes NotImplemented for
        Python operator fallback. Resource-limit failures propagate.
        """
        try:
            order = numeric_order(self, other)
        except TypeError:
            return NotImplemented
        return False if order is None else order > 0

    def __ge__(self, other):
        """Test whether this value is greater than or equal to the other numeric value.

        Delegate exact/Float64 comparison to numeric_order without rounding the
        exact operand. NaN yields False; a TypeError becomes NotImplemented for
        Python operator fallback. Resource-limit failures propagate.
        """
        try:
            order = numeric_order(self, other)
        except TypeError:
            return NotImplemented
        return False if order is None else order >= 0


def _to_exact_fraction(value: Any) -> tuple[int, int]:
    """Return (numerator, denominator > 0) for any exact-family value.

    Used only by Rational-participating arithmetic (E22-3): Integer,
    GeniaDecimal, and GeniaRational all have an exact rational value.
    Raises TypeError for anything else (bool included), which callers
    convert to NotImplemented so Python's operator protocol can still try
    the other operand's reflected method or a host TypeError.
    """
    if isinstance(value, bool):
        raise TypeError("unsupported operand type for exact Rational arithmetic")
    if isinstance(value, int):
        return value, 1
    if isinstance(value, GeniaDecimal):
        return value._as_fraction()
    if isinstance(value, GeniaRational):
        return value.numerator, value.denominator
    raise TypeError("unsupported operand type for exact Rational arithmetic")


def _rational_binop(left: Any, right: Any, op) -> Any:
    """Apply an integer operation to cross-multiplied exact-family fraction numerators.

    Return a reduced Rational or denominator-one Integer. TypeError during
    operand fraction conversion becomes NotImplemented; callback, resource and
    construction failures propagate. op is supplied by arithmetic dunders.
    """
    try:
        ln, ld = _to_exact_fraction(left)
        rn, rd = _to_exact_fraction(right)
    except TypeError:
        return NotImplemented
    return rational_from_integers(op(ln * rd, rn * ld), ld * rd)


def _rational_mul(left: Any, right: Any) -> Any:
    """Multiply exact-family fractions and reduce to Rational or an integral Integer.

    TypeError during operand conversion becomes NotImplemented; resource and
    construction failures propagate.
    """
    try:
        ln, ld = _to_exact_fraction(left)
        rn, rd = _to_exact_fraction(right)
    except TypeError:
        return NotImplemented
    return rational_from_integers(ln * rn, ld * rd)


def rational_from_integers(numerator: int, denominator: int) -> "int | GeniaRational":
    """Construct the canonical R22 Rational value from two Integers.

    Per contract section 3: divide both by their positive gcd, denominator
    is positive (sign carried by numerator), and a reduced denominator of
    1 collapses to a plain Integer rather than a GeniaRational. Raises
    TypeError deterministically for a zero denominator; callers are
    expected to have already validated both arguments are Integers. Raw and
    reduced magnitudes are checked against the private host resource bound;
    NumericResourceLimitError propagates rather than becoming an Outcome.
    """
    if denominator == 0:
        raise TypeError("rational expected a nonzero denominator")
    _check_resource_limit(numerator, denominator)
    divisor = _gcd(numerator, denominator)
    reduced_numerator = numerator // divisor
    reduced_denominator = denominator // divisor
    if reduced_denominator < 0:
        reduced_numerator = -reduced_numerator
        reduced_denominator = -reduced_denominator
    _check_resource_limit(reduced_numerator, reduced_denominator)
    if reduced_denominator == 1:
        return reduced_numerator
    return GeniaRational(reduced_numerator, reduced_denominator)


# ---------------------------------------------------------------------------
# E22-4: exact division and floor remainder (contract sections 7, 8)
# ---------------------------------------------------------------------------


def is_exact_numeric(value: Any) -> bool:
    """True for a value in the R22 exact family: Integer, Decimal, Rational."""
    if isinstance(value, bool):
        return False
    return isinstance(value, (int, GeniaDecimal, GeniaRational))


def _exact_is_zero(value: Any) -> bool:
    """Recognize zero Integers/Decimals, excluding bool and other kinds.

    Assume Rational instances are canonical and nonzero because the factory
    collapses zero fractions to Integer; this is not a general numeric validator.
    """
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return value == 0
    if isinstance(value, GeniaDecimal):
        return value.is_zero()
    # A GeniaRational instance can never denote zero: rational_from_integers
    # collapses a zero numerator to plain Integer 0 before construction.
    return False


def _terminates_in_base10(denominator: int) -> bool:
    """True when `denominator` (already positive, already reduced against
    its numerator) has no prime factors other than 2 and 5 -- contract
    section 7: "A reduced quotient terminates in base 10 exactly when its
    denominator has no prime factors other than 2 and 5."
    """
    n = denominator
    while n % 2 == 0:
        n //= 2
    while n % 5 == 0:
        n //= 5
    return n == 1


def _decimal_from_reduced_fraction(numerator: int, denominator: int) -> GeniaDecimal:
    """Build the exact GeniaDecimal for numerator/denominator.

    Caller guarantees denominator is positive and _terminates_in_base10.
    """
    twos = 0
    n = denominator
    while n % 2 == 0:
        n //= 2
        twos += 1
    fives = 0
    while n % 5 == 0:
        n //= 5
        fives += 1
    scale = max(twos, fives)
    scaled_numerator = numerator * (2 ** (scale - twos)) * (5 ** (scale - fives))
    return GeniaDecimal(scaled_numerator, -scale)


def exact_divide(left: Any, right: Any) -> Any:
    """Exact `/` per contract section 7.

    Both operands must already be known exact-family values (see
    `is_exact_numeric`). Raises ZeroDivisionError -- not TypeError -- for
    division by exact zero, deliberately distinct from the evaluator's
    generic mixed-type TypeError-to-none(type-error) handling: division by
    zero is deterministic numeric misuse that terminates evaluation (this
    already-established behavior, e.g. actor handler failure, predates R22
    and is preserved here), not a value the caller silently continues with.

    The division-result table (section 7) is precise about which cells can
    ever become Decimal: only when a Decimal operand participates. Pure
    Integer/Integer division is Integer-when-evenly-divisible or Rational
    -- never Decimal, even when the reduced denominator would otherwise
    terminate in base 10 (`1 / 2` is Rational `1/2`, not Decimal `0.5`).
    Any Rational operand always yields Rational (subject to the same
    denominator-one collapse `rational_from_integers` already applies).
    """
    if _exact_is_zero(right):
        raise ZeroDivisionError("exact division by zero")
    ln, ld = _to_exact_fraction(left)
    rn, rd = _to_exact_fraction(right)
    numerator = ln * rd
    denominator = ld * rn
    if denominator < 0:
        numerator, denominator = -numerator, -denominator
    divisor = _gcd(numerator, denominator)
    numerator //= divisor
    denominator //= divisor
    if isinstance(left, GeniaRational) or isinstance(right, GeniaRational):
        return rational_from_integers(numerator, denominator)
    if isinstance(left, int) and isinstance(right, int):
        if denominator == 1:
            return numerator
        return rational_from_integers(numerator, denominator)
    # A GeniaDecimal operand participates (and no Rational): Decimal when
    # the reduced quotient terminates in base 10, else Rational. Decimal
    # participation retains Decimal kind even for an integral quotient,
    # matching section 6's established rule for +, -, *.
    if _terminates_in_base10(denominator):
        return _decimal_from_reduced_fraction(numerator, denominator)
    return rational_from_integers(numerator, denominator)


def exact_remainder(left: Any, right: Any) -> Any:
    """Exact `%` (floor remainder) per contract section 8.

    q = floor(left / right); left % right = left - q * right, using the
    same exact-family promotion rule as +, -, * (reused directly here via
    the already-established arithmetic dunders) rather than section 7's
    division-domain-selection rule. Raises ZeroDivisionError for a zero
    divisor, for the same reason exact_divide does.
    """
    if _exact_is_zero(right):
        raise ZeroDivisionError("exact remainder by zero")
    ln, ld = _to_exact_fraction(left)
    rn, rd = _to_exact_fraction(right)
    quotient_numerator = ln * rd
    quotient_denominator = ld * rn
    if quotient_denominator < 0:
        quotient_numerator, quotient_denominator = -quotient_numerator, -quotient_denominator
    floor_quotient = quotient_numerator // quotient_denominator
    return left - (floor_quotient * right)


# ---------------------------------------------------------------------------
# E22-5: explicit Float64 value and conversions (contract sections 4, 5)
# ---------------------------------------------------------------------------
#
# Float64 has no dedicated wrapper class: a Python float already is exactly
# one IEEE-754 binary64 bit pattern, which is precisely what the contract
# defines Float64 to be. R18 (equality.py) already treats host float as a
# first-class Genia kind with correct NaN/signed-zero/infinity semantics,
# so reusing it here introduces no new runtime type.


def to_float64(value: Any) -> float:
    """`float64(value)` per contract section 4.

    Accepts an exact numeric value (Integer/Decimal/Rational) or an
    existing Float64 (returned unchanged). Exact input is converted using
    round-to-nearest, ties-to-even: `numerator / denominator` on Python's
    arbitrary-precision ints IS specified and implemented by CPython to be
    correctly rounded to the nearest representable float (ties-to-even),
    which is exactly what this conversion needs and why exact_divide/
    exact_remainder's own `_to_exact_fraction` helper is reused here rather
    than any float()-of-text or float()-of-Decimal path. Exact magnitude
    beyond the largest finite binary64 value fails (Python's int/int true
    division already raises OverflowError in exactly that case, rather
    than silently producing infinity) instead of the caller getting a
    silent infinity. Exact mathematical zero converts to positive Float64
    zero: Integer 0, canonical GeniaDecimal zero (no negative-zero
    identity -- see numeric_runtime module), and the impossibility of a
    zero-valued GeniaRational (it always collapses to Integer 0) mean
    `numerator` is never negative when the exact value is zero, so
    `numerator / denominator` already yields +0.0 natively.
    """
    if isinstance(value, bool):
        raise TypeError("float64 expected a numeric value, received bool")
    if isinstance(value, float):
        return value
    if not is_exact_numeric(value):
        raise TypeError(
            f"float64 expected a numeric value, received {type(value).__name__}"
        )
    numerator, denominator = _to_exact_fraction(value)
    try:
        return numerator / denominator
    except OverflowError:
        raise OverflowError(
            "float64: exact magnitude exceeds the largest finite binary64 value"
        ) from None


def exact(value: Any) -> Any:
    """`exact(value)` per contract section 5.

    Integer/Decimal/Rational are returned unchanged. A finite Float64
    converts to the Decimal denoting the exact real value its binary64
    bits represent -- not the shortest human spelling that round-trips to
    it. `float.as_integer_ratio()` returns the *exact* (numerator,
    denominator) pair for the float with no rounding (CPython guarantees
    this; the denominator is always a power of two, or 1 for an integral
    value), so this never goes through float repr/str text. Since the
    denominator is a power of two, scaling both numerator and denominator
    by the matching power of five turns it into an exact power-of-ten
    denominator, which is precisely what GeniaDecimal's
    coefficient/exponent form represents -- so this reconstruction is
    exact by construction, not an approximation. Float64 +0.0/-0.0 both
    convert to canonical Decimal zero (GeniaDecimal has no negative-zero
    identity). NaN and +/-infinity are conversion failures.
    """
    if isinstance(value, bool):
        raise TypeError("exact expected a numeric value, received bool")
    if isinstance(value, (int, GeniaDecimal, GeniaRational)):
        return value
    if isinstance(value, float):
        if value != value:  # NaN is the only value unequal to itself
            raise ValueError("exact expected a finite value, received NaN")
        if value in (float("inf"), float("-inf")):
            raise ValueError("exact expected a finite value, received an infinity")
        if value == 0.0:
            return GeniaDecimal(0, 0)
        numerator, denominator = value.as_integer_ratio()
        power_of_two = denominator.bit_length() - 1  # denominator == 2**power_of_two
        coefficient = numerator * (5**power_of_two)
        return GeniaDecimal(coefficient, -power_of_two)
    raise TypeError(f"exact expected a numeric value, received {type(value).__name__}")


# ---------------------------------------------------------------------------
# E22-6: Float64 arithmetic and mixed-domain rejection (contract section 9)
# ---------------------------------------------------------------------------
#
# Float64-with-Float64 arithmetic needs no new implementation: a Python
# float already IS one IEEE-754 binary64 value, and its native +, -, *, /
# operators are already round-to-nearest-ties-to-even (that is what
# hardware/CPython float arithmetic is). Unary negation is likewise
# already correct native float behavior. Only two things are this slice's
# actual work: (1) division/remainder by Float64 zero must be deterministic
# misuse -- Python's native float already raises ZeroDivisionError rather
# than silently producing infinity/NaN, so this only needs a clearer,
# explicitly-authored message; (2) arithmetic mixing a bare Float64 with
# any exact-family operand must be rejected, which Python's native numeric
# tower does NOT do on its own for plain int (an `int` and `float` freely
# interoperate via Python's own arithmetic) -- this is the one gap the
# evaluator must explicitly close.


def is_mixed_exact_and_float64(left: Any, right: Any) -> bool:
    """True when exactly one of left/right is Float64 and the other is
    exact-family (Integer/Decimal/Rational). Contract section 9: such
    arithmetic must be rejected; the caller must explicitly convert with
    float64(...) or exact(...) first.
    """
    left_is_float = isinstance(left, float)
    right_is_float = isinstance(right, float)
    if left_is_float == right_is_float:
        return False
    other = right if left_is_float else left
    return is_exact_numeric(other)


# ---------------------------------------------------------------------------
# E22-7: mathematical comparison (contract section 10.1, 10.2)
# ---------------------------------------------------------------------------


def _magnitude_kind(value: Any) -> tuple:
    """Classify one comparison operand.

    Returns ("nan",), ("inf", sign) with sign +1/-1, or
    ("finite", numerator, denominator). Raises TypeError for anything not
    numeric-comparable (mirrors the exact-family/Float64 boundary this
    slice defines -- no other value kind participates in `<`/`<=`/`>`/`>=`).
    """
    if isinstance(value, bool):
        raise TypeError("unsupported operand type for numeric comparison")
    if isinstance(value, int):
        return ("finite", value, 1)
    if isinstance(value, GeniaDecimal):
        return ("finite", *value._as_fraction())
    if isinstance(value, GeniaRational):
        return ("finite", value.numerator, value.denominator)
    if isinstance(value, float):
        if value != value:  # NaN
            return ("nan",)
        if value == float("inf"):
            return ("inf", 1)
        if value == float("-inf"):
            return ("inf", -1)
        return ("finite", *value.as_integer_ratio())
    raise TypeError("unsupported operand type for numeric comparison")


def _float_shortest_roundtrip_coefficient_exponent(value: float) -> tuple[int, int]:
    """(coefficient, exponent) for `value`'s shortest round-trip decimal.

    `repr(float)` is CPython's own shortest decimal spelling that parses
    back to the identical binary64 bits under round-to-nearest/ties-to-
    even -- exactly the R23 contract section 2.4 requirement -- for a
    finite, non-zero value. `decimal.Decimal(repr(value))` parses that text
    exactly (fixed or scientific) into an exact coefficient/exponent pair,
    which `_canonicalize` then reduces to GeniaDecimal canonical form
    (trailing base-10 zeros stripped) so `_canonical_decimal_text` can
    render it with the same fixed/scientific rule Decimal uses.
    """
    sign, digit_tuple, exponent = _decimal_module.Decimal(repr(value)).as_tuple()
    coefficient = int("".join(str(d) for d in digit_tuple))
    if sign:
        coefficient = -coefficient
    return _canonicalize(coefficient, exponent)


def float64_finite_canonical_text(value: float) -> str:
    """Canonical shortest-roundtrip decimal text for a *finite* Float64.

    This is the unwrapped digit sequence `format_float64` below wraps in
    the `float64(...)` display/debug atom (contract section 2.4), and is
    also what the strict generic JSON boundary (contract section 4.4)
    emits verbatim as a bare JSON number token -- the two surfaces share
    this one computation rather than each deriving their own digits.
    Caller must have already excluded NaN/infinity; zero's sign is
    preserved in the text (Float64 has a real +0.0/-0.0 distinction).
    """
    if value == 0.0:
        negative = math.copysign(1.0, value) < 0
        return "-0.0" if negative else "0.0"
    coefficient, exponent = _float_shortest_roundtrip_coefficient_exponent(value)
    return _canonical_decimal_text(coefficient, exponent)


def format_float64(value: float) -> str:
    """Render a Float64 value per R23 contract section 2.4.

    `float64(<shortest-roundtrip-decimal>)`, with signed zero and non-
    finite spellings handled explicitly (Float64, unlike GeniaDecimal, has
    a real +0.0/-0.0 distinction and can be NaN/infinity). Display and
    debug are identical -- this is the one Float64 rendering function.
    """
    if value != value:  # NaN is the only value unequal to itself
        return "float64(nan)"
    if value == float("inf"):
        return "float64(inf)"
    if value == float("-inf"):
        return "float64(-inf)"
    return f"float64({float64_finite_canonical_text(value)})"


def stable_json_decimal(value: Any) -> bool:
    """R23 contract section 4.2: is `value` JSON-number-encodable?

    Implements the algorithm literally, but collapses steps 3-5 (recompute
    the canonical shortest-roundtrip decimal for the converted binary64
    bits, reparse it as Decimal, compare for mathematical equality) into a
    single canonical `(coefficient, exponent)` tuple comparison against
    `value`'s own fields. This is valid, not a shortcut that changes the
    result: `GeniaDecimal.__init__` already canonicalizes on construction
    (zero is always exactly `(0, 0)`; a nonzero coefficient's magnitude
    has no trailing base-10 zeros -- see `_canonicalize`), so canonical
    form is a unique representative of mathematical value, and comparing
    canonical tuples directly *is* the "mathematically equal" check step 5
    asks for -- there is no separate Decimal value that could compare
    mathematically equal to `value` while differing in canonical form.

    Step 1 (round-to-nearest/ties-to-even binary64 conversion) reuses the
    same native arbitrary-precision `int / int` true division `to_float64`
    already documents and relies on for this exact property, computed
    directly from `value`'s own exact `(numerator, denominator)` fraction
    rather than going through `to_float64` itself, so this function can
    distinguish overflow/underflow (both simply `False` here) from a
    genuinely representable value without `to_float64`'s own
    caller-facing `OverflowError`. Input must be GeniaDecimal (other kinds
    raise TypeError); fraction-expansion resource failures propagate rather
    than returning False. This predicate establishes only numeric stability,
    not acceptance of an enclosing JSON value.
    """
    if not isinstance(value, GeniaDecimal):
        raise TypeError(
            f"stable_json_decimal expected a Decimal value, received {type(value).__name__}"
        )
    if value.is_zero():
        return True
    numerator, denominator = value._as_fraction()
    try:
        as_float = numerator / denominator
    except OverflowError:
        # Step 2: conversion overflows to infinity.
        return False
    if as_float == 0.0 or math.isinf(as_float):
        # Step 2: nonzero value underflows to zero (or, defensively,
        # overflows to a non-finite float via some other path).
        return False
    coefficient, exponent = _float_shortest_roundtrip_coefficient_exponent(as_float)
    return coefficient == value.coefficient and exponent == value.exponent


def rational_terminating_decimal(value: "GeniaRational") -> "GeniaDecimal | None":
    """R23 contract section 4.3: the exact Decimal equivalent of `value`
    when one exists, else `None`.

    A reduced fraction `numerator/denominator` has a finite base-10
    expansion exactly when `denominator`'s prime factorization contains
    only 2s and 5s (the standard number-theory characterization of
    terminating decimals in base 10, whose prime factors are 2 and 5).
    `GeniaRational` is always already reduced (gcd(numerator,
    denominator) == 1, denominator > 1 -- see the class docstring), so no
    further reduction is needed here.

    When finite, this computes the exact equivalent Decimal using only
    integer arithmetic -- no `float(...)` cast anywhere in this path.
    Strip 2s and 5s from `denominator` by trial division, counting each;
    let `k` be the larger count. Multiplying numerator and denominator by
    the complementary powers of 2 and 5 turns the denominator into
    exactly `10 ** k` (since 2**k * 5**k == 10**k), so the resulting
    coefficient over `10 ** k` is the exact value -- `GeniaDecimal`'s own
    constructor then canonicalizes it (stripping any trailing base-10
    zeros) the same as any other Decimal.
    """
    denominator = value.denominator
    twos = 0
    while denominator % 2 == 0:
        denominator //= 2
        twos += 1
    fives = 0
    while denominator % 5 == 0:
        denominator //= 5
        fives += 1
    if denominator != 1:
        # A prime factor other than 2 or 5 survives: the expansion is
        # non-terminating (e.g. 1/3, 2/7, 1/6 -- 6 == 2*3 still has the
        # non-2/5 factor 3).
        return None
    k = max(twos, fives)
    coefficient = value.numerator * (2 ** (k - twos)) * (5 ** (k - fives))
    return GeniaDecimal(coefficient, -k)


def numeric_order(left: Any, right: Any) -> "int | None":
    """Return -1/0/1 for left vs right, or None when unordered (NaN
    involved). Raises TypeError when either operand is not numeric.

    Covers the full exact family (Integer/Decimal/Rational, mathematical
    value, arbitrary precision, never rounded) plus the explicit Float64
    bridge (contract section 10.2): a finite Float64 compares using its
    own exact represented value via `as_integer_ratio()` -- the exact
    operand is never rounded to Float64 to compare it -- and infinities
    use extended-real ordering (below/above every finite exact value).
    """
    left_kind = _magnitude_kind(left)
    right_kind = _magnitude_kind(right)
    if left_kind[0] == "nan" or right_kind[0] == "nan":
        return None
    if left_kind[0] == "inf" and right_kind[0] == "inf":
        left_sign, right_sign = left_kind[1], right_kind[1]
        return (left_sign > right_sign) - (left_sign < right_sign)
    if left_kind[0] == "inf":
        return left_kind[1]
    if right_kind[0] == "inf":
        return -right_kind[1]
    _, left_numerator, left_denominator = left_kind
    _, right_numerator, right_denominator = right_kind
    lhs = left_numerator * right_denominator
    rhs = right_numerator * left_denominator
    return (lhs > rhs) - (lhs < rhs)
