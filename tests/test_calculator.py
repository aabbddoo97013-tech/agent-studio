import math

import pytest

from agent_studio.tools.calculator import calculate, evaluate, extract_expression


@pytest.mark.parametrize(
    "expr, expected",
    [
        ("2 + 2", 4),
        ("12 * (3 + 4)", 84),
        ("10 / 4", 2.5),
        ("2 ** 10", 1024),
        ("7 % 3", 1),
        ("sqrt(144)", 12),
        ("-5 + 3", -2),
        ("factorial(5)", 120),
        ("round(3.14159, 2)", 3.14),
        ("max(1, 9, 4)", 9),
        ("log(100, 10)", pytest.approx(2.0)),
        ("pi * 2", pytest.approx(2 * math.pi)),
    ],
)
def test_evaluate_basic(expr, expected):
    assert evaluate(expr) == expected


def test_calculator_formats_result():
    assert calculate("6 * 7") == "6 * 7 = 42"


def test_calculator_arabic_digits_and_words():
    assert "= 20" in calculate("١٢ زائد ٨")
    assert "= 6" in calculate("١٢ قسمة على ٢")
    assert "= 12" in calculate("جذر 144")
    assert "= 1024" in calculate("2 أس 10")


def test_calculator_percent_of():
    out = calculate("15% من 240")
    assert "= 36" in out
    out = calculate("18% of 2450 + 37")
    assert "= 478" in out


def test_calculator_chained_arabic_steps():
    assert "= 478" in calculate("احسب 18% من 2450 ثم أضف 37")
    assert "= 15" in calculate("10 ضرب 2 ثم اطرح 5")
    assert "= 478" in calculate("calculate 18% of 2450 and then add 37")
    assert "= 6" in calculate("3 times 4 divided by 2")


def test_calculator_never_silently_truncates_numbers():
    # 9 ** 99999 must NOT be evaluated as 9 ** 99 (or any other truncated expression)
    out = calculate("9 ** 99999")
    assert "ERROR" in out and "=" not in out


def test_calculator_division_by_zero():
    assert "ERROR" in calculate("1 / 0")


def test_calculator_rejects_code():
    for malicious in ["__import__('os').system('echo pwned')", "open('/etc/passwd').read()", "[x for x in (1,2)]", "a=1"]:
        assert "ERROR" in calculate(malicious)


def test_calculator_exponent_guard():
    assert "ERROR" in calculate("9 ** 99999")


def test_extract_expression_from_sentences():
    assert extract_expression("كم يساوي 12 * 8 ؟") == "12 * 8"
    assert extract_expression("what is 2 + 2?") == "2 + 2"
    assert extract_expression("please calculate ((15/100)*240) + 37 for me") == "((15/100)*240) + 37"
    assert extract_expression("ما هو الطقس في تيزي وزو؟") is None
    assert extract_expression("who is Albert Einstein") is None
