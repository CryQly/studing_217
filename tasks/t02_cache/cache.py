import sys
import os
import time


class Node:
    __slots__ = ("key", "value", "prev", "next")

    def __init__(self, key=None, value=None):
        self.key = key
        self.value = value
        self.prev = None
        self.next = None


class ChainingHashTable:
    def __init__(self, capacity=1024):
        self.capacity = capacity
        self.buckets = [[] for _ in range(capacity)]

    def _hash(self, key):
        h = 0
        for ch in key:
            h = (h * 31 + ord(ch)) & 0xFFFFFFFF
        return h % self.capacity

    def get(self, key):
        idx = self._hash(key)
        for k, v in self.buckets[idx]:
            if k == key:
                return v
        return None

    def put(self, key, value):
        idx = self._hash(key)
        for i, (k, v) in enumerate(self.buckets[idx]):
            if k == key:
                self.buckets[idx][i] = (key, value)
                return
        self.buckets[idx].append((key, value))

    def delete(self, key):
        idx = self._hash(key)
        bucket = self.buckets[idx]
        for i, (k, v) in enumerate(bucket):
            if k == key:
                del bucket[i]
                return True
        return False


class LRUCache:
    def __init__(self, size, delay=0.0):
        self.size = size
        self.delay = delay
        self.head = Node()
        self.tail = Node()
        self.head.next = self.tail
        self.tail.prev = self.head
        self.index = ChainingHashTable()
        self.count = 0

    def _remove(self, node):
        node.prev.next = node.next
        node.next.prev = node.prev

    def _add_front(self, node):
        node.prev = self.head
        node.next = self.head.next
        self.head.next.prev = node
        self.head.next = node

    def _touch(self, node):
        self._remove(node)
        self._add_front(node)

    def get_node(self, key):
        node = self.index.get(key)
        if node is None:
            return None
        self._touch(node)
        return node

    def put(self, key, value):
        node = self.index.get(key)
        if node is not None:
            node.value = value
            self._touch(node)
            return
        if self.count >= self.size:
            lru = self.tail.prev
            self._remove(lru)
            self.index.delete(lru.key)
            self.count -= 1
        node = Node(key, value)
        self.index.put(key, node)
        self._add_front(node)
        self.count += 1

    def delete(self, key):
        node = self.index.get(key)
        if node is None:
            return False
        self._remove(node)
        self.index.delete(key)
        self.count -= 1
        return True

    def list_keys(self):
        result = []
        cur = self.head.next
        while cur is not self.tail:
            result.append(cur.key)
            cur = cur.next
        return result


class Cache:
    def __init__(self, size, delay=0.0):
        self.size = size
        self.delay = delay
        self.lru = LRUCache(size, delay)
        self.source = ChainingHashTable()

    def load_catalog(self, path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.rstrip("\n")
                if not line.strip() or ";" not in line:
                    continue
                art, prod = line.split(";", 1)
                self.source.put(art.strip(), prod.strip())

    def get(self, key):
        node = self.lru.get_node(key)
        if node is not None:
            return node.value
        if self.delay > 0:
            time.sleep(self.delay)
        value = self.source.get(key)
        if value is not None:
            self.lru.put(key, value)
        return value

    def put(self, key, value):
        self.lru.put(key, value)

    def delete(self, key):
        return self.lru.delete(key)

    def list_keys(self):
        return self.lru.list_keys()


def format_number(n):
    return f"{n:,}".replace(",", " ")


def parse_args(argv):
    if not argv:
        raise ValueError("не указан файл каталога")
    catalog_path = None
    size = 1000
    delay = 0.0
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--size":
            i += 1
            if i >= len(argv):
                raise ValueError("не указано значение --size")
            try:
                size = int(argv[i])
            except ValueError:
                raise ValueError("неверное значение --size")
            if size <= 0:
                raise ValueError("--size должно быть > 0")
        elif a == "--delay":
            i += 1
            if i >= len(argv):
                raise ValueError("не указано значение --delay")
            try:
                delay = float(argv[i])
            except ValueError:
                raise ValueError("неверное значение --delay")
            if delay < 0:
                raise ValueError("--delay должно быть >= 0")
        elif a.startswith("--"):
            raise ValueError(f"неизвестный параметр {a}")
        else:
            if catalog_path is not None:
                raise ValueError("лишний аргумент")
            catalog_path = a
        i += 1
    if catalog_path is None:
        raise ValueError("не указан файл каталога")
    return catalog_path, size, delay


def main(argv):
    try:
        catalog_path, size, delay = parse_args(argv)
    except ValueError as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        sys.exit(2)

    if not os.path.exists(catalog_path):
        print(f"Ошибка: файл не найден: {catalog_path}", file=sys.stderr)
        sys.exit(1)

    cache = Cache(size, delay)
    try:
        cache.load_catalog(catalog_path)
    except OSError as e:
        print(f"Ошибка: не удалось прочитать файл: {e}", file=sys.stderr)
        sys.exit(1)

    for line in sys.stdin:
        line = line.rstrip("\n")
        if not line.strip():
            continue
        stripped = line.lstrip()
        parts = stripped.split(None, 1)
        cmd = parts[0]
        arg = parts[1].strip() if len(parts) > 1 else ""

        if cmd == "get":
            if not arg:
                print("ОШИБКА: пустой артикул")
                continue
            val = cache.get(arg)
            if val is None:
                print(f"{arg}: [товар не найден]")
            else:
                print(f'{arg}: "{val}"')
        elif cmd == "put":
            if not arg or ";" not in arg:
                print("ОШИБКА: put требует артикул; товар")
                continue
            art, prod = arg.split(";", 1)
            art = art.strip()
            prod = prod.strip()
            if not art or not prod:
                print("ОШИБКА: пустой артикул или товар")
                continue
            cache.put(art, prod)
            print(f"{art}: сохранено")
        elif cmd == "del":
            if not arg:
                print("ОШИБКА: пустой артикул")
                continue
            if cache.delete(arg):
                print(f"{arg}: удалено")
            else:
                print(f"{arg}: не найдено")
        elif cmd == "list":
            keys = cache.list_keys()
            if keys:
                print(f"Список ({format_number(len(keys))} из {format_number(size)}): " + ", ".join(keys))
            else:
                print(f"Список (0 из {format_number(size)}): пусто")
        else:
            print(f"ОШИБКА: неизвестная команда {cmd!r}")


if __name__ == "__main__":
    main(sys.argv[1:])