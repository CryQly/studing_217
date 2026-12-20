
import math
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext


MAX_INTEGER = 10 ** 1000

TOKEN_RE = re.compile(
    r"\s*(?:([0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE]([+-]?[0-9]+))?|"
    r"([A-Za-z_][A-Za-z_0-9]*)|(\*\*|[+\-*/^(),]))"
)


class CalcError(Exception):
    """Ошибка вычисления калькулятора."""


def format_number(value, precision=10, scientific=True):
    """Форматирует число с заданной точностью."""

    if isinstance(value, bool):
        return str(value).lower()

    if isinstance(value, int):
        if abs(value) >= MAX_INTEGER:
            raise CalcError("слишком большое целое число")
        return str(value)

    if not isinstance(value, (float, Decimal)):
        raise CalcError("неподдерживаемый тип числа")

    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise CalcError("некорректное число")

    if not number.is_finite():
        raise CalcError("результат не является конечным числом")

    if number == 0:
        return "0.0"

    if scientific and (
        abs(number) >= Decimal("1e15")
        or abs(number) < Decimal("1e-6")
    ):
        with localcontext() as ctx:
            ctx.prec = max(precision + 20, 30)

            rounded = number.quantize(
                Decimal(1).scaleb(number.adjusted() - precision),
                rounding=ROUND_HALF_UP
            )

        exponent = rounded.adjusted()
        mantissa = rounded.scaleb(-exponent)

        mantissa_text = format(mantissa.normalize(), "f")

        if "." in mantissa_text:
            mantissa_text = mantissa_text.rstrip("0").rstrip(".")

        sign = "+" if exponent >= 0 else ""

        return f"{mantissa_text}e{sign}{exponent}"

    with localcontext() as ctx:
        ctx.prec = max(precision + 30, 50)

        rounded = number.quantize(
            Decimal(1).scaleb(-precision),
            rounding=ROUND_HALF_UP
        )

    if rounded == 0:
        return "0.0"

    result = format(rounded, "f").rstrip("0").rstrip(".")

    if "." not in result:
        result += ".0"

    return result


def tokenize(source):
    """Разбивает выражение на токены."""

    tokens = []
    pos = 0

    while pos < len(source):
        match = TOKEN_RE.match(source, pos)

        if not match:
            if source[pos:].strip() == "":
                break

            raise CalcError("ошибка в записи выражения")

        number, exponent, name, operator = match.groups()

        if number is not None:
            text = number

            if exponent is not None:
                text += "e" + exponent

            try:
                if "e" in text.lower():
                    value = float(text)

                    if not math.isfinite(value):
                        raise CalcError("слишком большое число")

                elif "." in text:
                    value = float(text)

                else:
                    value = int(text)

            except (ValueError, OverflowError):
                raise CalcError("некорректное число")

            tokens.append(("number", value))

        elif name is not None:
            tokens.append(("name", name))

        else:
            tokens.append(("op", operator))

        pos = match.end()

    tokens.append(("end", None))

    return tokens


class Parser:
    """Рекурсивный парсер арифметических выражений."""

    def __init__(self, source, variables=None, precision=10):
        self.tokens = tokenize(source)
        self.pos = 0
        self.variables = variables or {}
        self.precision = precision

    def current(self):
        return self.tokens[self.pos]

    def take(self, value=None):
        token = self.current()

        if value is not None and token[1] != value:
            raise CalcError("неожиданный символ")

        self.pos += 1

        return token

    def parse(self):
        result = self.expression()

        if self.current()[0] != "end":
            raise CalcError("лишние символы в выражении")

        return result

    def expression(self):
        """Сложение и вычитание."""

        value = self.term()

        while self.current()[1] in ("+", "-"):
            op = self.take()[1]
            right = self.term()

            value = self.apply(op, value, right)

        return value

    def term(self):
        """Умножение и деление."""

        value = self.unary()

        while self.current()[1] in ("*", "/"):
            op = self.take()[1]
            right = self.unary()

            value = self.apply(op, value, right)

        return value

    def unary(self):
        """Унарные знаки."""

        if self.current()[1] == "+":
            self.take()
            return self.unary()

        if self.current()[1] == "-":
            self.take()
            return self.checked(-self.unary())

        return self.power()

    def power(self):
        """Возведение в степень."""

        value = self.primary()

        if self.current()[1] in ("^", "**"):
            self.take()
            right = self.unary()

            value = self.apply("^", value, right)

        return value

    def primary(self):
        """Числа, переменные, функции и скобки."""

        kind, value = self.current()

        if kind == "number":
            self.take()
            return value

        if value == "(":
            self.take("(")

            result = self.expression()

            self.take(")")

            return result

        if kind == "name":
            name = self.take()[1]

            if self.current()[1] == "(":
                self.take("(")

                args = []

                if self.current()[1] != ")":
                    args.append(self.expression())

                    while self.current()[1] == ",":
                        self.take(",")
                        args.append(self.expression())

                self.take(")")

                return self.call(name, args)

            if name in self.variables:
                value = self.variables[name]

                if isinstance(value, bool):
                    raise CalcError(
                        "логическое значение нельзя использовать в арифметике"
                    )

                return value

            if name == "pi":
                return math.pi

            if name == "e":
                return math.e

            raise CalcError(f"неизвестная переменная: {name}")

        raise CalcError("ожидалось число или выражение")

    def checked(self, value):
        """Проверяет допустимость результата."""

        if isinstance(value, int):
            if abs(value) >= MAX_INTEGER:
                raise CalcError("слишком большое целое число")

        if isinstance(value, float):
            if not math.isfinite(value):
                raise CalcError("результат слишком велик")

        return value

    def apply(self, op, a, b):
        """Выполняет арифметическую операцию."""

        try:
            if op == "+":
                result = a + b

            elif op == "-":
                result = a - b

            elif op == "*":
                result = a * b

            elif op == "/":
                if b == 0:
                    raise CalcError("деление на ноль")

                result = float(a) / float(b)

            elif op == "^":
                if a == 0 and b == 0:
                    raise CalcError("ноль в степени ноль")

                if a == 0 and b < 0:
                    raise CalcError("деление на ноль")

                if (
                    isinstance(a, int)
                    and isinstance(b, int)
                    and b >= 0
                ):
                    if b > 1000:
                        raise CalcError("слишком большое целое число")

                    if (
                        abs(a) > 1
                        and b * math.log10(abs(a)) > 1000
                    ):
                        raise CalcError("слишком большое целое число")

                result = a ** b

            else:
                raise CalcError("неизвестная операция")

        except CalcError:
            raise

        except (
            OverflowError,
            ValueError,
            ZeroDivisionError
        ):
            raise CalcError("недопустимая математическая операция")

        return self.checked(result)

    def call(self, name, args):
        """Выполняет вызов математической функции."""

        functions = {
            "sqrt": (1, 1, math.sqrt),
            "ln": (1, 1, math.log),
            "log": (1, 2, math.log10),
            "abs": (1, 1, abs),
            "sin": (1, 1, math.sin),
            "cos": (1, 1, math.cos),
            "tan": (1, 1, math.tan),
            "exp": (1, 1, math.exp),
        }

        if name not in functions:
            raise CalcError(f"неизвестная функция: {name}")

        minimum, maximum, function = functions[name]

        if not minimum <= len(args) <= maximum:
            raise CalcError(
                "неверное количество аргументов функции"
            )

        try:
            if name == "log":
                if args[0] <= 0:
                    raise CalcError(
                        "логарифм определён только для положительных чисел"
                    )

                if len(args) == 1:
                    result = math.log10(args[0])

                else:
                    if args[1] <= 0 or args[1] == 1:
                        raise CalcError(
                            "недопустимое основание логарифма"
                        )

                    result = math.log(args[0], args[1])

            else:
                if name == "ln" and args[0] <= 0:
                    raise CalcError(
                        "логарифм определён только для положительных чисел"
                    )

                if name == "sqrt" and args[0] < 0:
                    raise CalcError("корень из отрицательного числа")

                if name == "tan":
                    if abs(math.cos(args[0])) < 1e-12:
                        raise CalcError(
                            "тангенс не определён для данного аргумента"
                        )

                result = function(*args)

        except CalcError:
            raise

        except (
            ValueError,
            OverflowError,
            ZeroDivisionError
        ):
            raise CalcError("недопустимый аргумент функции")

        if name in ("sin", "cos", "tan") and abs(result) < 1e-12:
            result = 0.0

        return self.checked(result)


def evaluate(expression, variables=None, precision=10):
    """Вычисляет арифметическое выражение."""

    return Parser(
        expression,
        variables=variables,
        precision=precision
    ).parse()
