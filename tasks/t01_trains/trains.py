import sys
import re

LINE_RE = re.compile(
    r"^\s*(?P<name>.+?)\s*:\s*прибытие\s*(?P<arr>[^,]+?)\s*,\s*отправление\s*(?P<dep>[^,]+?)\s*$",
    re.IGNORECASE,
)

def parse_time(s, is_departure=False):
    s = s.strip()
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", s)
    if not m:
        raise ValueError(f"неверное время {s!r}")
    h, mi = int(m.group(1)), int(m.group(2))
    if mi > 59:
        raise ValueError(f"неверное время {s!r} (минуты > 59)")
    if h == 24:
        if not is_departure:
            raise ValueError(f"неверное время прибытия {s!r} (24:00 недопустимо)")
        if mi != 0:
            raise ValueError(f"неверное время {s!r} (24:{mi:02d} недопустимо)")
    elif h > 23:
        raise ValueError(f"неверное время {s!r} (часы > 23)")
    return h * 60 + mi

def fmt(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"

def show_dep(dep, raw_dep):
    if raw_dep == "24:00":
        return "24:00"
    if raw_dep == "00:00":
        return "00:00"
    if dep > 24 * 60:
        h = (dep % (24 * 60)) // 60
        m = dep % 60
        return f"{h:02d}:{m:02d}"
    return fmt(dep)

def main(argv):
    if len(argv) > 1:
        print("Ошибка: слишком много аргументов командной строки", file=sys.stderr)
        sys.exit(2)

    if len(argv) == 1:
        try:
            with open(argv[0], encoding="utf-8") as f:
                lines = f.readlines()
        except OSError as e:
            print(f"Ошибка: не удалось открыть файл {argv[0]}: {e.strerror}", file=sys.stderr)
            sys.exit(1)
    else:
        lines = sys.stdin.readlines()

    trains = []
    seen_names = set()

    for lineno, raw in enumerate(lines, 1):
        s = raw.rstrip("\n")
        if not s.strip() or s.lstrip().startswith("#"):
            continue

        m = LINE_RE.match(s)
        if not m:
            print(f"Ошибка: строка {lineno}: не удалось разобрать формат", file=sys.stderr)
            sys.exit(1)

        name = m.group("name").strip()
        if not name:
            print(f"Ошибка: строка {lineno}: пустое название поезда", file=sys.stderr)
            sys.exit(1)

        if name in seen_names:
            print(f"Ошибка: строка {lineno}: поезд с названием {name!r} уже есть", file=sys.stderr)
            sys.exit(1)
        seen_names.add(name)

        arr_str = m.group("arr").strip()
        dep_str = m.group("dep").strip()

        try:
            arr = parse_time(arr_str, is_departure=False)
        except ValueError as e:
            print(f"Ошибка: строка {lineno}: {e}", file=sys.stderr)
            sys.exit(1)

        try:
            dep = parse_time(dep_str, is_departure=True)
        except ValueError as e:
            print(f"Ошибка: строка {lineno}: {e}", file=sys.stderr)
            sys.exit(1)

        if dep <= arr:
            dep += 24 * 60
        if dep - arr > 2 * 60:
            print(f"Ошибка: строка {lineno}: поезд {name!r} стоит дольше 2 часов", file=sys.stderr)
            sys.exit(1)

        trains.append((arr, dep, name, lineno, dep_str))

    if not trains:
        print("Минимальное количество платформ: 0")
        return

    order = sorted(range(len(trains)), key=lambda i: (trains[i][0], i))

    platforms = []
    for idx in order:
        arr, dep, name, _, _ = trains[idx]
        placed = False
        for p in platforms:
            if p[0] <= arr:
                p[0] = dep
                p[1].append(idx)
                placed = True
                break
        if not placed:
            platforms.append([dep, [idx]])

    out = [f"Минимальное количество платформ: {len(platforms)}", "", "Распределение по платформам:"]
    for i, (_, idxs) in enumerate(platforms, 1):
        parts = []
        for j in idxs:
            arr, dep, name, _, raw_dep = trains[j]
            parts.append(f"{name} ({fmt(arr)}–{show_dep(dep, raw_dep)})")
        out.append(f"  Платформа {i}: " + ", ".join(parts))

    print("\n".join(out))

if __name__ == "__main__":
    main(sys.argv[1:])