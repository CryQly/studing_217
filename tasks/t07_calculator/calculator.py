
import re
import sys
from pathlib import Path
from decimal import (
    Decimal,
    InvalidOperation,
    ROUND_HALF_UP,
    localcontext,
)

try:
    from .calc_math import evaluate as evaluate_math
    from .calc_math import format_number
    from .calc_math import CalcError

    from .calc_convert import process_convert
    from .calc_convert import ConvertError

    from .calc_matrix import parse_matrix
    from .calc_matrix import calculate as calculate_matrix
    from .calc_matrix import MatrixError

    from .calc_logic import evaluate as evaluate_logic
    from .calc_logic import LogicError

except ImportError:
    from calc_math import evaluate as evaluate_math
    from calc_math import format_number
    from calc_math import CalcError

    from calc_convert import process_convert
    from calc_convert import ConvertError

    from calc_matrix import parse_matrix
    from calc_matrix import calculate as calculate_matrix
    from calc_matrix import MatrixError

    from calc_logic import evaluate as evaluate_logic
    from calc_logic import LogicError


DEFAULT_PRECISION = 10
MIN_PRECISION = 0
MAX_PRECISION = 15


def precision_word(value):
    """Возвращает правильное окончание слова «знак»."""
    value = abs(value) % 100

    if 11 <= value <= 14:
        return "знаков"

    last_digit = value % 10

    if last_digit == 1:
        return "знак"

    if 2 <= last_digit <= 4:
        return "знака"

    return "знаков"


def split_assignment(source):
    """Отделяет выражение от переменных после слова «где»."""
    match = re.search(r",\s*где\s+", source, re.IGNORECASE)

    if not match:
        return source.strip(), {}

    expression = source[:match.start()].strip()
    assignments = source[match.end():].strip()

    if not expression or not assignments:
        raise ValueError("неверная запись переменных")

    variables = {}

    for item in assignments.split(","):
        item = item.strip()

        assignment = re.fullmatch(
            r"([A-Za-z_][A-Za-z_0-9]*)\s*=\s*(.+)",
            item
        )

        if not assignment:
            raise ValueError("неверная запись переменной")

        name, value_text = assignment.groups()

        if name in variables:
            raise ValueError(
                f"повторное определение переменной: {name}"
            )

        value_text = value_text.strip()

        if value_text.lower() == "true":
            value = True

        elif value_text.lower() == "false":
            value = False

        else:
            value = evaluate_math(value_text, variables)

        variables[name] = value

    return expression, variables


def is_logic_expression(source):
    """Определяет, является ли выражение логическим."""
    if re.search(
        r"\b(AND|OR|NOT|TRUE|FALSE)\b",
        source,
        re.IGNORECASE
    ):
        return True

    if re.search(r"\b(И|ИЛИ|НЕ)\b", source, re.IGNORECASE):
        return True

    if re.search(
        r"<=|>=|==|!=|(?<![<>=])[<>](?![=])",
        source
    ):
        return True

    return False


def format_matrix_element(value, precision):
    """Форматирует элемент матрицы без экспоненциальной записи."""
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise MatrixError("результат содержит некорректное число")

    if not number.is_finite():
        raise MatrixError("результат содержит некорректное число")

    with localcontext() as context:
        context.prec = max(precision + 30, 50)

        try:
            rounded = number.quantize(
                Decimal(1).scaleb(-precision),
                rounding=ROUND_HALF_UP
            )
        except InvalidOperation:
            raise MatrixError(
                "число слишком велико для форматирования"
            )

    if rounded == 0:
        return (
            "0.0"
            if number.as_tuple().exponent < 0
            else "0"
        )

    result = format(rounded, "f")

    if "." in result:
        result = result.rstrip("0").rstrip(".")

    if number.as_tuple().exponent < 0 and "." not in result:
        result += ".0"

    return result


def format_matrix_result(matrix, precision):
    """Форматирует матрицу для обычного вывода."""
    rows = []

    for row in matrix:
        elements = [
            format_matrix_element(value, precision)
            for value in row
        ]

        rows.append("[" + ", ".join(elements) + "]")

    if len(rows) == 1:
        return "[" + rows[0] + "]"

    return (
        "["
        + rows[0]
        + ",\n   "
        + ",\n   ".join(rows[1:])
        + "]"
    )


def format_matrix_history(matrix, precision):
    """Форматирует матрицу для истории в одну строку."""
    rows = []

    for row in matrix:
        elements = [
            format_matrix_element(value, precision)
            for value in row
        ]

        rows.append("[" + ", ".join(elements) + "]")

    return "[" + ", ".join(rows) + "]"



def parse_matrix_operand(source):
    """Разбирает матрицу и сохраняет десятичный формат scientific-чисел."""
    source = source.strip()

    def expand_scientific(match):
        token = match.group(0)
        number = Decimal(token)
        expanded = format(number, "f")

        if "." not in expanded:
            expanded += ".0"

        return expanded

    source = re.sub(
        r"(?<![\w.])[+-]?(?:\d+(?:\.\d*)?|\.\d+)[eE][+-]?\d+",
        expand_scientific,
        source
    )

    if source.startswith("[[") and source.endswith("]]"):
        inner = source[1:-1]

        inner = re.sub(
            r"\]\s*,\s*\[",
            ";",
            inner
        )

        return parse_matrix(inner)

    return parse_matrix(source)



def is_single_matrix(source):
    """Проверяет, является ли строка одной матрицей."""
    source = source.strip()

    if not source.startswith("[") or not source.endswith("]"):
        return False

    depth = 0

    for index, char in enumerate(source):
        if char == "[":
            depth += 1

        elif char == "]":
            depth -= 1

        if depth < 0:
            return False

        if depth == 0 and index != len(source) - 1:
            return False

    return depth == 0


def split_matrix_operation(source):
    """Находит оператор между двумя матрицами или числами."""
    depth = 0

    for index, char in enumerate(source):
        if char == "[":
            depth += 1

        elif char == "]":
            depth -= 1

        elif depth == 0 and char in "+-*":
            left = source[:index].strip()
            right = source[index + 1:].strip()

            if left and right:
                return left, char, right

    raise MatrixError(
        "не удалось определить операцию с матрицами"
    )


def format_determinant(result, matrix, precision):
    """Форматирует определитель с учётом исходных чисел."""
    all_integer_scale = all(
        value.as_tuple().exponent >= 0
        for row in matrix
        for value in row
    )

    if all_integer_scale:
        return str(int(result))

    return format_number(result, precision)


def process_matrix(source, precision):
    """Обрабатывает команду matrix."""
    body = re.sub(
        r"^\s*matrix\s+",
        "",
        source,
        count=1,
        flags=re.IGNORECASE
    ).strip()

    if not body:
        raise MatrixError("не указана матричная операция")

    unary = re.fullmatch(
        r"(det|transpose|t)\s+(.+)",
        body,
        re.IGNORECASE
    )

    if unary:
        operation, operand = unary.groups()
        matrix = parse_matrix_operand(operand)

        result = calculate_matrix(
            operation.lower(),
            matrix
        )

        if operation.lower() == "det":
            formatted = format_determinant(
                result,
                matrix,
                precision
            )
            return formatted, formatted

        return (
            format_matrix_result(result, precision),
            format_matrix_history(result, precision)
        )

    reverse_unary = re.fullmatch(
        r"(.+?)\s+(det|transpose|t)",
        body,
        re.IGNORECASE
    )

    if reverse_unary:
        operand, operation = reverse_unary.groups()
        matrix = parse_matrix_operand(operand)

        result = calculate_matrix(
            operation.lower(),
            matrix
        )

        if operation.lower() == "det":
            formatted = format_determinant(
                result,
                matrix,
                precision
            )
            return formatted, formatted

        return (
            format_matrix_result(result, precision),
            format_matrix_history(result, precision)
        )

    # Обычный вывод одной матрицы без операции.
    if is_single_matrix(body):
        matrix = parse_matrix_operand(body)

        return (
            format_matrix_result(matrix, precision),
            format_matrix_history(matrix, precision)
        )

    left_text, operation, right_text = split_matrix_operation(body)

    left_is_matrix = left_text.startswith("[")
    right_is_matrix = right_text.startswith("[")

    if left_is_matrix:
        left = parse_matrix_operand(left_text)
    else:
        try:
            left = Decimal(left_text)
        except InvalidOperation:
            raise MatrixError("некорректный левый операнд")

    if right_is_matrix:
        right = parse_matrix_operand(right_text)
    else:
        try:
            right = Decimal(right_text)
        except InvalidOperation:
            raise MatrixError("некорректный правый операнд")

    if operation in ("+", "-"):
        if not left_is_matrix or not right_is_matrix:
            raise MatrixError(
                "сложение и вычитание требуют две матрицы"
            )

    if operation == "*" and not left_is_matrix and not right_is_matrix:
        raise MatrixError(
            "умножение требует хотя бы одну матрицу"
        )

    result = calculate_matrix(
        operation,
        left,
        right
    )

    return (
        format_matrix_result(result, precision),
        format_matrix_history(result, precision)
    )


def make_help():
    """Возвращает справочную информацию."""
    return (
        "Команды:\n"
        "  precision [0-15]  — установить или показать точность\n"
        "  history           — показать историю вычислений\n"
        "  save ФАЙЛ         — сохранить историю в файл\n"
        "  convert           — преобразовать единицы измерения\n"
        "  matrix            — выполнить матричную операцию\n"
        "  help              — показать справку\n"
        "  exit, quit        — завершить работу\n"
        "\n"
        "Арифметика: +, -, *, /, ^, **\n"
        "Функции: sqrt, ln, log, abs, sin, cos, tan, exp\n"
        "Логика: AND, OR, NOT; сравнения: ==, !=, <, >, <=, >=\n"
        "Переменные: выражение, где x=5, y=10\n"
        "Матрицы: matrix [[1,2],[3,4]] + [[5,6],[7,8]]\n"
        "Определитель: matrix det [[1,2],[3,4]]\n"
        "Транспонирование: matrix transpose [[1,2],[3,4]]"
    )


class Calculator:
    """Основной обработчик калькулятора."""

    def __init__(self):
        self.precision = DEFAULT_PRECISION
        self.history = []

    def add_history(self, expression, result=None, error=None):
        self.history.append({
            "expression": expression,
            "result": result,
            "error": error
        })

    def show_history(self):
        if not self.history:
            return "История пуста"

        lines = []

        for index, item in enumerate(self.history, 1):
            if item["error"] is not None:
                line = (
                    f'{index}. {item["expression"]} '
                    f'→ ОШИБКА'
                )
            else:
                line = (
                    f'{index}. {item["expression"]} '
                    f'= {item["result"]}'
                )

            lines.append("  " + line)

        return "\n".join(lines)

    def save_history(self, filename):
        if not filename:
            raise ValueError("не указано имя файла")

        path = Path(filename)
        lines = []

        for index, item in enumerate(self.history, 1):
            if item["error"] is not None:
                line = (
                    f'{index}. {item["expression"]} '
                    f'→ ОШИБКА'
                )
            else:
                line = (
                    f'{index}. {item["expression"]} '
                    f'= {item["result"]}'
                )

            lines.append(line)

        content = "\n".join(lines)

        if lines:
            content += "\n"

        path.write_text(content, encoding="utf-8")

        return f"История сохранена: {filename}"

    def process(self, source):
        """Обрабатывает одну команду."""
        source = source.strip()

        if not source:
            return None

        lower = source.lower()

        if lower in ("exit", "quit"):
            return "__EXIT__"

        if lower == "help":
            return make_help()

        if lower == "history":
            return self.show_history()

        if lower == "precision":
            word = precision_word(self.precision)

            return (
                f"Текущая точность: "
                f"{self.precision} {word} после запятой"
            )

        precision_match = re.fullmatch(
            r"precision\s+(\d+)",
            source,
            re.IGNORECASE
        )

        if precision_match:
            value = int(precision_match.group(1))

            if not MIN_PRECISION <= value <= MAX_PRECISION:
                raise ValueError(
                    f"точность должна быть от "
                    f"{MIN_PRECISION} до {MAX_PRECISION}"
                )

            self.precision = value
            word = precision_word(value)

            return (
                f"Точность установлена: "
                f"{value} {word} после запятой"
            )

        save_match = re.fullmatch(
            r"save(?:\s+(.+))?",
            source,
            re.IGNORECASE
        )

        if save_match:
            filename = save_match.group(1)

            if not filename:
                raise ValueError("не указано имя файла")

            return self.save_history(
                filename.strip().strip('"')
            )

        if lower.startswith("convert"):
            try:
                result = process_convert(source)

            except ConvertError as error:
                self.add_history(
                    source,
                    error=str(error)
                )
                raise

            history_result = (
                result[2:]
                if result.startswith("= ")
                else result
            )

            self.add_history(source, history_result)

            return result

        if lower.startswith("matrix"):
            try:
                result, history_result = process_matrix(
                    source,
                    self.precision
                )

            except MatrixError as error:
                self.add_history(
                    source,
                    error=str(error)
                )
                raise

            self.add_history(source, history_result)

            return "= " + result

        expression, variables = split_assignment(source)

        try:
            if is_logic_expression(expression):
                result = evaluate_logic(
                    expression,
                    variables
                )

                formatted = str(result).lower()

            else:
                result = evaluate_math(
                    expression,
                    variables,
                    self.precision
                )

                formatted = format_number(
                    result,
                    self.precision
                )

        except (CalcError, LogicError) as error:
            self.add_history(
                source,
                error=str(error)
            )
            raise

        self.add_history(source, formatted)

        return "= " + formatted


def main():
    calculator = Calculator()

    if len(sys.argv) > 1:
        source = " ".join(sys.argv[1:])

        try:
            result = calculator.process(source)

            if result == "__EXIT__":
                return 0

            if result is not None:
                print(result)

            return 0

        except (
            CalcError,
            ConvertError,
            MatrixError,
            LogicError,
            ValueError,
            OSError
        ) as error:
            print(f"ОШИБКА: {error}")
            return 1

    while True:
        try:
            source = input()

        except EOFError:
            break

        try:
            result = calculator.process(source)

            if result == "__EXIT__":
                break

            if result is not None:
                print(result)

        except (
            CalcError,
            ConvertError,
            MatrixError,
            LogicError,
            ValueError,
            OSError
        ) as error:
            print(f"ОШИБКА: {error}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
