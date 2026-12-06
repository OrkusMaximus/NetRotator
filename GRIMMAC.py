#!/usr/bin/env python3
"""
GRIMMAC.py — смена MAC, hostname и IP для сетевых интерфейсов.
ОДИН ФАЙЛ: баннер GRIMMAC + утилита, без внешних зависимостей.

Функции (выбираются в меню):
  1. Смена MAC-адреса (случайный локальный unicast)
  2. Смена hostname (hostnamectl set-hostname)
  3. Смена IP (ip addr add/del, статический или DHCP)
  4. Ротация MAC по интервалу (цикл с откатом по Ctrl+C)

Только stdlib. Требует root. Логотип GRIMMAC встроен.
"""

import argparse
import atexit
import os
import random
import re
import signal
import subprocess
import sys
import time

# Логотип Malstrem: 37 строк (как в F:/Malstrem.txt, с сохранением отступов)
# Обновлён 2026-12-05: версия Орка сдвинута влево, кавычки убраны, пробелы сохранены
_LOGO = [
    "              :**##*###+",
    "            +#@@###########+:",
    "          *#*#@#######**#####+:",
    "         #####@####*####*####*+:",
    "       +#@#########+:+*****##**+",
    "      :*#@##*###:     :::**##***+:",
    "      +*#@####*+        +*+*****+:",
    "      **###**#*        ::*###***+:",
    "     ***####*:+@       :*****++*:",
    "     ***##+    *@   :*#+      ++",
    "     #**#+      ::+::#*       ::",
    "     ***+       : :::+:       :+",
    "     :***:       +:   **:     :+",
    "     :**#+  :::*#:    +*###*: ++",
    "      **###*****#:    +*+:+##**+",
    "     +**####*###*     +*#####**+",
    "      **###**+###: :++*######+::",
    "           *##############+",
    "            +*@@########**",
    "             *#@#*#######+",
    "             +++++++++++*+",
    "             :: :  ::   :",
    "                  ::     :*:",
    "            :    :**+    :+#+",
    "           *+    :**+     +#*:",
    "          **:    :*+",
    "                 :**:",
    "      **####***###*+++*#*####*+*#+:",
    "     ***+###**##**#**#*+::++++:",
    "                  +#+",
    "          *:     :+#*    :++:",
    "          ##:    :+#*    ++",
    "           *#+   +*#+  :+*+",
    "            +#+  +*#+",
    "                 +*#+",
    "                 +#*",
    "                 +*:",
]

# Блочный шрифт названия (5x5 + разделитель 2 колонки)
_FONT = {
    "A": [" ### ", "#   #", "#####", "#   #", "#   #"],
    "B": ["#### ", "#   #", "###  ", "#   #", "#### "],
    "C": [" ####", "#    ", "#    ", "#    ", " ####"],
    "D": ["#### ", "#   #", "#   #", "#   #", "#### "],
    "E": ["#####", "#    ", "#### ", "#    ", "#####"],
    "F": ["#####", "#    ", "#### ", "#    ", "#    "],
    "G": [" ####", "#    ", "#  ##", "#   #", " ####"],
    "H": ["#   #", "#   #", "#####", "#   #", "#   #"],
    "I": ["#####", "  #  ", "  #  ", "  #  ", "#####"],
    "J": ["    #", "    #", "    #", "#   #", " ### "],
    "K": ["#  # ", "# #  ", "##   ", "# #  ", "#  # "],
    "L": ["#    ", "#    ", "#    ", "#    ", "#####"],
    "M": ["#   #", "## ##", "# # #", "#   #", "#   #"],
    "N": ["#   #", "##  #", "# # #", "#  ##", "#   #"],
    "O": [" ### ", "#   #", "#   #", "#   #", " ### "],
    "P": ["#### ", "#   #", "#### ", "#    ", "#    "],
    "Q": [" ### ", "#   #", "# # #", "#  # ", " ## #"],
    "R": ["#### ", "#   #", "#### ", "#  # ", "#   #"],
    "S": [" ####", "###  ", "  ## ", "   ##", "#### "],
    "T": ["#####", "  #  ", "  #  ", "  #  ", "  #  "],
    "U": ["#   #", "#   #", "#   #", "#   #", " ### "],
    "V": ["#   #", "#   #", "#   #", " # # ", "  #  "],
    "W": ["#   #", "#   #", "# # #", "## ##", "#   #"],
    "X": ["#   #", " # # ", "  #  ", " # # ", "#   #"],
    "Y": ["#   #", " # # ", "  #  ", "  #  ", "  #  "],
    "Z": ["#####", "   # ", "  #  ", " #   ", "#####"],
    "0": [" ### ", "#  ##", "# # #", "##  #", " ### "],
    "1": ["  #  ", " ##  ", "  #  ", "  #  ", "#####"],
    "2": [" ### ", "#   #", "   # ", "  #  ", "#####"],
    "3": ["#### ", "    #", " ### ", "    #", "#### "],
    "4": ["   # ", "  ## ", " # # ", "#####", "   # "],
    "5": ["#####", "#    ", "#### ", "    #", "#### "],
    "6": [" ### ", "#    ", "#### ", "#   #", " ### "],
    "7": ["#####", "   # ", "  #  ", " #   ", " #   "],
    "8": [" ### ", "#   #", " ### ", "#   #", " ### "],
    "9": [" ### ", "#   #", " ####", "    #", " ### "],
    " ": ["     ", "     ", "     ", "     ", "     "],
    "-": ["     ", "     ", "#### ", "     ", "     "],
    ".": ["     ", "     ", "     ", "  ## ", "  ## "],
    "_": ["     ", "     ", "     ", "     ", "#####"],
    "=": ["     ", "#####", "     ", "#####", "     "],
}


def _block_text(text):
    """Блочная надпись (5 строк), буквы разделены 2 колонками."""
    rows = ["", "", "", "", ""]
    for n, ch in enumerate(text.upper()):
        g = _FONT.get(ch, _FONT[" "])
        pad = "  " if n else ""
        for i in range(5):
            rows[i] += pad + g[i]
    return rows


def banner_width():
    """Ширина блока = max(логотип, название GRIMMAC, 50)."""
    w_logo = max(len(l) for l in _LOGO)
    w_name = max(len(r) for r in _block_text("GRIMMAC"))
    return max(w_logo, w_name, 50)


def banner(version=None, extra=None, title="GRIMMAC"):
    """
    Логотип GRIMMAC списком строк. Полностью монохромный — без ANSI.

    Args:
        version: строка версии (опционально)
        extra: дополнительная строка параметров (опционально)
        title: название (по умолчанию "GRIMMAC")

    Returns:
        list[str]: строки баннера (50+ колонок)
    """
    W = banner_width()
    center = W / 2.0
    out = []

    # Логотип: ВСЕ строки должны быть одинаковой длины (30), 
    # потом центрируем как единый блок
    logo_width = max(len(l) for l in _LOGO)
    for row in _LOGO:
        # Дополняем строку до единой ширины логотипа
        padded = row.ljust(logo_width)
        # Центрируем весь логотип в блоке
        left = max(0, int(round(center - logo_width / 2.0)))
        out.append((" " * left + padded).ljust(W))

    # Название: центрируем по ширине блока
    for r in _block_text(title):
        left = max(0, int(round(center - len(r) / 2.0)))
        out.append((" " * left + r).ljust(W))

    # Разделитель + параметры (опционально)
    sub = [x for x in (version, extra) if x]
    if sub:
        out.append("=" * W)
        subline = "  |  ".join(sub)
        sleft = max(0, int(round(center - len(subline) / 2.0)))
        out.append((" " * sleft + subline).ljust(W))

    return out


import argparse
import atexit
import os
import random
import re
import signal
import subprocess
import sys
import time



STATE_DIR = "/run"
IFACE_SAFE = re.compile(r"^[A-Za-z0-9._-]{1,15}$")

ADJ = ["quiet", "amber", "rusty", "hollow", "pale", "iron", "swift", "grey",
       "distant", "cold", "rough", "violet", "sparse", "north", "urban"]
NOUN = ["harbor", "lantern", "cedar", "thicket", "meridian", "cobalt",
        "quarry", "tundra", "atrium", "pegasus", "anvil", "basalt"]

# MAC, изменённые в этой сессии: {iface: исходный_mac}.
# Возвращаются при выходе (пункт 0) и через atexit при Ctrl+C/исключении.
_session_macs = {}


def run(cmd, check=True):
    """Выполнить команду, вернуть CompletedProcess."""
    return subprocess.run(cmd, check=check, capture_output=True, text=True)


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def die(msg, code=1):
    print(f"[ОШИБКА] {msg}", file=sys.stderr, flush=True)
    sys.exit(code)


# ---------- Чтение состояния ----------

def read_mac(iface):
    with open(f"/sys/class/net/{iface}/address") as f:
        return f.read().strip().lower()


def get_hostname():
    return run(["hostname"], check=False).stdout.strip()


def get_ip(iface):
    """Первый IPv4-адрес интерфейса (или None)."""
    try:
        out = run(["ip", "-4", "-o", "addr", "show", iface]).stdout
        for line in out.splitlines():
            if "inet " in line:
                return line.split()[3].split("/")[0]
    except subprocess.CalledProcessError:
        pass
    return None


# ---------- Генерация ----------

def gen_mac(rng):
    """Валидный unicast MAC с locally administered битом."""
    b0 = (rng.randrange(256) & 0xFE) | 0x02
    octets = [b0] + [rng.randrange(256) for _ in range(5)]
    return ":".join(f"{o:02x}" for o in octets)


def gen_hostname(rng):
    """Прилагательное-существительное + опциональный числовой суффикс."""
    name = f"{rng.choice(ADJ)}-{rng.choice(NOUN)}"
    if rng.random() < 0.5:
        name += f"-{rng.randrange(10, 99)}"
    return name


# ---------- Применение ----------

def set_mac(iface, mac):
    """Смена MAC: down -> address -> up, с ретраем (дефект rtw88)."""
    was_up = os.path.exists(f"/sys/class/net/{iface}/operstate")
    applied = read_mac(iface)
    for attempt in range(3):
        if applied == mac:
            break
        if was_up or attempt > 0:
            run(["ip", "link", "set", iface, "down"], check=False)
        run(["ip", "link", "set", iface, "address", mac])
        if was_up or attempt > 0:
            run(["ip", "link", "set", iface, "up"], check=False)
        time.sleep(0.4)
        applied = read_mac(iface)
    return applied


def set_hostname(name):
    """hostnamectl set-hostname: transient + permanent."""
    run(["hostnamectl", "set-hostname", name])


def set_ip(iface, ip_cidr, remove_old=True):
    """Установка статического IP. ip_cidr вида '192.168.1.100/24'."""
    if remove_old:
        # Удаляем все текущие IPv4-адреса
        current = get_ip(iface)
        if current:
            run(["ip", "addr", "del", f"{current}/32", "dev", iface], check=False)
    run(["ip", "addr", "add", ip_cidr, "dev", iface])


def dhcp_release_renew(iface):
    """DHCP: release + renew. Kali использует dhcpcd, старые системы — dhclient.
    Проверяем наличие бинарника через shutil.which, а не ловим исключение."""
    import shutil
    if shutil.which("dhcpcd"):
        # dhcpcd: -x = stop/release, потом запуск заново
        run(["dhcpcd", "-x", "-4", iface], check=False)
        time.sleep(1)
        run(["dhcpcd", "-4", iface], check=False)
    elif shutil.which("dhclient"):
        run(["dhclient", "-r", iface], check=False)
        run(["dhclient", iface], check=False)
    else:
        log("ВНИМАНИЕ: ни dhcpcd, ни dhclient не найдены — DHCP renew невозможен")


# ---------- Меню ----------

def list_interfaces():
    """Список беспроводных интерфейсов (исключая lo)."""
    try:
        out = run(["ip", "-o", "link", "show"]).stdout
        ifaces = [line.split(":")[1].strip().split("@")[0]
                  for line in out.splitlines()
                  if "lo:" not in line]
        # Фильтруем беспроводные (есть wireless или phy80211)
        wireless = []
        for iface in ifaces:
            if os.path.exists(f"/sys/class/net/{iface}/wireless") or \
               os.path.exists(f"/sys/class/net/{iface}/phy80211"):
                wireless.append(iface)
        return wireless if wireless else ifaces
    except Exception:
        return []


def select_interface():
    """Запрос интерфейса у пользователя."""
    ifaces = list_interfaces()
    if not ifaces:
        die("не найдено сетевых интерфейсов")
    
    print("\nДоступные интерфейсы:")
    for i, iface in enumerate(ifaces, 1):
        mac = read_mac(iface) if os.path.exists(f"/sys/class/net/{iface}/address") else "n/a"
        ip = get_ip(iface) or "нет IP"
        print(f"  {i}. {iface}  MAC={mac}  IP={ip}")
    
    while True:
        try:
            choice = int(input("\nВыбери интерфейс (номер): ").strip())
            if 1 <= choice <= len(ifaces):
                return ifaces[choice - 1]
            print(f"Введи число от 1 до {len(ifaces)}")
        except ValueError:
            print("Введи число")


def change_mac_menu(iface):
    """Меню смены MAC."""
    print(f"\n=== Смена MAC для {iface} ===")
    print(f"Текущий MAC: {read_mac(iface)}")
    print("  1. Случайный MAC")
    print("  2. Задать вручную")
    
    choice = input("\nВыбор (1-2): ").strip()
    rng = random.SystemRandom()
    
    if choice == "1":
        new_mac = gen_mac(rng)
    elif choice == "2":
        new_mac = input("Введи MAC (формат xx:xx:xx:xx:xx:xx): ").strip()
        if not re.match(r"^([0-9a-f]{2}:){5}[0-9a-f]{2}$", new_mac.lower()):
            die("неверный формат MAC")
    else:
        log("Отменено")
        return
    
    # Сохраняем исходный MAC (один раз за сессию на интерфейс), потом меняем.
    _session_macs.setdefault(iface, read_mac(iface))
    applied = set_mac(iface, new_mac)
    if applied == new_mac:
        log(f"MAC изменён: {applied}")
    else:
        log(f"ВНИМАНИЕ: устройство вернуло {applied}, ожидался {new_mac}")


def change_hostname_menu(iface):
    """Меню смены hostname."""
    print(f"\n=== Смена hostname ===")
    print(f"Текущий hostname: {get_hostname()}")
    print("  1. Случайный hostname")
    print("  2. Задать вручную")
    
    choice = input("\nВыбор (1-2): ").strip()
    rng = random.SystemRandom()
    
    if choice == "1":
        new_name = gen_hostname(rng)
    elif choice == "2":
        new_name = input("Введи hostname: ").strip()
        if not re.match(r"^[a-z0-9-]{1,63}$", new_name.lower()):
            die("неверный hostname (RFC 1123: a-z, 0-9, -, до 63 симв.)")
    else:
        log("Отменено")
        return
    
    set_hostname(new_name)
    log(f"Hostname изменён: {new_name}")


def change_ip_menu(iface):
    """Меню смены IP."""
    print(f"\n=== Смена IP для {iface} ===")
    current = get_ip(iface)
    print(f"Текущий IP: {current or 'нет'}")
    print("  1. Статический IP")
    print("  2. DHCP (release + renew)")
    
    choice = input("\nВыбор (1-2): ").strip()
    
    if choice == "1":
        ip_input = input("Введи IP с маской (формат 192.168.1.100/24): ").strip()
        if not re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}/\d{1,2}$", ip_input):
            die("неверный формат IP/маска")
        set_ip(iface, ip_input)
        log(f"IP установлен: {ip_input}")
    elif choice == "2":
        dhcp_release_renew(iface)
        new_ip = get_ip(iface)
        log(f"DHCP renew: IP = {new_ip or 'не получен'}")
    else:
        log("Отменено")


def rotate_mac_loop(iface, interval):
    """Ротация MAC по интервалу с откатом по Ctrl+C."""
    print(f"\n=== Ротация MAC для {iface} (интервал {interval}с) ===")
    # Фиксируем исходный MAC один раз за сессию (setdefault: не затираем
    # значение, снятое до запуска ротации)
    _session_macs.setdefault(iface, read_mac(iface))
    orig_mac = read_mac(iface)
    log(f"Исходный MAC: {orig_mac}")
    log("Ctrl+C — остановка и откат")
    
    stop = False
    n = 0
    
    def handle_signal(signum, frame):
        nonlocal stop
        stop = True
        log(f"Получен сигнал {signal.Signals(signum).name}, останавливаюсь")
    
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    
    rng = random.SystemRandom()
    
    try:
        while not stop:
            new_mac = gen_mac(rng)
            applied = set_mac(iface, new_mac)
            n += 1
            log(f"#{n}: MAC = {applied}")
            
            # Спим дробными чанками для реакции на сигнал
            for _ in range(int(interval * 10)):
                if stop:
                    break
                time.sleep(0.1)
    finally:
        # Откат: возвращаем MAC, зафиксированный при старте этой ротации
        set_mac(iface, orig_mac)
        log(f"Откат: MAC восстановлен = {read_mac(iface)}")
        # Если до ротации MAC был изменён вручную (пункт 1) — не трогаем
        # его: он записан в _session_macs и вернётся при выходе (пункт 0)
        log(f"Итого ротаций: {n}")


def restore_session_macs():
    """Вернуть MAC всех интерфейсов, изменённых в этой сессии.
    Идемпотентен: вызывается при выходе (пункт 0) и через atexit
    (Ctrl+C, исключение). Повторный вызов ничего не делает."""
    if not _session_macs:
        return
    for iface, mac in list(_session_macs.items()):
        cur = read_mac(iface)
        if cur == mac:
            log(f"{iface}: MAC уже исходный ({mac}), откат не требуется")
        else:
            applied = set_mac(iface, mac)
            if applied == mac:
                log(f"Откат MAC {iface}: {cur} -> {applied}")
            else:
                log(f"ОШИБКА отката MAC {iface}: ожидался {mac}, "
                    f"получен {applied} — восстанови вручную: "
                    f"ip link set {iface} down && "
                    f"ip link set {iface} address {mac} && "
                    f"ip link set {iface} up")
        _session_macs.pop(iface, None)


def main_menu():
    """Главное меню."""
    # Баннер
    for line in banner("v1.1", "GRIMMAC"):
        print(line, flush=True)
    
    if os.geteuid() != 0:
        die("нужны права root")
    
    while True:
        print("\n=== ГЛАВНОЕ МЕНЮ ===")
        print("  1. Смена MAC")
        print("  2. Смена hostname")
        print("  3. Смена IP")
        print("  4. Ротация MAC по интервалу")
        print("  0. Выход")
        
        choice = input("\nВыбор: ").strip()
        
        if choice == "0":
            log("Выход — возврат MAC к исходным значениям...")
            restore_session_macs()
            log("Выход")
            break
        
        iface = select_interface()
        
        if choice == "1":
            change_mac_menu(iface)
        elif choice == "2":
            change_hostname_menu(iface)
        elif choice == "3":
            change_ip_menu(iface)
        elif choice == "4":
            try:
                interval = int(input("Интервал ротации (секунды, >=5): ").strip())
                if interval < 5:
                    die("интервал < 5с запрещён (MAC-шторм рвёт ассоциацию)")
                rotate_mac_loop(iface, interval)
            except ValueError:
                die("введи целое число")
        else:
            log("Неверный выбор")


if __name__ == "__main__":
    # Принудительный flush stdout/stderr — иначе при pipe/redirect вывод
    # буферизуется и создаётся иллюзия что скрипт "виснет"
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
    # Страховка: если сессия прервана исключениями/SIGTERM — вернуть MAC.
    # При штатном выходе (пункт 0) словари уже пусты, вызов ничего не делает.
    atexit.register(restore_session_macs)
    try:
        main_menu()
    except KeyboardInterrupt:
        print("\n[ОСТАНОВКА] Пользователь прервал работу — откат MAC...")
        restore_session_macs()
        sys.exit(0)