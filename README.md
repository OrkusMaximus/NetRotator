# NetRotator / GRIMMAC (Русский)

**GRIMMAC** - самодостаточный инструмент смены сетевых идентичностей на Linux:
MAC-адрес, hostname и IPv4, плюс периодическая ротация MAC по интервалу.
Один файл `GRIMMAC.py`, только стандартная библиотека Python 3, без зависимостей.

## Возможности

- **Смена MAC** - случайный (unicast, locally administered) или вручную.
  down -> address -> up с 3 попытками и верификацией через sysfs (обход дефекта
  возврата MAC драйверами семейства rtw88/rtl88).
- **Смена hostname** - случайный (RFC 1123) или вручную, через `hostnamectl`.
- **Смена IP** - статический IPv4 или DHCP release+renew.
  По умолчанию flush всех IPv4 интерфейса; флаг `--keep-others` сохраняет
  secondary-адреса (добавленные вручную `ip addr add`).
- **Ротация MAC по таймеру** - интервал >= 5 с (защита от MAC-шторма, рвущего
  ассоциацию), опциональный DHCP renew после каждой смены, автооткат исходного
  MAC при остановке (Ctrl+C / SIGTERM / 5 неудач подряд).
- **Откат** - состояние сессии в `/run/grimmac/session.json` (tmpfs: переживает
  `kill -9`, не переживает ребут). При запуске меню предлагает аварийный откат;
  в CLI-режиме - `--restore` (MAC и hostname из состояния, IP - через DHCP renew).
- **Статус** - полная идентичность интерфейса: MAC (+ аппаратный, если отличается),
  все IPv4 с пометкой secondary, hostname, состояние NetworkManager.

## Требования

- Linux, Python 3.8+
- root (для смены идентичности; `--list` и `--status` работают без root)
- `ip` (iproute2); для DHCP - NetworkManager, dhcpcd или dhclient (автовыбор)
- С NetworkManager учтено: при ротации интерфейс временно переводится в
  `managed=no`, иначе NM перетирает MAC; после - восстановление.

## Установка

```bash
git clone https://github.com/OrkusMaximus/NetRotator.git
cd NetRotator
chmod +x GRIMMAC.py
# опционально:
sudo install -m 755 GRIMMAC.py /usr/local/bin/grimmac
```

## Использование

### Интерактивное меню (без аргументов)

```bash
sudo python3 GRIMMAC.py
```

Меню: смена MAC / hostname / IP, ротация, статус, откат.

### CLI-режим

```bash
sudo python3 GRIMMAC.py --mac random          # случайный MAC
sudo python3 GRIMMAC.py --mac 00:11:22:33:44:55  # конкретный MAC
sudo python3 GRIMMAC.py --hostname myhost     # конкретный hostname
sudo python3 GRIMMAC.py --ip 192.168.1.100/24 # статический IP
sudo python3 GRIMMAC.py --rotate 60           # ротация MAC каждые 60с
sudo python3 GRIMMAC.py --status              # показать текущую идентичность
sudo python3 GRIMMAC.py --restore             # откат к исходной
```

---

# NetRotator / GRIMMAC (English)

**GRIMMAC** is a standalone tool for changing network identities on Linux:
MAC address, hostname, and IPv4, plus periodic MAC rotation by interval.
Single file `GRIMMAC.py`, only Python 3 standard library, no dependencies.

## Features

- **MAC change** - random (unicast, locally administered) or manual.
  down -> address -> up with 3 attempts and verification via sysfs (workaround for
  rtw88/rtl88 driver family MAC restore defect).
- **Hostname change** - random (RFC 1123) or manual, via `hostnamectl`.
- **IP change** - static IPv4 or DHCP release+renew.
  By default flushes all IPv4 of interface; `--keep-others` flag preserves
  secondary addresses (added manually via `ip addr add`).
- **MAC rotation by timer** - interval >= 5s (protection against MAC flood that
  breaks association), optional DHCP renew after each change, auto-rollback of
  original MAC on stop (Ctrl+C / SIGTERM / 5 failures in row).
- **Rollback** - session state in `/run/grimmac/session.json` (tmpfs: survives
  `kill -9`, does not survive reboot). On start menu offers emergency rollback;
  in CLI mode - `--restore` (MAC and hostname from state, IP via DHCP renew).
- **Status** - full interface identity: MAC (+ hardware, if different),
  all IPv4 with secondary mark, hostname, NetworkManager state.

## Requirements

- Linux, Python 3.8+
- root (for identity change; `--list` and `--status` work without root)
- `ip` (iproute2); for DHCP - NetworkManager, dhcpcd or dhclient (auto-select)
- With NetworkManager taken into account: during rotation interface is temporarily
  set to `managed=no`, otherwise NM overwrites MAC; after - restoration.

## Installation

```bash
git clone https://github.com/OrkusMaximus/NetRotator.git
cd NetRotator
chmod +x GRIMMAC.py
# optional:
sudo install -m 755 GRIMMAC.py /usr/local/bin/grimmac
```

## Usage

### Interactive menu (no arguments)

```bash
sudo python3 GRIMMAC.py
```

Menu: MAC / hostname / IP change, rotation, status, rollback.

### CLI mode

```bash
sudo python3 GRIMMAC.py --mac random          # random MAC
sudo python3 GRIMMAC.py --mac 00:11:22:33:44:55  # specific MAC
sudo python3 GRIMMAC.py --hostname myhost     # specific hostname
sudo python3 GRIMMAC.py --ip 192.168.1.100/24 # static IP
sudo python3 GRIMMAC.py --rotate 60           # MAC rotation every 60s
sudo python3 GRIMMAC.py --status              # show current identity
sudo python3 GRIMMAC.py --restore             # rollback to original
```
