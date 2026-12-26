"""Optional RX DMA and PIO UART pair for a dedicated RP2040 Pico W."""
import os
import time
from machine import Pin
import rp2

RING_BITS = 12
RING = 1 << RING_BITS
TRANSFERS = 0xffffffff


@rp2.asm_pio(in_shiftdir=rp2.PIO.SHIFT_RIGHT, fifo_join=rp2.PIO.JOIN_RX)
def _rx():
    # 8 clocks per bit. Sample 1.5 bit times after detecting the start bit.
    label("idle")
    wait(0, pin, 0)
    set(x, 7)[10]
    label("data")
    in_(pins, 1)
    jmp(x_dec, "data")[6]
    jmp(pin, "stop")
    # Signal an invalid frame with a NUL, so it cannot be valid JSON.
    mov(isr, null)
    push()
    wait(1, pin, 0)
    jmp("idle")
    label("stop")
    in_(null, 24)  # Move the byte from ISR[31:24] to the DMA's low byte.
    push()


@rp2.asm_pio(out_init=rp2.PIO.OUT_HIGH, sideset_init=rp2.PIO.OUT_HIGH,
             out_shiftdir=rp2.PIO.SHIFT_RIGHT, fifo_join=rp2.PIO.JOIN_TX)
def _tx():
    pull().side(1)[7]  # Stop/idle even when the FIFO is empty.
    set(x, 7).side(0)[7]
    label("data")
    out(pins, 1)[6]
    jmp(x_dec, "data")


class Serial:
    def __init__(self, rx, tx, dreq, pins, baud):
        self.rx, self.tx = rx, tx
        out_pin, in_pin = pins
        # RP2040 DMA ring wrapping requires an aligned power-of-two address.
        self.storage = bytearray(2 * RING - 1)
        self.dma = rp2.DMA()
        try:
            self.dma.config(write=self.storage)
            offset = (-self.dma.write) & (RING - 1)
            self.buffer = memoryview(self.storage)[offset:offset + RING]
            self.cursor = 0
            rx_pin = Pin(in_pin, Pin.IN, Pin.PULL_UP)
            tx_pin = Pin(out_pin, Pin.OUT, value=1)
            rx.init(_rx, freq=baud * 8, in_base=rx_pin, jmp_pin=rx_pin)
            tx.init(_tx, freq=baud * 8, out_base=tx_pin, sideset_base=tx_pin)
            config = self.dma.pack_ctrl(size=0, inc_read=False, inc_write=True, bswap=False,
                                        treq_sel=dreq, ring_size=RING_BITS, ring_sel=True)
            self.dma.config(read=rx, write=self.buffer, count=TRANSFERS, ctrl=config, trigger=True)
            tx.active(1)
            rx.active(1)
        except Exception:
            self.close()
            raise

    def discard(self):
        self.cursor = TRANSFERS - self.dma.count

    def any(self):
        remaining = self.dma.count
        n = TRANSFERS - remaining - self.cursor
        if not remaining or not self.dma.active() or not 0 <= n <= RING:
            raise OSError("PIO RX DMA stopped or overrun")
        return n

    def read(self, size):
        start = self.cursor & (RING - 1)
        n = min(size, self.any(), RING - start)
        data = bytes(self.buffer[start:start + n])
        self.any()  # Detect a wrap that overtook us during the copy.
        self.cursor += n
        return data

    def write(self, data):
        start = time.ticks_ms()
        for value in data:
            while self.tx.tx_fifo() >= 8:
                if time.ticks_diff(time.ticks_ms(), start) >= 20:
                    raise OSError("PIO TX timeout")
            self.tx.put(value)
        return len(data)

    def close(self):
        self.rx.active(0)
        self.tx.active(0)
        self.dma.active(0)  # Abort before unclaiming or releasing the ring.
        self.dma.close()


def pair(pins, baud):
    if "RP2040" not in os.uname().machine or not hasattr(rp2, "DMA"):
        raise RuntimeError("RP2040 with rp2.DMA required")
    for block in (0, 1):
        ports = []
        try:
            # Request handles only. The port rejects externally claimed SMs.
            machines = [rp2.StateMachine(block * 4 + n) for n in range(4)]
            if any(sm.active() for sm in machines):
                continue
            for i, assignment in enumerate(pins):
                rx, tx = machines[2 * i:2 * i + 2]
                ports.append(Serial(rx, tx, 8 * block + 4 + 2 * i, assignment, baud))
            print("J3/J4 RX DMA on PIO", block)
            return ports
        except Exception as exc:
            for port in ports:
                port.close()
            print("PIO", block, "unavailable", exc)
    raise RuntimeError("No free PIO block with DMA")
