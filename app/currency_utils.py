import re

_AMOUNT = re.compile(r"^\d+\.\d{2}$")


def to_float(value):
    if isinstance(value, str):
        value = value.strip().replace("Rs", "").replace("₹", "")
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("amount") from exc


def parse_amount(value):
    if isinstance(value, str):
        text = value.strip().replace("Rs", "").replace("₹", "").strip()
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        if round(float(value), 2) != float(value):
            raise ValueError("amount")
        text = f"{float(value):.2f}"
    else:
        raise ValueError("amount")
    if not _AMOUNT.fullmatch(text):
        raise ValueError("amount")
    amount = float(text)
    if amount <= 0:
        raise ValueError("amount")
    return text


def round_rupees(value):
    return round(to_float(value), 2)


def as_money(value):
    return f"{round_rupees(value):.2f}"
