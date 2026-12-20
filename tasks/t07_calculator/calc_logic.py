
import re
from decimal import Decimal, InvalidOperation


class LogicError(Exception):
    """Ошибка логического выражения."""


TOKEN_RE = re.compile(
    r"\s*(?:([0-9]+(?:\.[0-9]*)?|\.[0-9]+)([eE][+-]?[0-9]+)?|"
    r"([A-Za-z_][A-Za-z_0-9]*)|"
    r"(<=|>=|==|!=|<|>|[()+\-]))"
)


def tokenize(source):
    """Разбивает логическое выражение на токены."""

    tokens = []
    pos = 0

    while pos < len(source):
        match = TOKEN_RE.match(source, pos)

        if not match:
            if source[pos:].strip() == "":
                break

            raise LogicError("ошибка в записи логического выражения")

        number, exponent, name, operator = match.groups()

        if number is not None:
            text = number + (exponent or "")

            try:
                value = Decimal(text)
            except InvalidOperation:
                raise LogicError("некорректное число")

            if not value.is_finite():
                raise LogicError("число должно быть конечным")

            tokens.append(("number", value))

        elif name is not None:
            upper_name = name.upper()

            if upper_name in ("AND", "OR", "NOT"):
                tokens.append(("logic", upper_name))

            elif upper_name in ("TRUE", "FALSE"):
                tokens.append(("boolean", upper_name == "TRUE"))

            elif upper_name in ("И", "ИЛИ", "НЕ"):
                translation = {
                    "И": "AND",
                    "ИЛИ": "OR",
                    "НЕ": "NOT",
                }
                tokens.append(("logic", translation[upper_name]))

            else:
                tokens.append(("name", name))

        else:
            tokens.append(("op", operator))

        pos = match.end()

    tokens.append(("end", None))

    return tokens


class Parser:
    """Парсер логических выражений."""

    def __init__(self, source, variables=None):
        self.tokens = tokenize(source)
        self.pos = 0
        self.variables = variables or {}

    def current(self):
        return self.tokens[self.pos]

    def take(self):
        token = self.current()
        self.pos += 1
        return token

    def expect(self, value):
        if self.current()[1] != value:
            raise LogicError("неожиданный символ")

        return self.take()

    def parse(self):
        result = self.parse_or()

        if self.current()[0] != "end":
            raise LogicError("лишние символы в логическом выражении")

        if not isinstance(result, bool):
            raise LogicError(
                "логическое выражение должно возвращать истину или ложь"
            )

        return result

    def parse_or(self):
        """Операция OR имеет самый низкий приоритет."""

        value = self.parse_and()

        while (
            self.current()[0] == "logic"
            and self.current()[1] == "OR"
        ):
            self.take()
            right = self.parse_and()

            if not isinstance(value, bool) or not isinstance(right, bool):
                raise LogicError("операция OR требует логические значения")

            value = value or right

        return value

    def parse_and(self):
        """Операция AND."""

        value = self.parse_not()

        while (
            self.current()[0] == "logic"
            and self.current()[1] == "AND"
        ):
            self.take()
            right = self.parse_not()

            if not isinstance(value, bool) or not isinstance(right, bool):
                raise LogicError("операция AND требует логические значения")

            value = value and right

        return value

    def parse_not(self):
        """Операция NOT."""

        if (
            self.current()[0] == "logic"
            and self.current()[1] == "NOT"
        ):
            self.take()
            value = self.parse_not()

            if not isinstance(value, bool):
                raise LogicError("операция NOT требует логическое значение")

            return not value

        return self.parse_comparison()

    def parse_comparison(self):
        """Сравнение двух значений."""

        left = self.parse_primary()

        if self.current()[0] == "op" and self.current()[1] in (
            "==", "!=", "<", ">", "<=", ">="
        ):
            operator = self.take()[1]
            right = self.parse_primary()

            if isinstance(left, bool) != isinstance(right, bool):
                raise LogicError(
                    "нельзя сравнивать логическое и числовое значения"
                )

            if isinstance(left, bool):
                if operator not in ("==", "!="):
                    raise LogicError(
                        "логические значения можно сравнивать только через == и !="
                    )

            try:
                if operator == "==":
                    result = left == right

                elif operator == "!=":
                    result = left != right

                elif operator == "<":
                    result = left < right

                elif operator == ">":
                    result = left > right

                elif operator == "<=":
                    result = left <= right

                else:
                    result = left >= right

            except TypeError:
                raise LogicError("несовместимые типы при сравнении")

            if (
                self.current()[0] == "op"
                and self.current()[1] in ("==", "!=", "<", ">", "<=", ">=")
            ):
                raise LogicError("цепочки сравнений не поддерживаются")

            return result

        return left

    def parse_primary(self):
        """Числа, логические значения, переменные и скобки."""

        kind, value = self.current()

        # Унарные плюс и минус
        if kind == "op" and value in ("+", "-"):
            operator = self.take()[1]
            operand = self.parse_primary()

            if isinstance(operand, bool):
                raise LogicError(
                    "унарный знак требует числовое значение"
                )

            try:
                number = Decimal(str(operand))
            except (InvalidOperation, ValueError):
                raise LogicError("некорректный числовой операнд")

            if not number.is_finite():
                raise LogicError("число должно быть конечным")

            if operator == "-":
                return -number

            return number

        if kind == "number":
            self.take()
            return value

        if kind == "boolean":
            self.take()
            return value

        if kind == "name":
            name = self.take()[1]

            if name not in self.variables:
                raise LogicError(f"неизвестная переменная: {name}")

            result = self.variables[name]

            if isinstance(result, bool):
                return result

            if isinstance(result, (int, float, Decimal)):
                try:
                    number = Decimal(str(result))
                except (InvalidOperation, ValueError):
                    raise LogicError(
                        f"некорректное значение переменной: {name}"
                    )

                if not number.is_finite():
                    raise LogicError(
                        f"некорректное значение переменной: {name}"
                    )

                return number

            raise LogicError(
                f"недопустимый тип переменной: {name}"
            )

        if kind == "op" and value == "(":
            self.take()

            result = self.parse_or()

            self.expect(")")

            return result

        raise LogicError(
            "ожидалось число, переменная или логическое значение"
        )


def evaluate(expression, variables=None):
    """Вычисляет логическое выражение."""

    return Parser(expression, variables).parse()
