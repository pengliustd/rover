"""Pico W Dock, MicroPython. One TCP listener per connector on an isolated LAN."""
import errno
import json
import math
import time

BASE_PORT = 8766
BAUD = 115200
PINS = ((0, 1), (4, 5), (8, 9), (12, 13))  # Dock TX, RX
STOP = b"\n[0,0]\n"
COMMAND_MS = 350
TELEMETRY_MS = 1000
BACKPRESSURE_MS = 200
MAX_COMMAND = 64
MAX_TELEMETRY = 1024


def elapsed(now, then):
    # MicroPython's millisecond clock wraps; CPython is used by the host tests.
    if hasattr(time, "ticks_diff"):
        return time.ticks_diff(now, then)
    return now - then


def decode(line):
    # MicroPython's JSON decoder also accepts missing and repeated separators.
    if line.count(b",") != 1 or b":" in line:
        raise ValueError("invalid velocity separators")
    request = json.loads(line.decode("utf-8"))
    if (not isinstance(request, list) or len(request) != 2
            or not all(type(n) in (int, float) for n in request)
            or not (abs(request[0]) <= 1.2 and abs(request[1]) <= 3)):
        raise ValueError("invalid velocity")
    return request


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def telemetry(line, previous_ms):
    """Return only complete console records with an advancing Core clock."""
    try:
        row = json.loads(line.decode("utf-8"))
        if type(row) is not dict or row["mode"] not in ("can", "uart", "pwm"):
            return None
        # The bench record is flat, with only scalar values and simple arrays.
        commas = len(row) - 1
        for value in row.values():
            if type(value) is list and value:
                commas += len(value) - 1
        if line.count(b":") != len(row) or line.count(b",") != commas:
            return None
        if type(row["armed"]) is not bool or type(row["still"]) is not bool:
            return None
        for key in ("ms", "age_ms", "gap_ms"):
            if type(row[key]) is not int or row[key] < 0:
                return None
        if previous_ms is not None and row["ms"] <= previous_ms:
            return None
        for key in ("v", "a", "w", "wh"):
            if not number(row[key]):
                return None
        for key in ("rpm", "target", "motor_a", "fault", "acc", "gyro"):
            values = row[key]
            length = 3 if key in ("acc", "gyro") else 4
            if type(values) is not list or len(values) != length:
                return None
            for value in values:
                if value is None and key in ("rpm", "motor_a", "fault"):
                    continue
                if key == "fault":
                    if type(value) is not int or not 0 <= value <= 65535:
                        return None
                elif not number(value):
                    return None
        for key in ("flags", "edges"):
            if type(row[key]) is not list or not all(type(s) is str for s in row[key]):
                return None
        return row
    except (KeyError, ValueError, TypeError, OverflowError):
        return None


def can_move(link, now):
    return (link.armed and link.received is not None
            and elapsed(now, link.received) < COMMAND_MS)


class Link:
    def __init__(self, uart):
        self.uart = uart
        self.client = None


class Dock:
    """A single movement lease, independent byte streams and bounded per-port queues."""
    def __init__(self, uarts):
        self.links = [Link(uart) for uart in uarts]
        self.owner = None

    def connect(self, link, client, now):
        if link.client is not None:
            client.close()
            return False
        client.setblocking(False)
        # Discard data from before this connection, never another port's buffer.
        if hasattr(link.uart, "discard"):
            link.uart.discard()
        elif link.uart.any():
            link.uart.read(link.uart.any())
        link.connected = link.sent = link.started = now
        link.received = link.last_ms = None
        link.armed = link.partial_ok = False
        link.fragment = link.pending = link.observed = b""
        link.client = client
        return True

    def stop(self, link):
        if self.owner is link:
            self.owner = None
            try:
                if link.uart.write(STOP) != len(STOP):
                    print("STOP short write")
            except OSError as exc:
                print("STOP failed", exc)

    def close(self, link):
        self.stop(link)
        client, link.client = link.client, None
        link.pending = link.fragment = link.observed = b""
        if client is not None:
            client.close()

    def observe(self, link, data, now):
        """Inspect each UART byte once, independently of partial TCP sends."""
        start = 0
        while start < len(data):
            end = data.find(b"\n", start)
            part = data[start:] if end < 0 else data[start:end]
            if link.observed is not None:
                if len(link.observed) + len(part) <= MAX_TELEMETRY:
                    link.observed += part
                else:
                    link.observed = None  # Ignore every suffix up to the next LF.
            if end < 0:
                break
            row = telemetry(link.observed, link.last_ms) if link.observed else None
            link.observed = b""
            start = end + 1
            link.armed = row is not None and row["armed"]
            if not link.armed:
                link.partial_ok = False
            if row is not None:
                link.last_ms = row["ms"]
                link.received = now
                if not link.armed:
                    self.stop(link)

    def commands(self, link, data, now, enabled):
        if not data:
            raise OSError("disconnected")
        if not link.fragment:
            link.started = now
            link.partial_ok = enabled
        lines = (link.fragment + data).split(b"\n")
        link.fragment = lines.pop()
        if len(link.fragment) > MAX_COMMAND:
            raise ValueError("command too long")
        if lines:
            link.started = now
        latest = None
        for line in lines:
            if len(line) > MAX_COMMAND:
                raise ValueError("command too long")
            if line.strip():
                latest = decode(line)
                if any(latest) and not link.partial_ok:
                    raise OSError("motion not enabled at command start")
            link.partial_ok = enabled
        if latest is None:
            return
        moving = any(latest)
        if moving and not enabled:
            raise OSError("motion requires fresh armed telemetry")
        if self.owner is not None and self.owner is not link:
            if moving:
                raise OSError("another port controls motion")
            return
        frame = (json.dumps(latest) + "\n").encode()
        self.owner = link
        if link.uart.write(frame) != len(frame):
            raise OSError("UART short write")
        self.owner = link if moving else None
        link.sent = now

    def step(self, link, readable, now):
        """At most one bounded read and one nonblocking send per loop per client."""
        client = link.client
        if client is None:
            return
        try:
            if self.owner is link and (link.received is None or elapsed(now, link.sent) >= COMMAND_MS or
                                       elapsed(now, link.received) >= COMMAND_MS):
                raise OSError("motion timeout")
            if link.fragment and elapsed(now, link.started) >= COMMAND_MS:
                raise OSError("incomplete command")
            reference = link.connected if link.received is None else link.received
            if elapsed(now, reference) >= TELEMETRY_MS:
                raise OSError("telemetry timeout")
            if link.pending and elapsed(now, link.queued) >= BACKPRESSURE_MS:
                raise OSError("stalled reader")
            # Neither the first telemetry nor a disarm arriving in this poll
            # may authorize a command already waiting on the socket.
            enabled = can_move(link, now)
            if not link.pending:
                size = min(768, link.uart.any())
                if size:
                    link.pending = link.uart.read(size) or b""
                    link.queued = now
                    self.observe(link, link.pending, now)
            if readable:
                self.commands(link, client.recv(128), now, enabled and can_move(link, now))
            if link.pending:
                count = client.send(link.pending)
                if count == 0:
                    raise OSError("closed reader")
                if count:
                    link.pending = link.pending[count:]
        except OSError as exc:
            if exc.args and exc.args[0] == errno.EAGAIN:
                return
            self.close(link)
        except (ValueError, TypeError, OverflowError):
            self.close(link)


def serial_ports():
    from machine import UART, Pin
    uarts = [UART(i, BAUD, bits=8, parity=None, stop=1, tx=Pin(tx), rx=Pin(rx),
                  rxbuf=4096, txbuf=256, timeout=0) for i, (tx, rx) in enumerate(PINS[:2])]
    try:
        from pio_uart import pair
        uarts.extend(pair(PINS[2:], BAUD))
    except Exception as exc:
        print("J3/J4 unavailable, hardware UARTs J1/J2 only:", exc)
    return uarts


def serve(net, uarts):
    import socket
    import select
    dock = Dock(uarts)
    listeners = []
    poll = select.poll()
    try:
        for i, link in enumerate(dock.links):
            listener = socket.socket()
            listeners.append(listener)
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind((net.ifconfig()[0], BASE_PORT + i))
            listener.listen(1)
            listener.setblocking(False)
            poll.register(listener, select.POLLIN)
            print("J%d %s:%d" % (i + 1, net.ifconfig()[0], BASE_PORT + i))
        while net.isconnected():
            ready = poll.poll(5)
            for i, link in enumerate(dock.links):
                old = link.client
                if old is not None:
                    events = 0
                    for entry in ready:
                        if entry[0] is old:
                            events = entry[1]
                    if events & (select.POLLERR | select.POLLHUP):
                        dock.close(link)
                    else:
                        dock.step(link, events & select.POLLIN, time.ticks_ms())
                    if link.client is None:
                        poll.unregister(old)
                for entry in ready:
                    if entry[0] is listeners[i] and entry[1] & select.POLLIN:
                        try:
                            client, _ = listeners[i].accept()
                        except OSError:
                            continue
                        try:
                            if dock.connect(link, client, time.ticks_ms()):
                                poll.register(client, select.POLLIN)
                        except OSError:
                            client.close()
                            if link.client is client:
                                dock.close(link)
    finally:
        for link in dock.links:
            dock.close(link)
        for listener in listeners:
            listener.close()


def main():
    import network
    from wifi_local import SSID, PASSWORD
    net = network.WLAN(network.STA_IF)
    net.active(True)
    net.connect(SSID, PASSWORD)
    start = time.ticks_ms()
    while not net.isconnected():
        if elapsed(time.ticks_ms(), start) >= 20000:
            raise OSError("Wi-Fi timeout")
        time.sleep_ms(100)
    # CYW43 must have claimed its PIO/DMA resources before allocating optional ports.
    uarts = serial_ports()
    try:
        serve(net, uarts)
    finally:
        for uart in uarts[2:]:
            uart.close()


if __name__ == "__main__":
    main()
