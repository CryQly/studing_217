import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext


class MatrixError(Exception):
    """Ошибка матричной операции."""


NUMBER_RE = re.compile(
    r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$"
)


def parse_matrix(source):
    """Преобразует текстовую запись матрицы в список списков."""

    text = source.strip()

    if not text.startswith("[") or not text.endswith("]"):
        raise MatrixError("матрица должна быть заключена в квадратные скобки")

    text = text[1:-1].strip()

    if not text:
        raise MatrixError("матрица не может быть пустой")

    rows_text = text.split(";")

    matrix = []

    for row_text in rows_text:
        row_text = row_text.strip()

        if not row_text:
            raise MatrixError("пустая строка матрицы")

        values_text = row_text.split(",")

        row = []

        for item in values_text:
            item = item.strip()

            if not NUMBER_RE.match(item):
                raise MatrixError(f"некорректный элемент матрицы: {item}")

            try:
                value = Decimal(item)
            except InvalidOperation:
                raise MatrixError("некорректное число в матрице")

            if not value.is_finite():
                raise MatrixError("элемент матрицы должен быть конечным числом")

            row.append(value)

        matrix.append(row)

    width = len(matrix[0])

    for row in matrix:
        if len(row) != width:
            raise MatrixError("матрица должна быть прямоугольной")

    if width == 0:
        raise MatrixError("матрица не может быть пустой")

    return matrix


def dimensions(matrix):
    return len(matrix), len(matrix[0])


def _check_same_size(a, b):
    rows_a, cols_a = dimensions(a)
    rows_b, cols_b = dimensions(b)

    if rows_a != rows_b or cols_a != cols_b:
        raise MatrixError(
            f"несовместимые размеры матриц: "
            f"{rows_a}×{cols_a} и {rows_b}×{cols_b}"
        )


def add(a, b):
    """Сложение матриц."""

    _check_same_size(a, b)

    return [
        [a[i][j] + b[i][j] for j in range(len(a[0]))]
        for i in range(len(a))
    ]


def subtract(a, b):
    """Вычитание матриц."""

    _check_same_size(a, b)

    return [
        [a[i][j] - b[i][j] for j in range(len(a[0]))]
        for i in range(len(a))
    ]


def multiply(a, b):
    """Умножение матриц."""

    rows_a, cols_a = dimensions(a)
    rows_b, cols_b = dimensions(b)

    if cols_a != rows_b:
        raise MatrixError(
            f"несовместимые размеры матриц: "
            f"{rows_a}×{cols_a} и {rows_b}×{cols_b}"
        )

    result = []

    for i in range(rows_a):
        row = []

        for j in range(cols_b):
            value = sum(
                (a[i][k] * b[k][j] for k in range(cols_a)),
                Decimal(0)
            )

            row.append(value)

        result.append(row)

    return result


def scalar_multiply(matrix, scalar):
    """Умножение матрицы на число."""

    try:
        number = Decimal(str(scalar))
    except InvalidOperation:
        raise MatrixError("некорректный множитель")

    if not number.is_finite():
        raise MatrixError("множитель должен быть конечным числом")

    return [
        [value * number for value in row]
        for row in matrix
    ]


def transpose(matrix):
    """Транспонирование матрицы."""

    rows, cols = dimensions(matrix)

    return [
        [matrix[i][j] for i in range(rows)]
        for j in range(cols)
    ]


def determinant(matrix):
    """Вычисление определителя методом Гаусса."""

    rows, cols = dimensions(matrix)

    if rows != cols:
        raise MatrixError(
            f"определитель существует только для квадратной матрицы, "
            f"получен размер {rows}×{cols}"
        )

    n = rows
    data = [row[:] for row in matrix]

    result = Decimal(1)
    sign = 1

    for col in range(n):
        pivot = None

        for row in range(col, n):
            if data[row][col] != 0:
                pivot = row
                break

        if pivot is None:
            return Decimal(0)

        if pivot != col:
            data[col], data[pivot] = data[pivot], data[col]
            sign *= -1

        pivot_value = data[col][col]
        result *= pivot_value

        for row in range(col + 1, n):
            if data[row][col] == 0:
                continue

            factor = data[row][col] / pivot_value

            for j in range(col + 1, n):
                data[row][j] -= factor * data[col][j]

            data[row][col] = Decimal(0)

    return result * sign


def _format_element(value, precision=10):
    """Форматирование элемента матрицы без экспоненциальной записи."""

    if not isinstance(value, Decimal):
        value = Decimal(str(value))

    if not value.is_finite():
        raise MatrixError("результат содержит некорректное число")

    if value == 0:
        return "0.0"

    with localcontext() as ctx:
        ctx.prec = max(precision + 30, 50)

        rounded = value.quantize(
            Decimal(1).scaleb(-precision),
            rounding=ROUND_HALF_UP
        )

    if rounded == 0:
        return "0.0"

    result = format(rounded, "f").rstrip("0").rstrip(".")

    if "." not in result:
        result += ".0"

    return result


def format_matrix(matrix, precision=10):
    """Форматирование матрицы для вывода."""

    rows = []

    for row in matrix:
        rows.append(
            "[" + ", ".join(
                _format_element(value, precision)
                for value in row
            ) + "]"
        )

    if len(rows) == 1:
        return "[" + rows[0][1:-1] + "]"

    return "[\n   " + "\n   ".join(rows) + "\n]"


def format_matrix_one_line(matrix, precision=10):
    """Однострочное представление матрицы для истории."""

    return "[" + "; ".join(
        ", ".join(_format_element(value, precision) for value in row)
        for row in matrix
    ) + "]"


def is_scalar(value):
    """Проверяет, является ли значение числом."""

    if isinstance(value, bool):
        return False

    try:
        number = Decimal(str(value))
        return number.is_finite()
    except (InvalidOperation, ValueError):
        return False


def calculate(operation, left, right=None):
    """Выполняет матричную операцию."""

    if operation in ("transpose", "t"):
        return transpose(left)

    if operation == "det":
        return determinant(left)

    if operation == "+":
        return add(left, right)

    if operation == "-":
        return subtract(left, right)

    if operation == "*":
        if is_scalar(left):
            return scalar_multiply(right, left)

        if is_scalar(right):
            return scalar_multiply(left, right)

        return multiply(left, right)

    raise MatrixError(f"неизвестная операция: {operation}")