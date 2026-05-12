"""
J.A.R.V.I.S. — Calculator & Math Engine
Evaluates mathematical expressions, unit conversions, and
symbolic math (derivatives, integrals, factoring, solve).

Tier 1: sympy  — symbolic math (exact results, solving equations)
Tier 2: numexpr — fast numerical evaluation
Tier 3: safe eval — basic arithmetic fallback (no imports, no exec)
"""

import re


# ── Safe character whitelist for fallback eval ───────────────────────────────

_SAFE_PATTERN = re.compile(r"^[\d\s\+\-\*\/\%\(\)\.\,\^eE]+$")

# ── Unit conversion table ─────────────────────────────────────────────────────

_CONVERSIONS: dict[str, dict[str, float]] = {
    # Length (base: metre)
    "km":   {"m": 1000,      "miles": 0.621371, "cm": 100000,  "ft": 3280.84, "in": 39370.1},
    "m":    {"km": 0.001,    "miles": 0.000621, "cm": 100,     "ft": 3.28084, "in": 39.3701},
    "cm":   {"m": 0.01,      "mm": 10,          "in": 0.393701},
    "mm":   {"cm": 0.1,      "m": 0.001,        "in": 0.0393701},
    "miles":{"km": 1.60934,  "m": 1609.34,      "ft": 5280},
    "ft":   {"m": 0.3048,    "in": 12,          "cm": 30.48},
    "in":   {"cm": 2.54,     "ft": 0.0833333,   "m": 0.0254},
    "yards":{"m": 0.9144,    "ft": 3,           "in": 36},
    # Mass (base: kg)
    "kg":   {"g": 1000,      "lbs": 2.20462,    "oz": 35.274},
    "g":    {"kg": 0.001,    "lbs": 0.00220462, "oz": 0.035274},
    "lbs":  {"kg": 0.453592, "g": 453.592,      "oz": 16},
    "oz":   {"kg": 0.0283495,"g": 28.3495,      "lbs": 0.0625},
    "tons": {"kg": 1000,     "lbs": 2204.62},
    # Temperature (handled separately)
    # Speed (base: m/s)
    "mph":  {"km/h": 1.60934, "m/s": 0.44704, "knots": 0.868976},
    "km/h": {"mph": 0.621371, "m/s": 0.277778,"knots": 0.539957},
    "m/s":  {"km/h": 3.6,     "mph": 2.23694, "knots": 1.94384},
    "knots":{"km/h": 1.852,   "mph": 1.15078, "m/s": 0.514444},
    # Data (base: bytes)
    "gb":   {"mb": 1024,     "kb": 1048576,   "tb": 0.000977},
    "mb":   {"kb": 1024,     "gb": 0.000977,  "bytes": 1048576},
    "tb":   {"gb": 1024,     "mb": 1048576},
    "kb":   {"mb": 0.000977, "bytes": 1024},
    # Time
    "hours":  {"minutes": 60, "seconds": 3600, "days": 0.0416667},
    "minutes":{"hours": 0.0166667, "seconds": 60},
    "days":   {"hours": 24, "minutes": 1440, "seconds": 86400, "weeks": 0.142857},
    "weeks":  {"days": 7,   "hours": 168,    "minutes": 10080},
}


class Calculator:

    @staticmethod
    def calculate(expression: str) -> str:
        """
        Evaluate a mathematical expression.
        Supports: basic arithmetic, powers, sqrt, log, sin/cos/tan,
        symbolic algebra, equation solving, derivatives, integrals.
        """
        expr = expression.strip()

        # ── Symbolic math (sympy) ─────────────────────────────────────────
        try:
            return Calculator._sympy_solve(expr)
        except Exception:
            pass

        # ── Basic safe arithmetic ─────────────────────────────────────────
        return Calculator._safe_eval(expr)

    @staticmethod
    def convert_units(value: float, from_unit: str, to_unit: str) -> str:
        """Convert a value between units."""
        f = from_unit.lower().strip()
        t = to_unit.lower().strip()

        # Temperature (special case)
        if f in ("c", "celsius") and t in ("f", "fahrenheit"):
            result = value * 9 / 5 + 32
            return f"{value}°C = {result:.2f}°F"
        if f in ("f", "fahrenheit") and t in ("c", "celsius"):
            result = (value - 32) * 5 / 9
            return f"{value}°F = {result:.2f}°C"
        if f in ("c", "celsius") and t in ("k", "kelvin"):
            return f"{value}°C = {value + 273.15:.2f}K"
        if f in ("k", "kelvin") and t in ("c", "celsius"):
            return f"{value}K = {value - 273.15:.2f}°C"

        # Table lookup
        conversions = _CONVERSIONS.get(f, {})
        if t in conversions:
            result = value * conversions[t]
            return f"{value} {from_unit} = {result:.4g} {to_unit}"

        # Reverse lookup
        conversions_rev = _CONVERSIONS.get(t, {})
        if f in conversions_rev:
            result = value / conversions_rev[f]
            return f"{value} {from_unit} = {result:.4g} {to_unit}"

        return (
            f"I don't have a direct conversion from {from_unit} to {to_unit} in my tables, sir. "
            f"Let me know if you'd like me to calculate it a different way."
        )

    # ── Internal: sympy ───────────────────────────────────────────────────────

    @staticmethod
    def _sympy_solve(expr: str) -> str:
        import sympy as sp
        from sympy.parsing.sympy_parser import (
            parse_expr, standard_transformations,
            implicit_multiplication_application, convert_xor
        )
        transforms = standard_transformations + (
            implicit_multiplication_application, convert_xor
        )

        x, y, z, n = sp.symbols("x y z n")
        local_dict = {
            "x": x, "y": y, "z": z, "n": n,
            "pi": sp.pi, "e": sp.E,
        }

        # Solve equation  →  "solve x^2 - 4 = 0 for x"
        solve_match = re.search(
            r"solve\s+(.+?)\s+for\s+([a-zA-Z])", expr, re.IGNORECASE
        )
        if solve_match:
            eq_str, var_str = solve_match.group(1), solve_match.group(2)
            var = sp.Symbol(var_str)
            # parse both sides of "="
            if "=" in eq_str:
                lhs, rhs = eq_str.split("=", 1)
                lhs_e = parse_expr(lhs.strip(), local_dict=local_dict, transformations=transforms)
                rhs_e = parse_expr(rhs.strip(), local_dict=local_dict, transformations=transforms)
                eq = sp.Eq(lhs_e, rhs_e)
            else:
                eq = parse_expr(eq_str.strip(), local_dict=local_dict, transformations=transforms)
            solutions = sp.solve(eq, var)
            return f"Solution: {var} = {solutions}"

        # Derivative  →  "derivative of x^3 + 2x" / "d/dx x^3"
        diff_match = re.search(
            r"(?:derivative|diff(?:erentiate)?|d/d([a-zA-Z]))\s+(?:of\s+)?(.+)", expr, re.IGNORECASE
        )
        if diff_match:
            var_str = diff_match.group(1) or "x"
            expr_str = diff_match.group(2)
            e = parse_expr(expr_str, local_dict=local_dict, transformations=transforms)
            result = sp.diff(e, sp.Symbol(var_str))
            return f"d/d{var_str} [{sp.latex(e)}]  =  {result}  ≈  {sp.latex(result)}"

        # Integral  →  "integral of sin(x)"
        int_match = re.search(
            r"(?:integral|integrate)\s+(?:of\s+)?(.+?)(?:\s+d([a-zA-Z]))?$", expr, re.IGNORECASE
        )
        if int_match:
            expr_str = int_match.group(1)
            var_str  = int_match.group(2) or "x"
            e = parse_expr(expr_str, local_dict=local_dict, transformations=transforms)
            result = sp.integrate(e, sp.Symbol(var_str))
            return f"∫ [{expr_str}] d{var_str}  =  {result}  +  C"

        # Factor  →  "factor x^2 - 1"
        if re.match(r"factor\s+", expr, re.IGNORECASE):
            expr_str = re.sub(r"^factor\s+", "", expr, flags=re.IGNORECASE)
            e = parse_expr(expr_str, local_dict=local_dict, transformations=transforms)
            return f"Factored: {sp.factor(e)}"

        # Simplify  →  "simplify (x^2 - 1)/(x - 1)"
        if re.match(r"simplify\s+", expr, re.IGNORECASE):
            expr_str = re.sub(r"^simplify\s+", "", expr, flags=re.IGNORECASE)
            e = parse_expr(expr_str, local_dict=local_dict, transformations=transforms)
            return f"Simplified: {sp.simplify(e)}"

        # General expression → evaluate numerically if possible
        e = parse_expr(expr, local_dict=local_dict, transformations=transforms)
        numeric = e.evalf()
        if numeric == e:
            return str(numeric)
        return f"{e}  =  {numeric}"

    # ── Internal: safe arithmetic eval ───────────────────────────────────────

    @staticmethod
    def _safe_eval(expr: str) -> str:
        # Replace ^ with ** for exponentiation
        cleaned = expr.replace("^", "**")

        if not _SAFE_PATTERN.match(cleaned.replace("**", "")):
            return (
                f"I couldn't evaluate '{expr}', sir. "
                f"Try a clearer expression or ask me to 'solve', 'integrate', or 'differentiate'."
            )
        try:
            result = eval(cleaned, {"__builtins__": {}}, {})  # noqa: S307 — whitelist guarded
            return f"{expr} = {result}"
        except Exception as e:
            return f"Calculation error: {e}"
