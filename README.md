# NetRotator / GRIMMAC

**GRIMMAC** — самодостаточный инструмент смены сетевых идентичностей на Linux:
MAC-адрес, hostname и IPv4, плюс периодическая ротация MAC по интервалу.
Один файл `GRIMMAC.py`, только стандартная библиотека Python 3, без зависимостей.

## Возможности

- **Смена MAC** — случайный (unicast, locally administered) или вручную.
  down → address → up с 3 попытками и верификацией через sysfs (обход дефекта
  возврата MAC драйверами семейства rtw88/rtl88).
- **Смена hostname** — случайный (RFC 1123) или вручную, через `hostnamectl`.
- **Смена IP** — статический IPv4 или DHCP release+renew.
  По умолчанию flush всех IPv4 интерфейса; флаг `--keep-others` сохраняет
  secondary-адреса (добавленные вручную `ip addr add`).
- **Ротация MAC по таймеру** — интервал ≥ 5 с (защита от MAC-шторма, рвущего
  ассоциацию), опциональный DHCP renew после каждой смены, автооткат исходного
  MAC при остановке (Ctrl+C / SIGTERM / 5 неудач подряд).
- **Откат** — состояние сессии в `/run/grimmac/session.json` (tmpfs: переживает
  `kill -9`, не переживает ребут). При запуске меню предлагается аварийный откат;
  в CLI-режиме — `--restore` (MAC и hostname из состояния, IP — через DHCP renew).
- **Статус** — полная идентичность интерфейса: MAC (+ аппаратный, если отличается),
  все IPv4 с пометкой secondary, hostname, состояние NetworkManager.

## Требования

- Linux, Python 3.8+
- root (для смены идентичности; `--list` и `--status` работают без root)
- `ip` (iproute2); для DHCP — NetworkManager, dhcpcd или dhclient (автовыбор)
- С NetworkManager учтено: при ротации интерфейс временно переводится в
  `managed=no`, иначе NM перетирает MAC; после — восстановление.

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

Меню: смена MAC / hostname / IP, ротация MAC, откат всего, статус интерфейса.
При выходе MAC откатывается автоматически; hostname — по вопросу.

### CLI

```bash
grimmac -l                                  # список интерфейсов (без root)
grimmac -i wlan0 --status                   # идентичность интерфейса (без root)
grimmac -i wlan0 -m random                  # случайный MAC
grimmac -i wlan0 -m 02:11:22:33:44:55       # заданный MAC
grimmac -i wlan0 --ip 192.168.1.50/24       # статический IP (flush всех IPv4)
grimmac -i wlan0 --ip 192.168.1.50/24 --keep-others   # сохранить secondary
grimmac -i wlan0 --dhcp                     # DHCP release + renew
grimmac -i wlan0 -r 30 --renew              # ротация MAC каждые 30 с + renew
grimmac -H random                           # случайный hostname
grimmac --restore                           # откат MAC/hostname/IP из состояния
grimmac --version
```

CLI-режим сохраняет изменения после выхода (откат — только `--restore`);
интерактивное меню откатывает MAC при выходе.

## Ограничения и безопасность

- Откат IP через `--restore` — это DHCP renew (точный прежний адрес не хранится);
  для статического IP исходный адрес не восстанавливается автоматически.
- Случайные MAC — locally administered (бит L=1), unicast; вендорский OUI не
  подделывается (при ручном вводе MAC с OUI вендора инструмент предупредит).
- Все вызовы системы — через `subprocess` списком аргументов, без shell;
  имя интерфейса валидируется regex `^[A-Za-z0-9._-]{1,15}$`.
- Смена MAC рвёт текущие ассоциации Wi-Fi/Ethernet на время down→up.

## Версия

v1.3 — см. историю коммитов.