import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext


class ConvertError(Exception):
    """Ошибка преобразования единиц измерения."""


UNITS = {
    "length": {
        "m": Decimal("1"),
        "km": Decimal("1000"),
        "cm": Decimal("0.01"),
        "mm": Decimal("0.001"),
        "mi": Decimal("1609.344"),
        "mile": Decimal("1609.344"),
        "miles": Decimal("1609.344"),
        "ft": Decimal("0.3048"),
        "foot": Decimal("0.3048"),
        "feet": Decimal("0.3048"),
        "in": Decimal("0.0254"),
        "inch": Decimal("0.0254"),
        "inches": Decimal("0.0254"),
        "yd": Decimal("0.9144"),
        "yard": Decimal("0.9144"),
        "yards": Decimal("0.9144"),
    },
    "mass": {
        "kg": Decimal("1"),
        "g": Decimal("0.001"),
        "mg": Decimal("0.000001"),
        "t": Decimal("1000"),
        "ton": Decimal("1000"),
        "tonne": Decimal("1000"),
        "tonnes": Decimal("1000"),
        "lb": Decimal("0.45359237"),
        "lbs": Decimal("0.45359237"),
        "pound": Decimal("0.45359237"),
        "pounds": Decimal("0.45359237"),
        "oz": Decimal("0.028349523125"),
        "ounce": Decimal("0.028349523125"),
        "ounces": Decimal("0.028349523125"),
    },
    "time": {
        "s": Decimal("1"),
        "sec": Decimal("1"),
        "min": Decimal("60"),
        "h": Decimal("3600"),
        "hr": Decimal("3600"),
        "hour": Decimal("3600"),
        "hours": Decimal("3600"),
        "day": Decimal("86400"),
        "days": Decimal("86400"),
    },
}

TEMPERATURES = {
    "c": "c",
    "°c": "c",
    "celsius": "c",
    "f": "f",
    "°f": "f",
    "fahrenheit": "f",
    "k": "k",
    "kelvin": "k",
}


def _format_decimal(value, precision=6):
    """Форматирует результат с округлением half-up."""

    if not value.is_finite():
        raise ConvertError("результат не является конечным числом")

    if value == 0:
        return "0"

    with localcontext() as ctx:
        ctx.prec = max(precision + 30, 50)

        exponent = value.adjusted()
        quantum = Decimal(1).scaleb(exponent - precision + 1)

        rounded = value.quantize(
            quantum,
            rounding=ROUND_HALF_UP
        )

    if abs(rounded) >= Decimal("1e15") or (
        abs(rounded) < Decimal("1e-6")
    ):
        exponent = rounded.adjusted()
        mantissa = rounded.scaleb(-exponent)
        mantissa_text = format(mantissa.normalize(), "f")

        if "." in mantissa_text:
            mantissa_text = mantissa_text.rstrip("0").rstrip(".")

        sign = "+" if exponent >= 0 else ""
        return f"{mantissa_text}e{sign}{exponent}"

    result = format(rounded, "f")

    if "." in result:
        result = result.rstrip("0").rstrip(".")

    return result


def _temperature_to_celsius(value, unit):
    if unit == "c":
        return value

    if unit == "f":
        return (value - Decimal("32")) * Decimal("5") / Decimal("9")

    if unit == "k":
        return value - Decimal("273.15")

    raise ConvertError("неизвестная единица температуры")


def _celsius_to_temperature(value, unit):
    if unit == "c":
        return value

    if unit == "f":
        return value * Decimal("9") / Decimal("5") + Decimal("32")

    if unit == "k":
        return value + Decimal("273.15")

    raise ConvertError("неизвестная единица температуры")


def convert(value, source_unit, target_unit):
    """Преобразует значение между совместимыми единицами."""

    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ConvertError("некорректное число")

    if not number.is_finite():
        raise ConvertError("некорректное число")

    source = source_unit.lower()
    target = target_unit.lower()

    source_temp = TEMPERATURES.get(source)
    target_temp = TEMPERATURES.get(target)

    if source_temp is not None or target_temp is not None:
        if source_temp is None or target_temp is None:
            raise ConvertError("несовместимые единицы измерения")

        with localcontext() as ctx:
            ctx.prec = 60

            celsius = _temperature_to_celsius(number, source_temp)

            if celsius < Decimal("-273.15"):
                raise ConvertError(
                    "температура ниже абсолютного нуля"
                )

            result = _celsius_to_temperature(celsius, target_temp)

        return _format_decimal(result)

    source_category = None
    target_category = None

    for category, units in UNITS.items():
        if source in units:
            source_category = category

        if target in units:
            target_category = category

    if source_category is None:
        raise ConvertError(
            f"неизвестная единица измерения: {source_unit}"
        )

    if target_category is None:
        raise ConvertError(
            f"неизвестная единица измерения: {target_unit}"
        )

    if source_category != target_category:
        raise ConvertError("несовместимые единицы измерения")

    with localcontext() as ctx:
        ctx.prec = 60

        base_value = number * UNITS[source_category][source]
        result = base_value / UNITS[target_category][target]

    return _format_decimal(result)


CONVERT_RE = re.compile(
    r"^\s*convert\s+"
    r"([+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)"
    r"\s+(\S+)\s+(?:to|in)\s+(\S+)\s*$",
    re.IGNORECASE
)

def process_convert(command):
    """Разбирает команду convert и возвращает строку результата."""

    match = CONVERT_RE.match(command)

    if not match:
        raise ConvertError(
            'формат команды: convert число единица to единица'
        )

    value, source_unit, target_unit = match.groups()

    result = convert(value, source_unit, target_unit)

    return f"= {result} {target_unit}"