#!/usr/bin/env python3
"""GRIMMAC v1.5 — смена MAC / hostname / IP + ротация MAC.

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

from __future__ import annotations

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
from dataclasses import dataclass, field
from typing import Optional

# ============================== Константы ==============================

VERSION = "1.5"
STATE_DIR = "/run/grimmac"
STATE_FILE = os.path.join(STATE_DIR, "session.json")

IFACE_SAFE = re.compile(r"^[A-Za-z0-9._-]{1,15}$")
MAC_RE = re.compile(r"^(?:[0-9a-f]{2}:){5}[0-9a-f]{2}$")
HOSTNAME_LABEL_RE = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")

ROTATE_MIN_INTERVAL = 5
SET_MAC_RETRIES = 3
SET_MAC_BASE_DELAY = 0.4
SET_MAC_DELAY_STEP = 0.2
ROTATE_FAIL_LIMIT = 5

ADJECTIVES = [
    "quiet", "amber", "rusty", "hollow", "pale", "iron", "swift", "grey",
    "distant", "cold", "rough", "violet", "sparse", "north", "urban",
]
NOUNS = [
    "harbor", "lantern", "cedar", "thicket", "meridian", "cobalt",
    "quarry", "tundra", "atrium", "pegasus", "anvil", "basalt",
]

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

_FONT: dict[str, list[str]] = {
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

# ============================== Цвета (Maelstrom palette) ==============================

_USE_COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")

if _USE_COLOR:
    C_RED = "\033[38;2;255;26;26m"
    C_INDIGO = "\033[38;2;106;90;255m"
    C_TEXT = "\033[38;2;232;224;224m"
    C_GREEN = "\033[38;2;80;220;100m"
    C_YELLOW = "\033[38;2;240;200;60m"
    C_RESET = "\033[0m"
else:
    C_RED = C_INDIGO = C_TEXT = C_GREEN = C_YELLOW = C_RESET = ""


# ============================== Banner rendering ==============================

def _block_text(text: str) -> list[str]:
    """Рендер текста в блочный шрифт (5 строк)."""
    rows = [""] * 5
    for i, ch in enumerate(text.upper()):
        glyph = _FONT.get(ch, _FONT[" "])
        pad = "  " if i else ""
        for r in range(5):
            rows[r] += pad + glyph[r]
    return rows


def _center(text: str, width: float) -> int:
    return max(0, int(round(width / 2.0 - len(text) / 2.0)))


def render_banner(version: str | None = None, extra: str | None = None,
                  title: str = "GRIMMAC") -> list[str]:
    """Полный баннер с логотипом, заголовком и подписью."""
    block_rows = _block_text(title)
    W = max(
        max(len(line) for line in _LOGO),
        max(len(row) for row in block_rows),
        50,
    )
    center = W / 2.0
    logo_w = max(len(line) for line in _LOGO)
    out: list[str] = []

    # Splash
    splash = "▓▒░ MAELSTROM ░▒▓"
    out.append(f"{C_RED}{' ' * _center(splash, W)}{splash}{' ' * W}{C_RESET}")

    # Logo
    for row in _LOGO:
        left = max(0, int(round(center - logo_w / 2.0)))
        out.append(f"{C_INDIGO}{' ' * left + row.ljust(logo_w)}{' ' * W}{C_RESET}")

    # Title
    for row in block_rows:
        left = _center(row, W)
        out.append(f"{C_RED}{' ' * left}{row}{' ' * W}{C_RESET}")

    # Subtitle
    parts = [x for x in (version, extra) if x]
    if parts:
        out.append(f"{C_TEXT}{'=' * W}{C_RESET}")
        subline = "  |  ".join(parts)
        sleft = _center(subline, W)
        out.append(f"{C_TEXT}{' ' * sleft}{subline}{' ' * W}{C_RESET}")

    return out


# ============================== Session State ==============================

@dataclass
class SessionState:
    """Состояние текущей сессии (исходные значения для отката)."""

    original_macs: dict[str, str] = field(default_factory=dict)
    modified_ips: set[str] = field(default_factory=set)
    original_hostname: Optional[str] = None
    auto_restore: bool = False

    def save(self) -> None:
        """Атомарная запись состояния в /run (tmpfs)."""
        try:
            if not self.original_macs and not self.original_hostname and not self.modified_ips:
                self.clear_file()
                return
            os.makedirs(STATE_DIR, exist_ok=True)
            tmp = STATE_FILE + ".tmp"
            data = {
                "macs": self.original_macs,
                "hostname": self.original_hostname,
                "ips": sorted(self.modified_ips),
            }
            with open(tmp, "w") as f:
                json.dump(data, f)
            os.replace(tmp, STATE_FILE)
        except OSError as e:
            log_warn(f"состояние не сохранено: {e}")

    @classmethod
    def load(cls) -> Optional[dict]:
        """Загрузить состояние из файла (если есть)."""
        try:
            with open(STATE_FILE) as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError):
            return None

    def adopt(self, data: dict) -> None:
        """Перенести данные из прошлой сессии в текущую."""
        for iface, mac in (data.get("macs") or {}).items():
            self.original_macs.setdefault(iface, mac)
        for iface in (data.get("ips") or []):
            self.modified_ips.add(iface)
        if data.get("hostname") and self.original_hostname is None:
            self.original_hostname = data["hostname"]

    @staticmethod
    def clear_file() -> None:
        try:
            os.remove(STATE_FILE)
        except FileNotFoundError:
            pass
        except OSError as e:
            log_warn(f"не удалён {STATE_FILE}: {e}")


# Глобальное состояние сессии
_session = SessionState()


# ============================== Утилиты вывода ==============================

def log(msg: str) -> None:
    ts = time.strftime("%H:%M:%S")
    print(f"{C_INDIGO}[{ts}]{C_RESET} {msg}", flush=True)


def log_ok(msg: str) -> None:
    ts = time.strftime("%H:%M:%S")
    print(f"{C_GREEN}[{ts} ✓]{C_RESET} {msg}", flush=True)


def log_warn(msg: str) -> None:
    ts = time.strftime("%H:%M:%S")
    print(f"{C_YELLOW}[{ts} ⚠]{C_RESET} {msg}", flush=True)


def die(msg: str, code: int = 1) -> None:
    print(f"{C_RED}[ОШИБКА]{C_RESET} {msg}", file=sys.stderr, flush=True)
    sys.exit(code)


def need_root() -> None:
    if os.geteuid() != 0:
        die("требуются права root (запустите через sudo)")


# ============================== Subprocess ==============================

def run(cmd: list[str], *, check: bool = True, timeout: int = 30) -> Optional[subprocess.CompletedProcess]:
    """Выполнить команду с обработкой ошибок и таймаутом."""
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        if check:
            raise RuntimeError(f"таймаут {timeout}с: {' '.join(cmd)}")
        return None
    if check and result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or "без вывода"
        raise RuntimeError(f"{' '.join(cmd)} → код {result.returncode}: {detail}")
    return result


# ============================== sysfs / сеть ==============================

def _sysfs_read(iface: str, attr: str) -> str:
    path = f"/sys/class/net/{iface}/{attr}"
    with open(path) as f:
        return f.read().strip()


def read_mac(iface: str) -> str:
    """Текущий MAC-адрес интерфейса."""
    return _sysfs_read(iface, "address").lower()


def perm_mac(iface: str) -> Optional[str]:
    """Аппаратный (burned-in) MAC, если доступен."""
    try:
        return _sysfs_read(iface, "perm_address").lower()
    except OSError:
        return None


def iface_is_up(iface: str) -> bool:
    """Административное состояние (IFF_UP flag)."""
    try:
        return bool(int(_sysfs_read(iface, "flags"), 16) & 0x1)
    except (OSError, ValueError):
        return True


def iface_exists(iface: str) -> bool:
    """Существует ли интерфейс в системе."""
    return bool(IFACE_SAFE.match(iface)) and os.path.isdir(f"/sys/class/net/{iface}")


def get_hostname() -> str:
    return socket.gethostname()


def get_ip(iface: str) -> Optional[str]:
    """Первый IPv4-адрес интерфейса."""
    result = run(["ip", "-j", "-4", "addr", "show", "dev", iface], check=False)
    if result and result.returncode == 0 and result.stdout.strip():
        try:
            for entry in json.loads(result.stdout):
                for addr_info in entry.get("addr_info", []):
                    if addr_info.get("family") == "inet" and addr_info.get("local"):
                        return addr_info["local"]
        except json.JSONDecodeError:
            pass
    # Фолбэк: текстовый парсинг
    result = run(["ip", "-4", "-o", "addr", "show", "dev", iface], check=False)
    if result and result.returncode == 0:
        for line in result.stdout.splitlines():
            parts = line.split()
            if "inet" in parts:
                idx = parts.index("inet")
                if idx + 1 < len(parts):
                    return parts[idx + 1].split("/")[0]
    return None


@dataclass
class AddrInfo:
    """Информация об IPv4-адресе."""
    address: str  # addr/prefix
    kind: str     # "global" | "secondary"


def get_ipv4_list(iface: str) -> list[AddrInfo]:
    """Все IPv4-адреса интерфейса с типом (global/secondary)."""
    result = run(["ip", "-j", "-4", "addr", "show", "dev", iface], check=False)
    addresses: list[AddrInfo] = []
    if result and result.returncode == 0 and result.stdout.strip():
        try:
            for entry in json.loads(result.stdout):
                for addr_info in entry.get("addr_info", []):
                    if addr_info.get("family") == "inet" and addr_info.get("local"):
                        kind = "secondary" if addr_info.get("secondary") else "global"
                        prefix = addr_info.get("prefixlen", 0)
                        addresses.append(AddrInfo(
                            address=f"{addr_info['local']}/{prefix}",
                            kind=kind,
                        ))
        except json.JSONDecodeError:
            pass
    return addresses


def list_interfaces() -> list[str]:
    """Список сетевых интерфейсов (wireless в приоритете)."""
    try:
        names = sorted(os.listdir("/sys/class/net"))
    except OSError:
        return []
    all_ifaces = [n for n in names if n != "lo" and IFACE_SAFE.match(n)]
    wireless = [
        n for n in all_ifaces
        if os.path.exists(f"/sys/class/net/{n}/wireless")
        or os.path.exists(f"/sys/class/net/{n}/phy80211")
    ]
    return wireless or all_ifaces


# ============================== NetworkManager ==============================

def nm_running() -> bool:
    """NetworkManager запущен и отвечает?"""
    if not shutil.which("nmcli"):
        return False
    result = run(["nmcli", "-t", "-f", "RUNNING", "general"], check=False, timeout=5)
    return bool(result and result.returncode == 0 and result.stdout.strip() == "running")


def nm_states() -> dict[str, str]:
    """Состояния устройств по данным NM: {iface: state}."""
    if not nm_running():
        return {}
    result = run(["nmcli", "-t", "-f", "DEVICE,STATE", "device", "status"],
                 check=False, timeout=5)
    states: dict[str, str] = {}
    if result and result.returncode == 0:
        for line in result.stdout.splitlines():
            dev, _, state = line.partition(":")
            states[dev] = state
    return states


def nm_managed(iface: str) -> bool:
    """Управляется ли интерфейс через NetworkManager."""
    return nm_states().get(iface, "unmanaged") not in ("unmanaged", "unavailable")


# ============================== Валидация и генерация ==============================

def normalize_mac(mac: str) -> Optional[str]:
    """Валидировать и нормализовать MAC. None если невалиден."""
    mac = mac.strip().lower()
    if not MAC_RE.match(mac):
        return None
    first_byte = int(mac[:2], 16)
    if first_byte & 0x01:  # multicast/broadcast
        return None
    if mac == "00:00:00:00:00:00":
        return None
    return mac


def gen_mac(rng: random.SystemRandom, avoid: str | None = None) -> str:
    """Случайный unicast + locally administered MAC."""
    while True:
        b0 = (rng.randrange(256) & 0xFE) | 0x02
        octets = [b0] + [rng.randrange(256) for _ in range(5)]
        mac = ":".join(f"{o:02x}" for o in octets)
        if mac != avoid:
            return mac


def normalize_hostname(name: str) -> Optional[str]:
    """Валидировать hostname по RFC 1123."""
    name = name.strip().lower()
    if not name or len(name) > 253:
        return None
    for label in name.split("."):
        if not HOSTNAME_LABEL_RE.fullmatch(label):
            return None
    return name


def gen_hostname(rng: random.SystemRandom) -> str:
    """Случайный hostname вида adj-noun[-NN]."""
    name = f"{rng.choice(ADJECTIVES)}-{rng.choice(NOUNS)}"
    if rng.random() < 0.5:
        name += f"-{rng.randrange(10, 99)}"
    return name


# ============================== Применение изменений ==============================

def set_mac(iface: str, mac: str) -> str:
    """Установить MAC-адрес с повторными попытками.

    Возвращает фактический MAC после применения.
    """
    mac = mac.lower()
    was_up = iface_is_up(iface)
    current = read_mac(iface)

    for attempt in range(SET_MAC_RETRIES):
        if current == mac:
            return current
        try:
            if was_up or attempt:
                run(["ip", "link", "set", iface, "down"], check=False)
            run(["ip", "link", "set", iface, "address", mac])
        except RuntimeError:
            pass
        finally:
            if was_up:
                run(["ip", "link", "set", iface, "up"], check=False)

        time.sleep(SET_MAC_BASE_DELAY + SET_MAC_DELAY_STEP * attempt)
        current = read_mac(iface)

    return current


def apply_hostname(name: str) -> None:
    """Установить hostname и запомнить исходный для отката."""
    if _session.original_hostname is None:
        _session.original_hostname = get_hostname()
    run(["hostnamectl", "set-hostname", name])
    _session.save()


def set_ip(iface: str, cidr: str, *, keep_others: bool = False) -> None:
    """Установить статический IPv4-адрес.

    keep_others=True: удалить только global-адреса, secondary сохранить.
    keep_others=False: flush всех IPv4.
    """
    try:
        addr = ipaddress.ip_interface(cidr)
    except ValueError:
        raise ValueError(f"неверный адрес: {cidr}")
    if addr.version != 4:
        raise ValueError("поддерживается только IPv4")

    if keep_others:
        removed = 0
        for info in get_ipv4_list(iface):
            if info.kind == "global":
                run(["ip", "addr", "del", info.address, "dev", iface], check=False)
                removed += 1
        log(f"удалено global IPv4: {removed} (secondary сохранены)")
    else:
        run(["ip", "-4", "addr", "flush", "dev", iface])

    run(["ip", "addr", "add", str(addr), "dev", iface])
    _session.modified_ips.add(iface)
    _session.save()


def dhcp_release_renew(iface: str) -> None:
    """DHCP renew: NM → nmcli; иначе dhcpcd/dhclient."""
    if nm_managed(iface):
        log("DHCP через NetworkManager (disconnect → connect)")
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
        log_warn("нет dhcpcd/dhclient, NM не управляет — renew невозможен")


# ============================== Статус ==============================

def status_report(iface: str) -> None:
    """Полная информация об идентичности интерфейса."""
    print(f"\n{C_INDIGO}═══ {iface} ═══{C_RESET}")
    try:
        mac = read_mac(iface)
        print(f"  MAC:      {mac}")
        hw = perm_mac(iface)
        if hw:
            suffix = "" if hw == mac else f"  {C_YELLOW}(отличается — смена MAC активна){C_RESET}"
            print(f"  HW MAC:   {hw}{suffix}")
    except OSError as e:
        print(f"  MAC:      н/д ({e})")

    addrs = get_ipv4_list(iface)
    if addrs:
        for info in addrs:
            tag = "" if info.kind == "global" else f"  {C_TEXT}[добавлен вручную]{C_RESET}"
            print(f"  IPv4:     {info.address}{tag}")
    else:
        print("  IPv4:     нет")

    print(f"  hostname: {get_hostname()}")

    states = nm_states()
    nm_state = states.get(iface)
    if nm_state not in (None, "unmanaged", "unavailable"):
        print(f"  NM:       управляется ({nm_state})")
    else:
        print("  NM:       не управляется")


# ============================== Откат ==============================

def restore_macs() -> None:
    """Откатить все MAC-адреса к исходным."""
    for iface, original_mac in list(_session.original_macs.items()):
        try:
            current = read_mac(iface)
        except OSError:
            log_warn(f"{iface}: интерфейс исчез — откат невозможен")
            _session.original_macs.pop(iface, None)
            continue

        if current == original_mac:
            log(f"{iface}: MAC уже исходный ({original_mac})")
            _session.original_macs.pop(iface, None)
            continue

        applied = set_mac(iface, original_mac)
        if applied == original_mac:
            log_ok(f"{iface}: откат MAC {current} → {applied}")
        else:
            log_warn(f"{iface}: откат не удался — выполните вручную:")
            log_warn(f"  ip link set {iface} down && ip link set {iface} address {original_mac} && ip link set {iface} up")
        _session.original_macs.pop(iface, None)

    _session.save()


def restore_hostname() -> None:
    """Вернуть исходный hostname."""
    if _session.original_hostname and get_hostname() != _session.original_hostname:
        try:
            run(["hostnamectl", "set-hostname", _session.original_hostname])
            log_ok(f"hostname возвращён: {_session.original_hostname}")
        except RuntimeError as e:
            log_warn(f"откат hostname: {e}")
    _session.original_hostname = None
    _session.save()


def restore_ips() -> None:
    """Откат IP: DHCP renew на затронутых интерфейсах."""
    if not _session.modified_ips:
        return
    for iface in sorted(_session.modified_ips):
        log(f"DHCP renew {iface} (откат IP)")
        dhcp_release_renew(iface)
        ip = get_ip(iface) or "не получен"
        log_ok(f"{iface}: IP = {ip}")
    _session.modified_ips.clear()
    _session.save()


def restore_all() -> None:
    """Полный откат: MAC + hostname + IP."""
    restore_macs()
    restore_hostname()
    restore_ips()


def restore_from_saved(*, interactive: bool = True) -> None:
    """Откат из сохранённого состояния (после аварийного завершения или --restore)."""
    data = _session.load()
    if not data or not (data.get("macs") or data.get("hostname") or data.get("ips")):
        log("сохранённого состояния нет — откатывать нечего")
        _session.clear_file()
        return

    macs = data.get("macs") or {}
    hostname = data.get("hostname")
    ips = data.get("ips") or []

    print(f"\n{C_YELLOW}Найдено состояние прошлой сессии:{C_RESET}")
    for iface, mac in macs.items():
        print(f"  {iface}: исходный MAC {mac}")
    if hostname:
        print(f"  hostname: {hostname}")
    for iface in ips:
        print(f"  {iface}: IP (откат = DHCP renew)")

    if interactive:
        answer = input("Восстановить? [Y/n]: ").strip().lower()
        if answer not in ("", "y", "yes", "д", "да"):
            log("откат пропущен, состояние удалено")
            _session.clear_file()
            return

    _session.adopt(data)

    # Откат MAC
    for iface, mac in macs.items():
        if not iface_exists(iface):
            log_warn(f"{iface}: интерфейс не найден — пропуск")
            continue
        try:
            applied = set_mac(iface, mac)
            status = "OK" if applied == mac else "НЕ УДАЛОСЬ"
            log(f"{iface}: {status} (MAC = {applied})")
        except RuntimeError as e:
            log_warn(f"{iface}: {e}")

    # Откат hostname
    if hostname:
        try:
            run(["hostnamectl", "set-hostname", hostname])
            log_ok(f"hostname восстановлен: {hostname}")
        except RuntimeError as e:
            log_warn(f"hostname: {e}")

    # Откат IP
    for iface in ips:
        if iface_exists(iface):
            log(f"DHCP renew {iface}")
            dhcp_release_renew(iface)
            log_ok(f"{iface}: IP = {get_ip(iface) or 'не получен'}")

    _session.clear_file()


def remember_original(iface: str) -> None:
    """Запомнить исходный MAC интерфейса (если ещё не запомнен)."""
    if iface not in _session.original_macs:
        _session.original_macs[iface] = read_mac(iface)
        _session.save()


# ============================== Ротация ==============================

def rotate_mac_loop(iface: str, interval: int, *, renew: bool = False) -> None:
    """Циклическая смена MAC с заданным интервалом."""
    remember_original(iface)
    original = read_mac(iface)
    was_managed = nm_managed(iface)

    print(f"\n{C_INDIGO}═══ Ротация MAC {iface}: каждые {interval}с ═══{C_RESET}")
    log(f"исходный MAC: {original}")
    log("Ctrl+C — остановка + откат")

    if was_managed:
        log("NM: временно managed=no (иначе NM перетрёт MAC)")
        run(["nmcli", "device", "set", iface, "managed", "no"], check=False)

    # Сохраняем и восстанавливаем обработчики сигналов
    old_handlers = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
    stop_flag = False

    def _signal_handler(signum: int, _frame) -> None:
        nonlocal stop_flag
        stop_flag = True
        log(f"{signal.Signals(signum).name}: останавливаюсь")

    for sig in old_handlers:
        signal.signal(sig, _signal_handler)

    rng = random.SystemRandom()
    success_count = 0
    fail_streak = 0

    try:
        while not stop_flag:
            new_mac = gen_mac(rng, avoid=original)
            applied = set_mac(iface, new_mac)

            if applied == new_mac:
                success_count += 1
                fail_streak = 0
                log(f"#{success_count}: MAC = {applied}")
            else:
                fail_streak += 1
                log_warn(f"драйвер вернул {applied}, ожидался {new_mac} ({fail_streak}/{ROTATE_FAIL_LIMIT})")
                if fail_streak >= ROTATE_FAIL_LIMIT:
                    log(f"{ROTATE_FAIL_LIMIT} неудач подряд — остановка")
                    break

            if renew and not stop_flag:
                dhcp_release_renew(iface)

            # Дробный сон с возможностью прерывания
            _interruptible_sleep(interval, lambda: stop_flag)

    finally:
        # Восстановить обработчики
        for sig, handler in old_handlers.items():
            signal.signal(sig, handler)
        # Откат
        set_mac(iface, original)
        if was_managed:
            run(["nmcli", "device", "set", iface, "managed", "yes"], check=False)
        log_ok(f"откат: MAC = {read_mac(iface)}; успешных ротаций: {success_count}")


def _interruptible_sleep(seconds: float, stop_check: callable) -> None:
    """Сон с возможностью прерывания через stop_check()."""
    steps = int(seconds * 10)
    for _ in range(steps):
        if stop_check():
            break
        time.sleep(0.1)


# ============================== Интерактивное меню ==============================

def _input_choice(prompt: str, valid: set[str]) -> Optional[str]:
    """Запрос выбора с валидацией. None если пустой ввод."""
    while True:
        raw = input(prompt).strip()
        if not raw:
            return None
        if raw in valid:
            return raw
        print(f"  допустимые значения: {', '.join(sorted(valid))}")


def _input_yes_no(prompt: str, default: bool = False) -> bool:
    """Да/Нет вопрос."""
    suffix = "[Y/n]" if default else "[y/N]"
    raw = input(f"{prompt} {suffix}: ").strip().lower()
    if not raw:
        return default
    return raw in ("y", "yes", "д", "да")


def select_interface() -> Optional[str]:
    """Выбор интерфейса из списка. None = отмена."""
    ifaces = list_interfaces()
    if not ifaces:
        die("сетевые интерфейсы не найдены")

    states = nm_states()
    print(f"\n{C_INDIGO}Доступные интерфейсы:{C_RESET}")
    for i, iface in enumerate(ifaces, 1):
        try:
            mac = read_mac(iface)
        except OSError:
            mac = "n/a"
        ip = get_ip(iface) or "нет IP"
        tag = f" {C_GREEN}[NM]{C_RESET}" if states.get(iface) not in (None, "unmanaged", "unavailable") else ""
        print(f"  {i}. {iface:<12} MAC={mac}  IP={ip}{tag}")
    print("  0. Назад")

    while True:
        raw = input("\n  номер: ").strip()
        if raw == "0":
            return None
        try:
            n = int(raw)
            if 1 <= n <= len(ifaces):
                return ifaces[n - 1]
        except ValueError:
            pass
        print(f"  введите число 0–{len(ifaces)}")


def menu_change_mac(iface: str) -> None:
    """Меню смены MAC-адреса."""
    print(f"\n{C_INDIGO}═══ Смена MAC: {iface} ═══{C_RESET}")
    print(f"  текущий MAC: {read_mac(iface)}")
    if nm_managed(iface):
        log_warn("NM управляет интерфейсом — при reconnect MAC может сброситься")

    print("  1. Случайный (unicast, locally administered)")
    print("  2. Ввести вручную")

    choice = _input_choice("  выбор: ", {"1", "2"})
    if not choice:
        log("отменено")
        return

    rng = random.SystemRandom()
    if choice == "1":
        new_mac = gen_mac(rng, avoid=read_mac(iface))
    else:
        raw_mac = input("  MAC (xx:xx:xx:xx:xx:xx): ")
        new_mac = normalize_mac(raw_mac)
        if not new_mac:
            log_warn("невалидный MAC (unicast, не нулевой, формат xx:xx:xx:xx:xx:xx)")
            return
        if not int(new_mac[:2], 16) & 0x02:
            log("замечание: OUI вендора (бит locally administered не установлен)")

    remember_original(iface)
    applied = set_mac(iface, new_mac)
    if applied == new_mac:
        log_ok(f"MAC изменён: {applied}")
    else:
        log_warn(f"драйвер вернул {applied}, ожидался {new_mac}")


def menu_change_hostname() -> None:
    """Меню смены hostname."""
    print(f"\n{C_INDIGO}═══ Смена hostname ═══{C_RESET}")
    print(f"  текущий: {get_hostname()}")
    print("  1. Случайный")
    print("  2. Ввести вручную")

    choice = _input_choice("  выбор: ", {"1", "2"})
    if not choice:
        log("отменено")
        return

    if choice == "1":
        new_name = gen_hostname(random.SystemRandom())
    else:
        raw = input("  hostname: ")
        new_name = normalize_hostname(raw)
        if not new_name:
            log_warn("невалидный hostname (RFC 1123: a-z, 0-9, '-', <=63 на метку)")
            return

    apply_hostname(new_name)
    log_ok(f"hostname: {new_name}")


def menu_change_ip(iface: str) -> None:
    """Меню смены IP-адреса."""
    print(f"\n{C_INDIGO}═══ Смена IP: {iface} ═══{C_RESET}")
    print(f"  текущий IP: {get_ip(iface) or 'нет'}")
    print("  1. Статический IP")
    print("  2. DHCP (release + renew)")

    choice = _input_choice("  выбор: ", {"1", "2"})
    if not choice:
        log("отменено")
        return

    if choice == "1":
        cidr = input("  IP/маска (192.168.1.100/24): ").strip()
        keep = _input_yes_no("  сохранить прочие IPv4 (secondary)?", default=False)
        try:
            set_ip(iface, cidr, keep_others=keep)
            suffix = " (secondary сохранены)" if keep else " (все прежние IPv4 удалены)"
            log_ok(f"IP установлен: {cidr}{suffix}")
        except ValueError as e:
            log_warn(str(e))
    else:
        dhcp_release_renew(iface)
        ip = get_ip(iface) or "не получен"
        log_ok(f"DHCP renew: IP = {ip}")


def menu_rotate(iface: str) -> None:
    """Меню ротации MAC."""
    try:
        raw = input("  интервал (сек, >=5): ").strip()
        interval = int(raw)
        if interval < ROTATE_MIN_INTERVAL:
            raise ValueError(f"минимальный интервал: {ROTATE_MIN_INTERVAL}с")
    except ValueError as e:
        log_warn(str(e))
        return

    renew = _input_yes_no("  DHCP renew после каждой смены?", default=False)
    rotate_mac_loop(iface, interval, renew=renew)


def main_menu() -> None:
    """Главное интерактивное меню."""
    for line in render_banner(version=f"v{VERSION}"):
        print(line, flush=True)

    need_root()
    _session.auto_restore = True

    if _session.load():
        restore_from_saved(interactive=True)

    actions = {
        "1": ("Смена MAC", lambda: _with_iface(menu_change_mac)),
        "2": ("Смена hostname", menu_change_hostname),
        "3": ("Смена IP", lambda: _with_iface(menu_change_ip)),
        "4": ("Ротация MAC", lambda: _with_iface(menu_rotate)),
        "5": ("Откатить всё", _do_full_restore),
        "6": ("Статус интерфейса", lambda: _with_iface(status_report)),
    }

    while True:
        print(f"\n{C_INDIGO}═══ ГЛАВНОЕ МЕНЮ ═══{C_RESET}")
        for key, (label, _) in actions.items():
            print(f"  {key}. {label}")
        print("  0. Выход (с откатом MAC)")

        choice = input("\n  выбор: ").strip()

        if choice == "0":
            _handle_exit()
            break

        if choice in actions:
            try:
                _, action = actions[choice]
                action()
            except (ValueError, RuntimeError) as e:
                log_warn(f"{e}")
        else:
            log("неверный выбор")


def _with_iface(action: callable) -> None:
    """Выполнить действие после выбора интерфейса."""
    iface = select_interface()
    if iface:
        action(iface)


def _do_full_restore() -> None:
    restore_all()


def _handle_exit() -> None:
    """Обработка выхода из интерактивного меню."""
    restore_macs()

    if _session.original_hostname and get_hostname() != _session.original_hostname:
        if _input_yes_no(f"вернуть hostname '{_session.original_hostname}'?", default=False):
            restore_hostname()
        else:
            log(f"hostname оставлен: {get_hostname()} (откат: grimmac.py --restore)")

    _session.save()
    log("выход")


# ============================== CLI ==============================

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="grimmac",
        description="GRIMMAC — смена MAC / hostname / IP, ротация MAC.",
        epilog="Без аргументов — интерактивное меню.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"GRIMMAC {VERSION}")
    parser.add_argument("-i", "--iface", metavar="IFACE", help="сетевой интерфейс")
    parser.add_argument("-m", "--mac", metavar="MAC", help="сменить MAC (random или xx:xx:xx:xx:xx:xx)")
    parser.add_argument("-H", "--hostname", metavar="NAME", help="сменить hostname (random или имя)")
    parser.add_argument("--ip", metavar="CIDR", help="статический IPv4 (A.B.C.D/prefix)")
    parser.add_argument("--dhcp", action="store_true", help="DHCP release + renew")
    parser.add_argument("-r", "--rotate", type=int, metavar="SEC",
                        help=f"ротация MAC, интервал >= {ROTATE_MIN_INTERVAL}с")
    parser.add_argument("--renew", action="store_true", help="DHCP renew при ротации")
    parser.add_argument("-l", "--list", action="store_true", help="список интерфейсов")
    parser.add_argument("--status", action="store_true",
                        help="полная идентичность интерфейса")
    parser.add_argument("--keep-others", action="store_true",
                        help="с --ip: сохранить прочие IPv4 (secondary)")
    parser.add_argument("--restore", action="store_true",
                        help="откат из сохранённого состояния")
    return parser


def require_iface(name: Optional[str]) -> str:
    if not name:
        die("укажите интерфейс: -i/--iface")
    if not iface_exists(name):
        die(f"интерфейс не найден: {name}")
    return name


def cli_list() -> None:
    """Вывести список интерфейсов."""
    for iface in list_interfaces():
        try:
            mac = read_mac(iface)
        except OSError:
            mac = "n/a"
        hw = perm_mac(iface)
        ip = get_ip(iface) or "-"
        hw_suffix = f"  HW={hw}" if hw and hw != mac else ""
        print(f"{iface:<12} MAC={mac}  IP={ip}{hw_suffix}")


def cli_mode(args: argparse.Namespace) -> None:
    """Неинтерактивный режим."""
    # Информационные команды (не требуют root)
    if args.list:
        cli_list()
        return
    if args.status:
        iface = require_iface(args.iface)
        status_report(iface)
        return

    need_root()

    if args.restore:
        restore_from_saved(interactive=False)
        return

    rng = random.SystemRandom()
    performed_action = False

    # Ротация
    if args.rotate is not None:
        iface = require_iface(args.iface)
        if args.rotate < ROTATE_MIN_INTERVAL:
            die(f"интервал < {ROTATE_MIN_INTERVAL}с запрещён")
        rotate_mac_loop(iface, args.rotate, renew=args.renew)
        return

    # MAC
    if args.mac:
        iface = require_iface(args.iface)
        if args.mac.lower() == "random":
            new_mac = gen_mac(rng, avoid=read_mac(iface))
        else:
            new_mac = normalize_mac(args.mac)
            if not new_mac:
                die("неверный MAC (unicast, не нулевой, xx:xx:xx:xx:xx:xx)")
        remember_original(iface)
        applied = set_mac(iface, new_mac)
        suffix = "" if applied == new_mac else f" (ожидался {new_mac})"
        log_ok(f"MAC {iface}: {applied}{suffix}")
        performed_action = True

    # IP
    if args.ip:
        iface = require_iface(args.iface)
        try:
            set_ip(iface, args.ip, keep_others=args.keep_others)
            suffix = " (secondary сохранены)" if args.keep_others else " (все прежние IPv4 удалены)"
            log_ok(f"IP {iface}: {args.ip}{suffix}")
        except ValueError as e:
            die(str(e))
        performed_action = True

    # DHCP
    if args.dhcp:
        iface = require_iface(args.iface)
        dhcp_release_renew(iface)
        ip = get_ip(iface) or "не получен"
        log_ok(f"DHCP {iface}: {ip}")
        performed_action = True

    # Hostname
    if args.hostname:
        if args.hostname.lower() == "random":
            name = gen_hostname(rng)
        else:
            name = normalize_hostname(args.hostname)
            if not name:
                die("неверный hostname (RFC 1123)")
        apply_hostname(name)
        log_ok(f"hostname: {name}")
        performed_action = True

    if not performed_action:
        die("нет действия. Используйте: -m / -H / --ip / --dhcp / -r (или без аргументов — меню)")

    # Подсказка по откату
    if _session.modified_ips:
        ifaces_str = ", ".join(sorted(_session.modified_ips))
        log(f"IP-интерфейсы: {ifaces_str} (откат: grimmac.py --restore)")
    log("готово. Откат: grimmac.py --restore")


# ============================== Entry point ==============================

def _cleanup() -> None:
    """Atexit: откат MAC в интерактивном режиме."""
    if _session.auto_restore:
        restore_macs()


def main() -> None:
    args = build_parser().parse_args()

    is_menu = not any((
        args.list, args.restore, args.status,
        args.mac, args.hostname, args.ip, args.dhcp,
        args.rotate is not None,
    ))

    if is_menu:
        main_menu()
    else:
        cli_mode(args)


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
    signal.signal(signal.SIGTERM, lambda s, f: sys.exit(128 + s))
    atexit.register(_cleanup)
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n{C_YELLOW}[ОСТАНОВКА]{C_RESET} Ctrl+C — откат через atexit...")
        sys.exit(130)
    except (ValueError, RuntimeError) as e:
        die(str(e))
