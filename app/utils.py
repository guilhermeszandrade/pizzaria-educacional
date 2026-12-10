import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def digits(value):
    return re.sub(r"\D", "", value or "")


def valid_cpf(value):
    cpf = digits(value)
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        return False
    for size in (9, 10):
        total = sum(int(cpf[index]) * (size + 1 - index) for index in range(size))
        digit = (total * 10) % 11
        if digit == 10:
            digit = 0
        if digit != int(cpf[size]):
            return False
    return True


def money(value):
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError):
        raise ValueError("Valor monetário inválido.")


def safe_int(value, default=None, minimum=1, maximum=99):
    try:
        number = int(value)
        if minimum <= number <= maximum:
            return number
    except (TypeError, ValueError):
        pass
    return default
