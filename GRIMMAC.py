#!/usr/bin/env python3
"""GRIMMAC v1.3 — смена MAC / hostname / IP + ротация MAC.

Без аргументов — интерактивное меню (откат MAC при выходе).
CLI-режим — изменения сохраняются, откат по --restore.

Примеры:
    grimmac.py -l
    grimmac.py -i wlan0 -m random
    grimmac.py -i wlan0 -m 02:11:22:33:44:55
    grimmac.py -i wlan0 --ip 192.168.1.50/24
    grimmac.py -i wlan0 --ip 192.168.1.50/24 --keep-others
    grimmac.py -i wlan0 --dhcp
    grimmac.py -i wlan0 -r 30 --renew
    grimmac.py -H random
    grimmac.py --restore
    grimmac.py -i wlan0 --status
"""

import argparse
import atexit
import ipaddress
import json
import os
import random
import re
import shutil
import signal
import socket
import subprocess
import sys
import time

# ============================== Баннер ==============================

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


# ============================== Maelstrom palette ==============================
# truecolor ANSI; off when stdout is not a TTY or NO_COLOR is set
if sys.stdout.isatty() and not os.environ.get("NO_COLOR"):
    MAEL_RED = "\033[38;2;255;26;26m"      # #ff1a1a
    MAEL_INDIGO = "\033[38;2;106;90;255m"  # #6a5aff
    MAEL_TEXT = "\033[38;2;232;224;224m"   # #e8e0e0
    MAEL_RESET = "\033[0m"
else:
    MAEL_RED = MAEL_INDIGO = MAEL_TEXT = MAEL_RESET = ""


def _block_text(text):
    rows = ["", "", "", "", ""]
    for n, ch in enumerate(text.upper()):
        g = _FONT.get(ch, _FONT[" "])
        pad = "  " if n else ""
        for i in range(5):
            rows[i] += pad + g[i]
    return rows


def banner_width(title="GRIMMAC"):
    return max(max(len(l) for l in _LOGO),
               max(len(r) for r in _block_text(title)), 50)


def banner(version=None, extra=None, title="GRIMMAC"):
    W = banner_width(title)
    center = W / 2.0
    out = []
    logo_width = max(len(l) for l in _LOGO)
    for row in _LOGO:
        left = max(0, int(round(center - logo_width / 2.0)))
        out.append(MAEL_INDIGO + (" " * left + row.ljust(logo_width)).ljust(W) + MAEL_RESET)
    for r in _block_text(title):
        left = max(0, int(round(center - len(r) / 2.0)))
        out.append(MAEL_RED + (" " * left + r).ljust(W) + MAEL_RESET)
    sub = [x for x in (version, extra) if x]
    if sub:
        out.append(MAEL_TEXT + "=" * W + MAEL_RESET)
        subline = "  |  ".join(sub)
        sleft = max(0, int(round(center - len(subline) / 2.0)))
        out.append(MAEL_TEXT + (" " * sleft + subline).ljust(W) + MAEL_RESET)
    # Maelstrom splash — first line (convention: all projects)
    splash = "▓▒░ MAELSTROM ░▒▓"
    spl = max(0, int(round(center - len(splash) / 2.0)))
    out.insert(0, MAEL_RED + (" " * spl + splash).ljust(W) + MAEL_RESET)
    return out


# ============================== Константы ==============================

VERSION = "v1.4"
STATE_DIR = "/run/grimmac"          # tmpfs: переживает kill -9, но не ребут
STATE_FILE = os.path.join(STATE_DIR, "session.json")
IFACE_SAFE = re.compile(r"^[A-Za-z0-9._-]{1,15}$")
MAC_RE = re.compile(r"^(?:[0-9a-f]{2}:){5}[0-9a-f]{2}$")

ADJ = ["quiet", "amber", "rusty", "hollow", "pale", "iron", "swift", "grey",
       "distant", "cold", "rough", "violet", "sparse", "north", "urban"]
NOUN = ["harbor", "lantern", "cedar", "thicket", "meridian", "cobalt",
        "quarry", "tundra", "atrium", "pegasus", "anvil", "basalt"]

# Исходные значения этой сессии (для отката).
_session_macs = {}          # {iface: исходный MAC}
_session_ips = set()        # интерфейсы, где менялся IP (для --restore)
_session_hostname = None    # исходный hostname
_auto_restore = False       # True только в интерактивном меню


# ============================== Базовые утилиты ==============================

def run(cmd, check=True, timeout=30):
    """subprocess с внятной ошибкой (stderr внутри) и таймаутом."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        if check:
            raise RuntimeError(f"таймаут {timeout}с: {' '.join(cmd)}")
        return None
    if check and p.returncode != 0:
        detail = p.stderr.strip() or p.stdout.strip() or "без вывода"
        raise RuntimeError(f"{' '.join(cmd)} → код {p.returncode}: {detail}")
    return p


def log(msg):
    print(f"{MAEL_INDIGO}[{time.strftime('%H:%M:%S')}]{MAEL_RESET} {msg}", flush=True)


def die(msg, code=1):
    print(f"{MAEL_RED}[ОШИБКА]{MAEL_RESET} {msg}", file=sys.stderr, flush=True)
    sys.exit(code)


def need_root():
    if os.geteuid() != 0:
        die("нужны права root")


# ============================== sysfs / сеть ==============================

def _sys_read(iface, name):
    with open(f"/sys/class/net/{iface}/{name}") as f:
        return f.read().strip()


def read_mac(iface):
    return _sys_read(iface, "address").lower()


def perm_mac(iface):
    """Аппаратный MAC (есть не у всех драйверов)."""
    try:
        return _sys_read(iface, "perm_address").lower()
    except OSError:
        return None


def iface_admin_up(iface):
    """Административное состояние (IFF_UP), а не наличие operstate."""
    try:
        return bool(int(_sys_read(iface, "flags"), 16) & 0x1)
    except (OSError, ValueError):
        return True


def iface_exists(iface):
    return bool(IFACE_SAFE.match(iface)) and os.path.isdir(f"/sys/class/net/{iface}")


def get_hostname():
    return socket.gethostname()


def get_ip(iface):
    """Первый IPv4 интерфейса (JSON iproute2, фолбэк на текстовый вывод)."""
    p = run(["ip", "-j", "-4", "addr", "show", "dev", iface], check=False)
    if p and p.returncode == 0 and p.stdout.strip():
        try:
            for it in json.loads(p.stdout):
                for a in it.get("addr_info", []):
                    if a.get("family") == "inet" and a.get("local"):
                        return a["local"]
            return None
        except json.JSONDecodeError:
            pass
    p = run(["ip", "-4", "-o", "addr", "show", "dev", iface], check=False)
    if p and p.returncode == 0:
        for line in p.stdout.splitlines():
            parts = line.split()
            if "inet" in parts:
                i = parts.index("inet")
                if i + 1 < len(parts):
                    return parts[i + 1].split("/")[0]
    return None


def get_ipv4_list(iface):
    """Все IPv4 интерфейса: [(адрес/префикс, 'global'|'secondary'), ...].

    'secondary' — адрес, добавленный вручную (ip addr add) поверх другого;
    ядро помечает его флагом secondary=true (scope при этом global).
    """
    p = run(["ip", "-j", "-4", "addr", "show", "dev", iface], check=False)
    out = []
    if p and p.returncode == 0 and p.stdout.strip():
        try:
            for it in json.loads(p.stdout):
                for a in it.get("addr_info", []):
                    if a.get("family") == "inet" and a.get("local"):
                        kind = "secondary" if a.get("secondary") else "global"
                        out.append((f"{a['local']}/{a.get('prefixlen', 0)}", kind))
        except json.JSONDecodeError:
            pass
    return out


def status_report(iface):
    """Полная идентичность интерфейса: MAC (+ HW), IPv4, hostname, NM."""
    print(f"\n{MAEL_INDIGO}=== {iface} ==={MAEL_RESET}")
    try:
        print(f"MAC:   {read_mac(iface)}")
        hw = perm_mac(iface)
        if hw:
            print(f"HW MAC: {hw}" + ("" if hw == read_mac(iface) else "  (отличается — смена MAC активна)"))
    except OSError as e:
        print(f"MAC:   н/д ({e})")
    for addr, scope in get_ipv4_list(iface):
        mark = "" if scope == "global" else "  [добавлен вручную]"
        print(f"IPv4:  {addr}{mark}")
    if not get_ipv4_list(iface):
        print("IPv4:  нет")
    print(f"hostname: {get_hostname()}")
    states = nm_states()
    if states.get(iface) not in (None, "unmanaged", "unavailable"):
        print(f"NM:      управляется NetworkManager ({states[iface]})")
    else:
        print("NM:      не управляется NetworkManager")


def list_interfaces():
    """Беспроводные в приоритете; если нет — все кроме lo. Без subprocess."""
    try:
        names = sorted(os.listdir("/sys/class/net"))
    except OSError:
        return []
    ifaces = [n for n in names if n != "lo" and IFACE_SAFE.match(n)]
    wireless = [n for n in ifaces
                if os.path.exists(f"/sys/class/net/{n}/wireless")
                or os.path.exists(f"/sys/class/net/{n}/phy80211")]
    return wireless or ifaces


# ---------- NetworkManager ----------

def nm_running():
    if not shutil.which("nmcli"):
        return False
    p = run(["nmcli", "-t", "-f", "RUNNING", "general"], check=False, timeout=5)
    return bool(p and p.returncode == 0 and p.stdout.strip() == "running")


def nm_states():
    if not nm_running():
        return {}
    p = run(["nmcli", "-t", "-f", "DEVICE,STATE", "device", "status"],
            check=False, timeout=5)
    states = {}
    if p and p.returncode == 0:
        for line in p.stdout.splitlines():
            dev, _, state = line.partition(":")
            states[dev] = state
    return states


def nm_managed(iface):
    return nm_states().get(iface, "unmanaged") not in ("unmanaged", "unavailable")


# ============================== Валидация / генерация ==============================

def normalize_mac(mac):
    """Lowercase + unicast + не нулевой. None если невалиден."""
    mac = mac.strip().lower()
    if not MAC_RE.match(mac):
        return None
    first = int(mac[:2], 16)
    if first & 0x01:            # multicast/broadcast
        return None
    if mac == "00:00:00:00:00:00":
        return None
    return mac


def gen_mac(rng, avoid=None):
    """Unicast + locally administered; не повторяет avoid."""
    while True:
        b0 = (rng.randrange(256) & 0xFE) | 0x02
        octets = [b0] + [rng.randrange(256) for _ in range(5)]
        mac = ":".join(f"{o:02x}" for o in octets)
        if mac != avoid:
            return mac


def normalize_hostname(name):
    """RFC 1123: метки a-z0-9-, без дефиса по краям, <=63 на метку."""
    name = name.strip().lower()
    if not name or len(name) > 253:
        return None
    for label in name.split("."):
        if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label):
            return None
    return name


def gen_hostname(rng):
    name = f"{rng.choice(ADJ)}-{rng.choice(NOUN)}"
    if rng.random() < 0.5:
        name += f"-{rng.randrange(10, 99)}"
    return name


# ============================== Состояние сессии ==============================

def save_state():
    """Атомарная запись в /run. Пусто — файл удаляется."""
    try:
        if not _session_macs and not _session_hostname and not _session_ips:
            clear_state()
            return
        os.makedirs(STATE_DIR, exist_ok=True)
        tmp = STATE_FILE + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"macs": _session_macs, "hostname": _session_hostname,
                       "ips": sorted(_session_ips)}, f)
        os.replace(tmp, STATE_FILE)
    except OSError as e:
        log(f"ВНИМАНИЕ: состояние не сохранено: {e}")


def load_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def _adopt_state(st):
    """Загрузить состояние прошлой сессии в память (после подтверждения)."""
    for iface, mac in (st.get("macs") or {}).items():
        _session_macs.setdefault(iface, mac)
    for iface in (st.get("ips") or []):
        _session_ips.add(iface)
    global _session_hostname
    if st.get("hostname") and _session_hostname is None:
        _session_hostname = st["hostname"]


def clear_state():
    try:
        os.remove(STATE_FILE)
    except FileNotFoundError:
        pass
    except OSError as e:
        log(f"ВНИМАНИЕ: не удалось удалить {STATE_FILE}: {e}")


def remember_original(iface):
    if iface not in _session_macs:
        _session_macs[iface] = read_mac(iface)
        save_state()


def restore_session_macs():
    """Идемпотентный откат MAC. Вызывается при выходе и через atexit."""
    for iface, mac in list(_session_macs.items()):
        try:
            cur = read_mac(iface)
        except OSError:
            log(f"{iface}: интерфейс исчез — откат невозможен")
            _session_macs.pop(iface, None)
            continue
        if cur == mac:
            log(f"{iface}: MAC уже исходный ({mac})")
        else:
            try:
                applied = set_mac(iface, mac)
            except RuntimeError as e:
                applied = None
                log(f"ОШИБКА отката {iface}: {e}")
            if applied == mac:
                log(f"Откат MAC {iface}: {cur} -> {applied}")
            else:
                log(f"ОШИБКА отката {iface}: верни вручную: "
                    f"ip link set {iface} down && "
                    f"ip link set {iface} address {mac} && "
                    f"ip link set {iface} up")
        _session_macs.pop(iface, None)
    save_state()


def restore_hostname():
    global _session_hostname
    if _session_hostname and get_hostname() != _session_hostname:
        try:
            run(["hostnamectl", "set-hostname", _session_hostname])
            log(f"Hostname возвращён: {_session_hostname}")
        except RuntimeError as e:
            log(f"ОШИБКА отката hostname: {e}")
    _session_hostname = None
    save_state()


def restore_ips():
    """Откат IP-изменений сессии (CLI-режим): DHCP renew на затронутых интерфейсах.

    MAC и hostname хранятся в состоянии и откатываются всегда; IP-адрес
    в CLI-режиме сохраняется до явного --restore — этот откат и есть.
    """
    ifaces = sorted(_session_ips)
    if not ifaces:
        return
    for iface in ifaces:
        log(f"DHCP renew {iface} (откат IP)")
        dhcp_release_renew(iface)
        log(f"{iface}: IP = {get_ip(iface) or 'не получен'}")
    _session_ips.clear()
    save_state()


def restore_from_state(interactive=True):
    """Откат после аварийного завершения (kill -9 и т.п.) или --restore."""
    st = load_state()
    if not st or (not st.get("macs") and not st.get("hostname") and not st.get("ips")):
        log("Сохранённого состояния нет — откатывать нечего")
        clear_state()
        return
    macs = st.get("macs") or {}
    host = st.get("hostname")
    ips = st.get("ips") or []
    print("\nНайдено состояние прошлой сессии (аварийное завершение?):")
    for iface, mac in macs.items():
        print(f"  {iface}: исходный MAC {mac}")
    if host:
        print(f"  hostname: {host}")
    for iface in ips:
        print(f"  {iface}: менялся IP (откат = DHCP renew)")
    if interactive:
        ans = input("Восстановить? [Y/n]: ").strip().lower()
        if ans not in ("", "y", "yes", "д", "да"):
            log("Откат пропущен, состояние удалено")
            clear_state()
            return
    _adopt_state(st)
    for iface, mac in macs.items():
        if not iface_exists(iface):
            log(f"{iface}: нет такого интерфейса — пропуск")
            continue
        try:
            applied = set_mac(iface, mac)
            log(f"{iface}: {'OK' if applied == mac else 'НЕ удалось'} ({applied})")
        except RuntimeError as e:
            log(f"{iface}: {e}")
    if host:
        try:
            run(["hostnamectl", "set-hostname", host])
            log(f"Hostname восстановлен: {host}")
        except RuntimeError as e:
            log(f"hostname: {e}")
    # IP: точный откат невозможен (старый адрес не хранится) — DHCP renew
    for iface in ips:
        if iface_exists(iface):
            log(f"DHCP renew {iface} (откат IP)")
            dhcp_release_renew(iface)
            log(f"{iface}: IP = {get_ip(iface) or 'не получен'}")
    clear_state()


# ============================== Применение ==============================

def set_mac(iface, mac):
    """down -> address -> up, 3 попытки (дефект rtw88 и подобных)."""
    mac = mac.lower()
    was_up = iface_admin_up(iface)
    applied = read_mac(iface)
    last_err = None
    for attempt in range(3):
        if applied == mac:
            return applied
        try:
            if was_up or attempt:
                run(["ip", "link", "set", iface, "down"], check=False)
            run(["ip", "link", "set", iface, "address", mac])
        except RuntimeError as e:
            last_err = e
        finally:
            if was_up:
                run(["ip", "link", "set", iface, "up"], check=False)
        time.sleep(0.4 + 0.2 * attempt)
        applied = read_mac(iface)
    if applied != mac and last_err:
        log(f"ВНИМАНИЕ: {last_err}")
    return applied


def apply_hostname(name):
    global _session_hostname
    if _session_hostname is None:
        _session_hostname = get_hostname()
    run(["hostnamectl", "set-hostname", name])
    save_state()


def set_ip(iface, cidr, keep_others=False):
    """Статический IPv4.

    По умолчанию удаляет ВСЕ текущие IPv4 (flush) и ставит новый.
    keep_others=True — заменяет только глобальный (DHCP/RA) адрес,
    вручную добавленные secondary-адреса сохраняются.
    """
    try:
        addr = ipaddress.ip_interface(cidr)
    except ValueError:
        raise ValueError(f"неверный IP/маска: {cidr}")
    if addr.version != 4:
        raise ValueError("поддерживается только IPv4")
    if keep_others:
        removed = 0
        for a, kind in get_ipv4_list(iface):
            if kind == "global":
                run(["ip", "addr", "del", a, "dev", iface], check=False)
                removed += 1
        log(f"Удалено глобальных IPv4: {removed} (secondary сохранены)")
    else:
        run(["ip", "-4", "addr", "flush", "dev", iface])
    run(["ip", "addr", "add", str(addr), "dev", iface])
    _session_ips.add(iface)
    save_state()


def dhcp_release_renew(iface):
    """NM → reconnect через nmcli; иначе dhcpcd/dhclient."""
    if nm_managed(iface):
        log("DHCP через NetworkManager (disconnect/connect)")
        run(["nmcli", "device", "disconnect", iface], check=False)
        time.sleep(1)
        run(["nmcli", "device", "connect", iface], check=False)
        return
    if shutil.which("dhcpcd"):
        run(["dhcpcd", "-x", "-4", iface], check=False)
        time.sleep(1)
        run(["dhcpcd", "-4", iface], check=False)
    elif shutil.which("dhclient"):
        run(["dhclient", "-r", iface], check=False)
        run(["dhclient", iface], check=False, timeout=60)
    else:
        log("ВНИМАНИЕ: нет dhcpcd/dhclient, NM не управляет — renew невозможен")


# ============================== Ротация ==============================

def rotate_mac_loop(iface, interval, renew=False):
    remember_original(iface)
    orig = read_mac(iface)
    managed = nm_managed(iface)
    print(f"\n=== Ротация MAC {iface}: каждые {interval}с ===")
    log(f"Исходный MAC: {orig}; Ctrl+C — стоп + откат")
    if managed:
        log("NetworkManager: временно managed=no (иначе NM перетрёт MAC)")
        run(["nmcli", "device", "set", iface, "managed", "no"], check=False)

    # ВАЖНО: сохраняем и потом восстанавливаем прежние обработчики,
    # иначе Ctrl+C в главном меню перестанет работать после ротации.
    old_handlers = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
    stop = False

    def handle_signal(signum, frame):
        nonlocal stop
        stop = True
        log(f"{signal.Signals(signum).name}: останавливаюсь")

    for s in old_handlers:
        signal.signal(s, handle_signal)

    rng = random.SystemRandom()
    n = fails = 0
    try:
        while not stop:
            new = gen_mac(rng, avoid=orig)
            applied = set_mac(iface, new)
            if applied == new:
                n += 1
                fails = 0
                log(f"#{n}: MAC = {applied}")
            else:
                fails += 1
                log(f"ВНИМАНИЕ: драйвер вернул {applied}, ожидался {new} ({fails}/5)")
                if fails >= 5:
                    log("5 неудач подряд — останавливаюсь")
                    break
            if renew and not stop:
                dhcp_release_renew(iface)
            for _ in range(int(interval * 10)):
                if stop:
                    break
                time.sleep(0.1)
    finally:
        for s, h in old_handlers.items():
            signal.signal(s, h)
        set_mac(iface, orig)
        if managed:
            run(["nmcli", "device", "set", iface, "managed", "yes"], check=False)
        log(f"Откат: MAC = {read_mac(iface)}; успешных ротаций: {n}")


# ============================== Меню ==============================

def select_interface():
    ifaces = list_interfaces()
    if not ifaces:
        die("не найдено сетевых интерфейсов")
    states = nm_states()
    print("\nДоступные интерфейсы:")
    for i, iface in enumerate(ifaces, 1):
        try:
            mac = read_mac(iface)
        except OSError:
            mac = "n/a"
        ip = get_ip(iface) or "нет IP"
        tag = " [NM]" if states.get(iface) not in (None, "unmanaged", "unavailable") else ""
        print(f"  {i}. {iface:12} MAC={mac}  IP={ip}{tag}")
    print("  0. Назад")
    while True:
        raw = input("\nНомер: ").strip()
        if raw == "0":
            return None
        try:
            n = int(raw)
            if 1 <= n <= len(ifaces):
                return ifaces[n - 1]
        except ValueError:
            pass
        print(f"Введи число 0–{len(ifaces)}")


def change_mac_menu(iface):
    print(f"\n=== Смена MAC {iface} ===")
    print(f"Текущий MAC: {read_mac(iface)}")
    if nm_managed(iface):
        log("NM управляет интерфейсом — при reconnect MAC может сброситься")
    print("  1. Случайный (unicast, locally administered)")
    print("  2. Ввести вручную")
    choice = input("\nВыбор (1-2): ").strip()
    rng = random.SystemRandom()
    if choice == "1":
        new = gen_mac(rng, avoid=read_mac(iface))
    elif choice == "2":
        new = normalize_mac(input("MAC (xx:xx:xx:xx:xx:xx): "))
        if not new:
            raise ValueError("нужен unicast, не нулевой, формат xx:xx:xx:xx:xx:xx")
        if not int(new[:2], 16) & 0x02:
            log("Замечание: это OUI вендора (бит locally administered не установлен)")
    else:
        log("Отменено")
        return
    remember_original(iface)
    applied = set_mac(iface, new)
    if applied == new:
        log(f"MAC изменён: {applied}")
    else:
        log(f"ВНИМАНИЕ: драйвер вернул {applied}, ожидался {new}")


def change_hostname_menu():
    print(f"\n=== Смена hostname ===")
    print(f"Текущий hostname: {get_hostname()}")
    print("  1. Случайный")
    print("  2. Ввести вручную")
    choice = input("\nВыбор (1-2): ").strip()
    if choice == "1":
        new = gen_hostname(random.SystemRandom())
    elif choice == "2":
        new = normalize_hostname(input("Hostname: "))
        if not new:
            raise ValueError("RFC 1123: a-z, 0-9, '-', без дефиса по краям, <=63 на метку")
    else:
        log("Отменено")
        return
    apply_hostname(new)
    log(f"Hostname изменён: {new}")


def change_ip_menu(iface):
    print(f"\n=== Смена IP {iface} ===")
    print(f"Текущий IP: {get_ip(iface) or 'нет'}")
    print("  1. Статический IP")
    print("  2. DHCP (release + renew)")
    choice = input("\nВыбор (1-2): ").strip()
    if choice == "1":
        cidr = input("IP с маской (192.168.1.100/24): ").strip()
        keep = input("Сохранить прочие IPv4-адреса (secondary)? [y/N]: ").strip().lower() \
            in ("y", "yes", "д", "да")
        set_ip(iface, cidr, keep_others=keep)
        log(f"IP установлен: {cidr}" +
            (" (прочие IPv4 сохранены)" if keep else " (все прежние IPv4 удалены)"))
    elif choice == "2":
        dhcp_release_renew(iface)
        log(f"DHCP renew: IP = {get_ip(iface) or 'не получен'}")
    else:
        log("Отменено")


def main_menu():
    global _auto_restore
    for line in banner(version=VERSION):
        print(line, flush=True)
    need_root()
    _auto_restore = True
    if load_state():
        restore_from_state(interactive=True)

    while True:
        print(f"\n{MAEL_INDIGO}=== ГЛАВНОЕ МЕНЮ ==={MAEL_RESET}")
        print("  1. Смена MAC")
        print("  2. Смена hostname")
        print("  3. Смена IP")
        print("  4. Ротация MAC по интервалу")
        print("  5. Откатить всё сейчас (MAC + hostname + IP)")
        print("  6. Статус идентичности интерфейса")
        print("  0. Выход (с откатом MAC)")
        choice = input("\nВыбор: ").strip()

        if choice == "0":
            restore_session_macs()
            if _session_hostname and get_hostname() != _session_hostname:
                ans = input(f"Вернуть исходный hostname '{_session_hostname}'? [y/N]: ")
                if ans.strip().lower() in ("y", "yes", "д", "да"):
                    restore_hostname()
                else:
                    log(f"Hostname оставлен: {get_hostname()} (откат позже: --restore)")
            save_state()
            log("Выход")
            break

        if choice not in ("1", "2", "3", "4", "5", "6"):
            log("Неверный выбор")
            continue

        try:
            if choice == "2":
                change_hostname_menu()
                continue
            if choice == "5":
                restore_session_macs()
                restore_hostname()
                restore_ips()
                continue
            if choice == "6":
                iface = select_interface()
                if iface:
                    status_report(iface)
                continue
            iface = select_interface()
            if not iface:
                continue
            if choice == "1":
                change_mac_menu(iface)
            elif choice == "3":
                change_ip_menu(iface)
            elif choice == "4":
                interval = int(input("Интервал ротации (сек, >=5): ").strip())
                if interval < 5:
                    raise ValueError("интервал < 5с запрещён (MAC-шторм рвёт ассоциацию)")
                renew = input("DHCP renew после каждой смены? [y/N]: ").strip().lower() \
                    in ("y", "yes", "д", "да")
                rotate_mac_loop(iface, interval, renew)
        except (ValueError, RuntimeError) as e:
            log(f"ОШИБКА: {e}")   # не убиваем скрипт из-за опечатки


# ============================== CLI ==============================

def parse_args():
    p = argparse.ArgumentParser(
        prog="grimmac",
        description="GRIMMAC — смена MAC / hostname / IP, ротация MAC.",
        epilog="Без аргументов — интерактивное меню.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"GRIMMAC {VERSION}")
    p.add_argument("-i", "--iface", help="сетевой интерфейс")
    p.add_argument("-m", "--mac", metavar="RANDOM|XX:XX:XX:XX:XX:XX", help="сменить MAC")
    p.add_argument("-H", "--hostname", metavar="RANDOM|NAME", help="сменить hostname")
    p.add_argument("--ip", metavar="A.B.C.D/PREFIX", help="статический IPv4")
    p.add_argument("--dhcp", action="store_true", help="DHCP release + renew")
    p.add_argument("-r", "--rotate", type=int, metavar="SEC", help="ротация MAC, сек >=5")
    p.add_argument("--renew", action="store_true", help="DHCP renew при ротации")
    p.add_argument("-l", "--list", action="store_true", help="список интерфейсов")
    p.add_argument("--status", action="store_true",
                   help="полная идентичность интерфейса (MAC, IPv4, hostname, NM)")
    p.add_argument("--keep-others", action="store_true",
                   help="с --ip: не удалять прочие IPv4 (secondary)")
    p.add_argument("--restore", action="store_true", help="откат из сохранённого состояния")
    return p.parse_args()


def require_iface(name):
    if not name:
        die("нужен -i/--iface")
    if not iface_exists(name):
        die(f"интерфейс не найден: {name}")
    return name


def cli_mode(args):
    if args.list:
        for iface in list_interfaces():
            try:
                mac = read_mac(iface)
            except OSError:
                mac = "n/a"
            hw = perm_mac(iface)
            print(f"{iface:12} MAC={mac}  IP={get_ip(iface) or '-'}"
                  + (f"  HW={hw}" if hw and hw != mac else ""))
        return

    if args.status:
        iface = require_iface(args.iface)
        status_report(iface)
        return

    need_root()
    if args.restore:
        restore_from_state(interactive=False)
        return

    rng = random.SystemRandom()
    if args.rotate is not None:
        iface = require_iface(args.iface)
        if args.rotate < 5:
            die("интервал < 5с запрещён")
        rotate_mac_loop(iface, args.rotate, renew=args.renew)
        return

    done = False
    if args.mac:
        iface = require_iface(args.iface)
        if args.mac.lower() == "random":
            new = gen_mac(rng, avoid=read_mac(iface))
        else:
            new = normalize_mac(args.mac)
            if not new:
                die("неверный MAC (unicast, не нулевой, xx:xx:xx:xx:xx:xx)")
        remember_original(iface)
        applied = set_mac(iface, new)
        log(f"MAC {iface}: {applied}" + ("" if applied == new else f" (ожидался {new})"))
        done = True
    if args.ip:
        iface = require_iface(args.iface)
        set_ip(iface, args.ip, keep_others=args.keep_others)
        log(f"IP {iface}: {args.ip}" +
            (" (прочие IPv4 сохранены)" if args.keep_others else " (все прежние IPv4 удалены)"))
        done = True
    if args.dhcp:
        iface = require_iface(args.iface)
        dhcp_release_renew(iface)
        log(f"DHCP {iface}: {get_ip(iface) or 'не получен'}")
        done = True
    if args.hostname:
        if args.hostname.lower() == "random":
            name = gen_hostname(rng)
        else:
            name = normalize_hostname(args.hostname)
            if not name:
                die("неверный hostname (RFC 1123)")
        apply_hostname(name)
        log(f"Hostname: {name}")
        done = True

    if not done:
        die("нет действия: -m / -H / --ip / --dhcp / -r (или без аргументов — меню)")
    # CLI-режим: изменения сохраняются; IP-откат (DHCP renew) — через --restore
    if _session_ips:
        log(f"Затронуты IP-интерфейсы: {', '.join(sorted(_session_ips))} "
            f"(откат IP: grimmac.py --restore)")
    log("Готово. Откат: grimmac.py --restore")


def main():
    args = parse_args()
    menu = not any((args.list, args.restore, args.status, args.mac, args.hostname,
                    args.ip, args.dhcp, args.rotate is not None))
    if menu:
        main_menu()
    else:
        cli_mode(args)


def _cleanup():
    # Страховка для интерактивного режима: Ctrl+C / исключение / SIGTERM.
    # В CLI-режиме изменения должны пережить выход — откат только по --restore.
    if _auto_restore:
        restore_session_macs()


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
    # SIGTERM по умолчанию убивает без atexit — превращаем в SystemExit.
    signal.signal(signal.SIGTERM, lambda s, f: sys.exit(128 + s))
    atexit.register(_cleanup)
    try:
        main()
    except KeyboardInterrupt:
        print("\n[ОСТАНОВКА] Ctrl+C — откат через atexit...")
        sys.exit(130)
    except (ValueError, RuntimeError) as e:
        die(str(e))
