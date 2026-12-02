"""Safe math evaluation (AST-based, never eval) with Arabic-friendly normalisation."""
from __future__ import annotations

import ast
import math
import operator
import re
from typing import Any

from . import Tool

# ---------------------------------------------------------------------------
# AST evaluator
# ---------------------------------------------------------------------------
_BIN = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCS: dict[str, Callable[..., Any]] = {
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "atan2": math.atan2,
    "log": lambda x, base=math.e: math.log(x, base),
    "log10": math.log10,
    "log2": math.log2,
    "exp": math.exp,
    "abs": abs,
    "round": round,
    "floor": math.floor,
    "ceil": math.ceil,
    "factorial": lambda n: math.factorial(int(n)) if abs(n) <= 5000 else _refuse("factorial argument too large"),
    "gcd": math.gcd,
    "lcm": math.lcm,
    "min": min,
    "max": max,
    "pow": pow,
    "hypot": math.hypot,
    "degrees": math.degrees,
    "radians": math.radians,
}
_CONSTS = {"pi": math.pi, "e": math.e, "tau": math.tau}
_FUNCTION_NAMES = "|".join(sorted(_FUNCS, key=len, reverse=True))


def _refuse(msg: str) -> Any:
    raise ValueError(msg)


class _SafeEval(ast.NodeVisitor):
    def visit_Expression(self, node: ast.Expression) -> Any:  # noqa: N802
        return self.visit(node.body)

    def visit_Constant(self, node: ast.Constant) -> Any:  # noqa: N802
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError(f"only numbers are allowed, got {node.value!r}")
        return node.value

    def visit_Name(self, node: ast.Name) -> Any:  # noqa: N802
        name = node.id.lower()
        if name in _CONSTS:
            return _CONSTS[name]
        raise ValueError(f"unknown identifier '{node.id}'")

    def visit_BinOp(self, node: ast.BinOp) -> Any:  # noqa: N802
        op = _BIN.get(type(node.op))
        if op is None:
            raise ValueError(f"unsupported operator {type(node.op).__name__}")
        left = self.visit(node.left)
        right = self.visit(node.right)
        if op is operator.pow and (abs(right) > 512 or (abs(left) > 10**6 and abs(right) > 64)):
            raise ValueError("exponent too large")
        return op(left, right)

    def visit_UnaryOp(self, node: ast.UnaryOp) -> Any:  # noqa: N802
        op = _UNARY.get(type(node.op))
        if op is None:
            raise ValueError("unsupported unary operator")
        return op(self.visit(node.operand))

    def visit_Call(self, node: ast.Call) -> Any:  # noqa: N802
        if not isinstance(node.func, ast.Name) or node.func.id.lower() not in _FUNCS:
            raise ValueError("unknown function")
        if node.keywords:
            raise ValueError("keyword arguments are not allowed")
        return _FUNCS[node.func.id.lower()](*[self.visit(a) for a in node.args])

    def generic_visit(self, node: ast.AST) -> Any:
        raise ValueError(f"unsupported syntax: {type(node).__name__}")


def evaluate(expression: str) -> Any:
    """Evaluate a normalised numeric expression or raise ValueError."""
    tree = ast.parse(expression.strip() or "0", mode="eval")
    return _SafeEval().visit(tree)


# ---------------------------------------------------------------------------
# normalisation helpers
# ---------------------------------------------------------------------------
_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_ALLOWED_RUN = re.compile(r"[0-9+\-*/%().,\sa-z]+")
_ALLOWED_WORDS = re.compile(
    rf"\b(?!(?:{_FUNCTION_NAMES}|pi|tau|e)\b)[a-z_]+", re.IGNORECASE
)


def normalize_math(text: str) -> str:
    """Fold Arabic digits/words and unicode operators into plain ASCII math."""
    t = text.lower()
    t = _DIACRITICS.sub("", t)
    t = t.translate(_DIGITS).replace("٫", ".").replace("٬", "")
    t = t.replace("×", "*").replace("÷", "/").replace("^", "**")
    t = re.sub(r"[−–—]", "-", t)
    t = re.sub(r"[\[\{]", "(", t)
    t = re.sub(r"[\]\}]", ")", t)

    # roots: "جذر 144", "جذر 144" with lam, "square root of 144", "sqrt 144"
    t = re.sub(r"(?:جذر\s*(?:تربيعي\s*)?(?:لـ|ل)?\s*|square\s+root\s+of\s+|sqrt\s+)(\d+(?:\.\d+)?|\([^()]*\))", r"sqrt(\1)", t)
    t = re.sub(r"جذر\s*(?:تربيعي\s*)?(?:لـ|ل)?\s*", "sqrt", t)

    # words -> operators ("ثم" = "then" chains steps: "2450 ثم أضف 37")
    t = re.sub(r"\b(?:مرفوع\s+(?:ل|الى|إلى)\s+(?:القوة|القوه)\s+|إلى\s+قوة\s+|الى\s+قوه\s+|to\s+the\s+power\s+of\s+|power\s+of\s+|أس|اس)\s*", "**", t)
    t = re.sub(r"\b(?:ثم\s+|and\s+then\s+|then\s+)?(?:اضف|أضف|add(?:ed)?(?:\s+to)?|plus|زائد|مجموع|جمع)\b", "+", t)
    t = re.sub(r"\b(?:ثم\s+|and\s+then\s+|then\s+)?(?:انقص|أنقص|أنقص|اطرح|إطرح|يطرح|ناقص|طرح|minus|subtract)\b", "-", t)
    t = re.sub(r"\b(?:ثم\s+|and\s+then\s+|then\s+)?(?:اضرب|أضرب|ضرب|مضروب\s*في|times|multipl(?:y|ied)(?:\s+by)?)\b", "*", t)
    t = re.sub(r"\b(?:ثم\s+|and\s+then\s+|then\s+)?(?:اقسم\s+على|أقسم\s+على|قسمة|مقسوم\s+على|divid(?:e|ed)(?:\s+by)?|over)\b\s*(?:على)?", "/", t)
    t = re.sub(r"(?<=\d)\s*على\s*(?=[\d(])", "/", t)
    t = re.sub(r"\b(?:باقي\s+القسمة|باقي\s+قسمة|modulo|mod)\b", "%", t)
    t = re.sub(r"\bequals?\b|=|يساوي", " = ", t)

    # percentages: "15% من 240" / "15% of 240" -> ((15/100)*240)
    t = re.sub(
        r"(\d+(?:\.\d+)?)\s*(?:%|بالمائه|بالمئة|في\s*المائه|في\s*المئة)\s*(?:of|من|منه)\s*(\d+(?:\.\d+)?)",
        r"((\1/100)*\2)",
        t,
    )
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    return t


def _clean_run(run: str) -> str:
    run = _ALLOWED_WORDS.sub(" ", run)
    run = re.sub(r"\s+", " ", run).strip(" ,=")
    return run


def extract_expression(text: str) -> str | None:
    """Find the longest evaluable math expression inside free text (any language)."""
    t = normalize_math(text)
    best: str | None = None
    for run in _ALLOWED_RUN.findall(t):
        candidate = _clean_run(run)
        if not re.search(r"\d", candidate):
            continue
        if not re.search(r"[+\-*/%]|\b(?:sqrt|log|log10|log2|sin|cos|tan|exp|factorial|abs|round|min|max|pow|gcd|lcm|floor|ceil)\s*\(", candidate):
            continue
        candidate = _trim_to_valid(candidate)
        if candidate and (best is None or len(candidate) > len(best)):
            best = candidate
    return best


def _trim_to_valid(candidate: str) -> str | None:
    """Drop trailing junk (dangling operators/brackets/words) until the expression parses.

    Never trims a trailing *digit*: that would silently turn e.g. ``9 ** 99999`` into
    ``9 ** 99`` — an expression the caller never asked for.
    """
    run = candidate
    for _ in range(12):
        try:
            evaluate(run)
            return run
        except Exception:  # noqa: BLE001
            if not run or run[-1].isdigit():
                return None
            new = run[:-1].rstrip(" ,=")
            if len(new) < 3 or new == run:
                return None
            run = new
    return None


def calculate(expression: str) -> str:
    """Tool entry point. Returns a human/LLM readable string.

    Tries the whole (normalised) input first; if that is not valid math — e.g. the
    model passed a sentence — falls back to the longest valid expression inside it.
    """
    expr = _clean_run(normalize_math(expression))
    candidates = [expr]
    extracted = extract_expression(expression)
    if extracted and extracted != expr:
        candidates.append(extracted)

    value: Any = None
    last_error: Exception | None = None
    for candidate in candidates:
        if not candidate or not re.search(r"[+\-*/%]|\(", candidate):
            continue
        try:
            value = evaluate(candidate)
            expr = candidate
            break
        except ZeroDivisionError:
            return "ERROR: division by zero (القسمة على صفر)"
        except Exception as exc:  # noqa: BLE001
            last_error = exc
    if value is None:
        detail = f" ({last_error})" if last_error else ""
        return f"ERROR: no valid math expression found in '{expression}'{detail}"
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return "ERROR: result is not a finite number"
        value = int(value) if value.is_integer() else round(value, 10)
    return f"{expr} = {value}"


CALCULATOR_TOOL = Tool(
    name="calculator",
    description=(
        "Evaluate a math expression safely. Supports + - * / // % ** parentheses and functions "
        f"({_FUNCTION_NAMES}), constants pi/e. Accepts Arabic-Indic digits and words like زائد/ناقص/ضرب/قسمة/جذر. "
        "Use for ANY arithmetic instead of guessing. / احسب تعبيراً رياضياً بدقة."
    ),
    parameters={
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "The expression to evaluate, e.g. '12 * (3 + 4)', 'sqrt(144)', '15% من 240'.",
            }
        },
        "required": ["expression"],
    },
    func=calculate,
    category="math",
)

__all__ = ["calculate", "evaluate", "extract_expression", "normalize_math", "CALCULATOR_TOOL"]
