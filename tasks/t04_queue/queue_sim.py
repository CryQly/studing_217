import sys
import math
import random


class Customer:
    __slots__ = ("arrival", "service", "index")

    def __init__(self, arrival, service, index):
        self.arrival = arrival
        self.service = service
        self.index = index


class Cashier:
    __slots__ = ("number", "busy_until", "served", "total_service")

    def __init__(self, number):
        self.number = number
        self.busy_until = 0.0
        self.served = 0
        self.total_service = 0.0


class Simulator:
    def __init__(self, cashiers, max_queue, close_time=None, seed=None):
        self.cashiers = [Cashier(i + 1) for i in range(cashiers)]
        self.max_queue = max_queue
        self.close_time = close_time
        self.seed = seed
        self.queue = []
        self.queue_head = 0
        self.total_arrived = 0
        self.served = 0
        self.left_queue = 0
        self.wait_sum = 0.0
        self.wait_count = 0
        self.wait_max = 0.0
        self.wait_min = None
        self.queue_max = 0
        self.last_service_end = 0.0

    def _free_cashiers(self, t):
        return [c for c in self.cashiers if c.busy_until <= t]

    def _assign(self, cashier, customer, t):
        start = max(t, cashier.busy_until)
        wait = start - customer.arrival
        if wait < 0:
            wait = 0.0
        self.wait_sum += wait
        self.wait_count += 1
        if wait > self.wait_max:
            self.wait_max = wait
        if self.wait_min is None or wait < self.wait_min:
            self.wait_min = wait
        cashier.busy_until = start + customer.service
        cashier.served += 1
        cashier.total_service += customer.service
        self.served += 1
        if cashier.busy_until > self.last_service_end:
            self.last_service_end = cashier.busy_until

    def _serve_from_queue(self, t):
        while self.queue_head < len(self.queue):
            free = self._free_cashiers(t)
            if not free:
                break
            free.sort(key=lambda c: (c.busy_until, c.number))
            c = free[0]
            cust = self.queue[self.queue_head]
            self.queue_head += 1
            self._assign(c, cust, c.busy_until)
        if self.queue_head > 0 and self.queue_head * 2 > len(self.queue):
            self.queue = self.queue[self.queue_head:]
            self.queue_head = 0
        qlen = len(self.queue) - self.queue_head
        if qlen > self.queue_max:
            self.queue_max = qlen

    def add_customer(self, customer):
        t = customer.arrival
        if self.close_time is not None and t >= self.close_time:
            return
        self.total_arrived += 1
        self._serve_from_queue(t)
        free = self._free_cashiers(t)
        if free:
            free.sort(key=lambda c: c.number)
            self._assign(free[0], customer, t)
            return
        if not self.cashiers:
            self.left_queue += 1
            return
        if self.max_queue is not None and (len(self.queue) - self.queue_head) >= self.max_queue:
            self.left_queue += 1
            return
        self.queue.append(customer)
        qlen = len(self.queue) - self.queue_head
        if qlen > self.queue_max:
            self.queue_max = qlen
        self._serve_from_queue(t)

    def run_until(self, end_time=None):
        while self.queue_head < len(self.queue):
            if not self.cashiers:
                break
            if end_time is not None:
                free = [c for c in self.cashiers if c.busy_until <= end_time]
                if not free:
                    break
                c = min(free, key=lambda c: c.number)
            else:
                c = min(self.cashiers, key=lambda c: c.busy_until)
            cust = self.queue[self.queue_head]
            self.queue_head += 1
            self._assign(c, cust, c.busy_until)

    def report(self):
        lines = []
        if self.seed is not None:
            lines.append(f"Результаты симуляции (семя: {self.seed}):")
        else:
            lines.append("Результаты симуляции:")
	lines.append("DEBUG")
        lines.append("")
        lines.append("Общая статистика:")
        lines.append(f"  Всего пришло покупателей: {fmt_num(self.total_arrived)}")
        lines.append(f"  Обслужено покупателей: {fmt_num(self.served)}")
        lines.append(f"  Ушло из-за длинной очереди: {fmt_num(self.left_queue)}")
        lines.append("")
        lines.append("Время ожидания:")
        avg_wait = self.wait_sum / self.wait_count if self.wait_count else 0.0
        lines.append(f"  Среднее время ожидания: {avg_wait:.1f} мин")
        lines.append(f"  Максимальное время ожидания: {self.wait_max:.1f} мин")
        min_wait = self.wait_min if self.wait_min is not None else 0.0
        lines.append(f"  Минимальное время ожидания: {min_wait:.1f} мин")
        lines.append("")
        lines.append("Очередь:")
        lines.append(f"  Максимальная длина очереди: {fmt_num(self.queue_max)} {plural_people(self.queue_max)}")
        avg_service = (sum(c.total_service for c in self.cashiers) / self.served) if self.served else 0.0
        lines.append(f"  Среднее время обслуживания: {avg_service:.1f} мин на покупателя")
        lines.append("")
        lines.append("Загрузка кассиров:")
        if not self.cashiers:
            lines.append("  кассиров нет")
        else:
            work_time = max(self.close_time or 0.0, self.last_service_end)
            for c in self.cashiers:
                load = (c.total_service / work_time * 100.0) if work_time > 0 else 0.0
                lines.append(f"  Кассир {c.number}: обслужил {fmt_num(c.served)} {plural_served(c.served)}, загрузка {load:.0f}%")
        return "\n".join(lines)


def fmt_num(n):
    return f"{n:,}".replace(",", " ")


def plural_people(n):
    if n % 10 == 1 and n % 100 != 11:
        return "человек"
    if 2 <= n % 10 <= 4 and not (12 <= n % 100 <= 14):
        return "человека"
    return "человек"


def plural_served(n):
    if n % 10 == 1 and n % 100 != 11:
        return "покупателя"
    if 2 <= n % 10 <= 4 and not (12 <= n % 100 <= 14):
        return "покупателей"
    return "покупателей"


def parse_service(s):
    if "-" in s:
        parts = s.split("-")
        if len(parts) != 2:
            raise ValueError("неверный формат --service")
        try:
            lo = float(parts[0])
            hi = float(parts[1])
        except ValueError:
            raise ValueError("неверный формат --service")
        if not (math.isfinite(lo) and math.isfinite(hi)) or lo <= 0 or hi < lo:
            raise ValueError("неверный диапазон --service")
        return [lo, hi]
    raise ValueError("неверный формат --service")


def parse_args(argv):
    cashiers = 3
    max_queue = 10
    close_time = None
    seed = None
    minutes = 720.0
    interval = 0.5
    service = [2.0, 5.0]
    used = set()
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in used:
            raise ValueError(f"повтор параметра {a}")
        if a == "--cashiers":
            used.add(a)
            i += 1
            if i >= len(argv):
                raise ValueError("не указано значение --cashiers")
            try:
                cashiers = int(argv[i])
            except ValueError:
                raise ValueError(f"неверное значение --cashiers: {argv[i]!r}")
            if cashiers < 0:
                raise ValueError("--cashiers должно быть >= 0")
        elif a == "--max-queue":
            used.add(a)
            i += 1
            if i >= len(argv):
                raise ValueError("не указано значение --max-queue")
            v = argv[i]
            if v == "none":
                max_queue = None
            else:
                try:
                    max_queue = int(v)
                except ValueError:
                    raise ValueError(f"неверное значение --max-queue: {v!r}")
                if max_queue < 0:
                    raise ValueError("--max-queue должно быть >= 0")
        elif a == "--close":
            used.add(a)
            i += 1
            if i >= len(argv):
                raise ValueError("не указано значение --close")
            try:
                close_time = float(argv[i])
            except ValueError:
                raise ValueError(f"неверное значение --close: {argv[i]!r}")
            if not math.isfinite(close_time) or close_time < 0:
                raise ValueError("--close должно быть >= 0")
        elif a == "--seed":
            used.add(a)
            i += 1
            if i >= len(argv):
                raise ValueError("не указано значение --seed")
            try:
                seed = int(argv[i])
            except ValueError:
                raise ValueError(f"неверное значение --seed: {argv[i]!r}")
        elif a == "--minutes":
            used.add(a)
            i += 1
            if i >= len(argv):
                raise ValueError("не указано значение --minutes")
            try:
                minutes = float(argv[i])
            except ValueError:
                raise ValueError(f"неверное значение --minutes: {argv[i]!r}")
            if not math.isfinite(minutes) or minutes < 0:
                raise ValueError("--minutes должно быть >= 0")
        elif a == "--interval":
            used.add(a)
            i += 1
            if i >= len(argv):
                raise ValueError("не указано значение --interval")
            try:
                interval = float(argv[i])
            except ValueError:
                raise ValueError(f"неверное значение --interval: {argv[i]!r}")
            if not math.isfinite(interval) or interval <= 0:
                raise ValueError("--interval должно быть > 0")
        elif a == "--service":
            used.add(a)
            i += 1
            if i >= len(argv):
                raise ValueError("не указано значение --service")
            service = parse_service(argv[i])
        elif a.startswith("--"):
            raise ValueError(f"неизвестный параметр {a}")
        else:
            raise ValueError(f"лишний аргумент: {a}")
        i += 1
    if seed is None:
        if used & {"--minutes", "--interval", "--service"}:
            raise ValueError("--minutes, --interval, --service только вместе с --seed")
    else:
        if "--close" in used:
            raise ValueError("--close не используется вместе с --seed")
    return cashiers, max_queue, close_time, seed, minutes, interval, service


def read_customers(stream):
    customers = []
    lineno = 0
    for line in stream:
        lineno += 1
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) != 2:
            raise ValueError(f"строка {lineno}: неверный формат строки: {line!r}")
        try:
            arr = float(parts[0])
            srv = float(parts[1])
        except ValueError:
            raise ValueError(f"строка {lineno}: неверный формат числа: {line!r}")
        if not math.isfinite(arr) or not math.isfinite(srv):
            raise ValueError(f"строка {lineno}: нечисловое значение: {line!r}")
        if arr < 0 or srv <= 0:
            raise ValueError(f"строка {lineno}: недопустимое значение: {line!r}")
        customers.append(Customer(arr, srv, len(customers)))
    customers.sort(key=lambda c: (c.arrival, c.index))
    return customers


def gen_customers(seed, minutes, interval, service_range):
    rng = random.Random(seed)
    t = 0.0
    customers = []
    while True:
        t += rng.expovariate(1.0 / interval)
        if t >= minutes:
            break
        srv = rng.uniform(service_range[0], service_range[1])
        customers.append(Customer(t, srv, len(customers)))
    return customers


def main(argv):
    try:
        cashiers, max_queue, close_time, seed, minutes, interval, service = parse_args(argv)
    except ValueError as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        sys.exit(2)

    if seed is None:
        try:
            customers = read_customers(sys.stdin)
        except ValueError as e:
            print(f"Ошибка: {e}", file=sys.stderr)
            sys.exit(1)
        sim = Simulator(cashiers, max_queue, close_time, None)
        for c in customers:
            sim.add_customer(c)
        sim.run_until(None)
        print(sim.report())
    else:
        customers = gen_customers(seed, minutes, interval, service)
        sim = Simulator(cashiers, max_queue, minutes, seed)
        for c in customers:
            sim.add_customer(c)
        sim.run_until(None)
        print(sim.report())


if __name__ == "__main__":
    main(sys.argv[1:])