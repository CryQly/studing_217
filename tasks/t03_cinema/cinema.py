import sys
import os
import re

TIME_RE = re.compile(r"^(\d{2}):(\d{2})$")


class Seat:
    __slots__ = ("row", "col", "kind", "price")

    def __init__(self, row, col, kind, price):
        self.row = row
        self.col = col
        self.kind = kind
        self.price = price


class Booking:
    __slots__ = ("number", "session", "row", "col", "user", "price",
                 "status", "created", "changed")

    def __init__(self, number, session, row, col, user, price, created):
        self.number = number
        self.session = session
        self.row = row
        self.col = col
        self.user = user
        self.price = price
        self.status = "active"
        self.created = created
        self.changed = None


class Session:
    def __init__(self, name, start=None):
        self.name = name
        self.start = start
        self.bookings = []
        self.taken = {}


class Cinema:
    def __init__(self, hall):
        self.hall = hall
        self.sessions = {}
        self.time = 0
        self.next_number = 1

    def parse_time(self, s):
        m = TIME_RE.match(s)
        if not m:
            raise ValueError(f"неверное время {s!r}")
        h = int(m.group(1))
        mi = int(m.group(2))
        if h < 0 or h > 23 or mi < 0 or mi > 59:
            raise ValueError(f"неверное время {s!r}")
        return h * 60 + mi

    def fmt_time(self, minutes):
        return f"{minutes // 60:02d}:{minutes % 60:02d}"

    def expire(self):
        for sess in self.sessions.values():
            for b in sess.bookings:
                if b.status == "active" and self.time - b.created >= 10:
                    b.status = "expired"
                    b.changed = b.created + 10
                    sess.taken.pop((b.row, b.col), None)

    def cmd_time(self, arg):
        if not arg:
            raise ValueError("не указано время")
        t = self.parse_time(arg)
        if t < self.time:
            raise ValueError("время не может идти назад")
        self.time = t
        self.expire()
        return f"Время: {self.fmt_time(self.time)}"

    def cmd_session(self, arg):
        parts = arg.split()
        if not parts:
            raise ValueError("не указано имя сеанса")
        name = parts[0]
        if len(parts) > 2:
            raise ValueError("лишние аргументы")
        if name in self.sessions:
            raise ValueError(f"сеанс {name} уже существует")
        start = None
        if len(parts) == 2:
            start = self.parse_time(parts[1])
        self.sessions[name] = Session(name, start)
        if start is not None:
            return f"Сеанс {name} добавлен (начало в {self.fmt_time(start)})"
        return f"Сеанс {name} добавлен"

    def parse_places(self, s):
        result = []
        for part in s.split(","):
            if ":" not in part:
                raise ValueError("неверный формат места")
            r, c = part.split(":", 1)
            try:
                r = int(r)
                c = int(c)
            except ValueError:
                raise ValueError("неверный формат места")
            result.append((r, c))
        return result

    def cmd_book(self, arg):
        parts = arg.split()
        if len(parts) < 3:
            raise ValueError("неверный формат команды")
        session = parts[0]
        places_str = parts[1]
        user = arg.split(None, 2)[2].strip()
        if session not in self.sessions:
            raise ValueError(f"сеанс {session} не найден")
        sess = self.sessions[session]
        if sess.start is not None and self.time >= sess.start:
            raise ValueError("сеанс уже начался, бронирование недоступно")
        self.expire()
        places = self.parse_places(places_str)
        if len(set(places)) != len(places):
            raise ValueError("место указано дважды")
        for r, c in places:
            if r < 1 or r > len(self.hall):
                raise ValueError(f"ряд {r} не существует")
            if c < 1 or c > len(self.hall[r - 1]):
                raise ValueError(f"место {c} не существует")
            seat = self.hall[r - 1][c - 1]
            if seat is None:
                raise ValueError(f"ряд {r}, место {c} - проход")
            if (r, c) in sess.taken:
                raise ValueError(f"ряд {r}, место {c} уже забронировано")
        lines = []
        for r, c in places:
            seat = self.hall[r - 1][c - 1]
            b = Booking(self.next_number, session, r, c, user, seat.price, self.time)
            self.next_number += 1
            sess.bookings.append(b)
            sess.taken[(r, c)] = b
            lines.append(f"Бронь {b.number}: {user}, сеанс {session}, ряд {r}, место {c}, {seat.price} руб. - УСПЕШНО")
        return "\n".join(lines)

    def find_booking(self, number):
        for sess in self.sessions.values():
            for b in sess.bookings:
                if b.number == number:
                    return sess, b
        return None, None

    def cmd_pay(self, arg):
        parts = arg.split()
        if len(parts) < 2:
            raise ValueError("неверный формат команды")
        try:
            number = int(parts[0])
        except ValueError:
            raise ValueError("неверный номер брони")
        user = arg.split(None, 1)[1].strip()
        self.expire()
        sess, b = self.find_booking(number)
        if b is None:
            raise ValueError(f"бронь {number} не найдена")
        if b.user != user:
            raise ValueError("пользователь не совпадает")
        if b.status != "active":
            raise ValueError(f"бронь {number} не активна")
        b.status = "paid"
        b.changed = self.time
        return f"Бронь {number} оплачена"

    def cmd_cancel(self, arg):
        parts = arg.split()
        if len(parts) < 2:
            raise ValueError("неверный формат команды")
        try:
            number = int(parts[0])
        except ValueError:
            raise ValueError("неверный номер брони")
        user = arg.split(None, 1)[1].strip()
        self.expire()
        sess, b = self.find_booking(number)
        if b is None:
            raise ValueError(f"бронь {number} не найдена")
        if b.user != user:
            raise ValueError("пользователь не совпадает")
        if b.status == "cancelled":
            raise ValueError(f"бронь {number} уже отменена")
        if b.status == "expired":
            raise ValueError(f"бронь {number} истекла")
        b.status = "cancelled"
        b.changed = self.time
        sess.taken.pop((b.row, b.col), None)
        return f"Бронь {number} отменена"

    def cmd_show(self, arg):
        name = arg.strip()
        if not name:
            raise ValueError("не указан сеанс")
        if name not in self.sessions:
            raise ValueError(f"сеанс {name} не найден")
        self.expire()
        sess = self.sessions[name]
        max_cols = max(len(row) for row in self.hall)
        max_row_label = len(f"Ряд {len(self.hall)}: ")
        lines = []
        header = " " * max_row_label + "".join(f"{i:<3}" for i in range(1, max_cols + 1))
        lines.append(header.rstrip())
        for r_idx, row in enumerate(self.hall, 1):
            label = f"Ряд {r_idx}: ".ljust(max_row_label)
            cells = []
            for c_idx in range(1, max_cols + 1):
                if c_idx > len(row) or row[c_idx - 1] is None:
                    cells.append("   ")
                else:
                    seat = row[c_idx - 1]
                    if (r_idx, c_idx) in sess.taken:
                        ch = "x"
                    else:
                        ch = seat.kind
                    cells.append(f"{ch:<3}")
            lines.append(label + "".join(cells).rstrip())
        return "\n".join(lines)

    def cmd_free(self, arg):
        name = arg.strip()
        if not name:
            raise ValueError("не указан сеанс")
        if name not in self.sessions:
            raise ValueError(f"сеанс {name} не найден")
        self.expire()
        sess = self.sessions[name]
        total = 0
        free = 0
        for r_idx, row in enumerate(self.hall, 1):
            for c_idx, seat in enumerate(row, 1):
                if seat is None:
                    continue
                total += 1
                if (r_idx, c_idx) not in sess.taken:
                    free += 1
        return f"Свободно мест: {free} из {total}"

    def cmd_history(self, arg):
        name = arg.strip()
        if not name:
            raise ValueError("не указан сеанс")
        if name not in self.sessions:
            raise ValueError(f"сеанс {name} не найден")
        self.expire()
        sess = self.sessions[name]
        if not sess.bookings:
            return "История пуста"
        lines = []
        for b in sess.bookings:
            if b.status == "active":
                status = "(активно)"
            elif b.status == "paid":
                status = "(оплачено)"
            elif b.status == "cancelled":
                status = f"(отменено в {self.fmt_time(b.changed)})"
            else:
                status = f"(истекло в {self.fmt_time(b.changed)})"
            lines.append(f"  {self.fmt_time(b.created)} {b.user} → ряд {b.row}, место {b.col} {status}")
        return "\n".join(lines)


def load_hall(path):
    hall = []
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            s = line.rstrip("\n").strip()
            if not s:
                continue
            row = []
            row_no = len(hall) + 1
            for ch in s:
                if ch == "o":
                    row.append(Seat(row_no, len(row) + 1, "o", 300))
                elif ch == "V":
                    row.append(Seat(row_no, len(row) + 1, "V", 600))
                elif ch == "D":
                    row.append(Seat(row_no, len(row) + 1, "D", 300))
                elif ch == ".":
                    row.append(None)
                else:
                    raise ValueError(f"ряд {row_no}: неизвестный символ {ch!r}")
            hall.append(row)
    if not hall:
        raise ValueError("пустой зал")
    for i, row in enumerate(hall, 1):
        if all(seat is None for seat in row):
            raise ValueError(f"ряд {i}: нет ни одного места")
    return hall


def main(argv):
    if len(argv) != 1:
        print("Ошибка: неверное количество аргументов", file=sys.stderr)
        sys.exit(2)
    path = argv[0]
    if not os.path.exists(path):
        print(f"Ошибка: файл не найден: {path}", file=sys.stderr)
        sys.exit(1)
    try:
        hall = load_hall(path)
    except (OSError, ValueError) as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        sys.exit(1)

    cinema = Cinema(hall)
    for line in sys.stdin:
        line = line.rstrip("\n")
        if not line.strip():
            continue
        parts = line.strip().split(None, 1)
        cmd = parts[0]
        arg = parts[1].strip() if len(parts) > 1 else ""
        try:
            if cmd == "time":
                out = cinema.cmd_time(arg)
            elif cmd == "session":
                out = cinema.cmd_session(arg)
            elif cmd == "book":
                out = cinema.cmd_book(arg)
            elif cmd == "pay":
                out = cinema.cmd_pay(arg)
            elif cmd == "cancel":
                out = cinema.cmd_cancel(arg)
            elif cmd == "show":
                out = cinema.cmd_show(arg)
            elif cmd == "free":
                out = cinema.cmd_free(arg)
            elif cmd == "history":
                out = cinema.cmd_history(arg)
            else:
                raise ValueError(f"неизвестная команда {cmd!r}")
            print(out)
        except ValueError as e:
            print(f"ОШИБКА: {e}")


if __name__ == "__main__":
    main(sys.argv[1:])