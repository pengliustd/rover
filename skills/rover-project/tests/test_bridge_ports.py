"""Offline Pico W bridge tests. The UARTs, RP2040 resources and clients are doubles."""
import csv
import errno
import importlib
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import rover  # adds the bench module directories
import console
import dock


def telemetry(ms=0, armed=True, **changes):
    row = console.simulate(ms, 0, 0, 0, 0, "", console.Monitor(), [0]*4, "can")
    row.update(armed=armed, **changes)
    return (json.dumps(row, separators=(",", ":")) + "\n").encode()


class UART:
    def __init__(self, *args, **options):
        self.rx = b""
        self.sent = []
        self.options = options

    def any(self):
        return len(self.rx)

    def read(self, count):
        chunk, self.rx = self.rx[:count], self.rx[count:]
        return chunk

    def write(self, data):
        self.sent.append(data)
        return len(data)


class Client:
    def __init__(self):
        self.output = self.input = b""
        self.max_send = 4096
        self.closed = False

    def close(self):
        self.closed = True

    def setblocking(self, value):
        assert value is False

    def recv(self, size):
        chunk, self.input = self.input[:size], self.input[size:]
        return chunk

    def send(self, chunk):
        if not self.max_send:
            raise OSError(errno.EAGAIN)
        sent = chunk[:self.max_send]
        self.output += sent
        return len(sent)


class Bridge(unittest.TestCase):
    def setUp(self):
        self.uarts = [UART() for _ in range(4)]
        self.clients = [Client() for _ in range(4)]
        self.dock = dock.Dock(self.uarts)
        for link, client in zip(self.dock.links, self.clients):
            link.uart.rx = b"stale data"
            self.assertTrue(self.dock.connect(link, client, 0))

    def send(self, index, raw, now):
        self.clients[index].input = raw
        self.dock.step(self.dock.links[index], True, now)

    def feed(self, index, raw, now=0):
        self.uarts[index].rx += raw
        self.dock.step(self.dock.links[index], False, now)

    def test_mapping_matches_the_dock_and_core(self):
        import boards
        self.assertEqual(dock.PINS, ((0,1),(4,5),(8,9),(12,13)))
        self.assertEqual([(i,tx,rx) for i,x,tx,rx in boards.PORTS],
                         [(i,tx,rx) for i,(tx,rx) in enumerate(dock.PINS,1)])
        parts = {p.ref:p for p in boards.dock()[2]}
        for i in range(1,5):
            connector = parts[f"J{i}"]
            self.assertEqual([pin for pin,_ in connector.pins], ["5V","GND","CORE_TX","GND","CORE_RX"])
            self.assertEqual([net for _,net in connector.pins], list(boards.harness(i)))
        self.assertEqual(boards.HOST,("LINK_5V","GND","HOST_TX","GND","HOST_RX"))

    def test_endpoints_and_csv(self):
        self.assertEqual(console.Session("dock").address, ("dock",8766))
        for i in range(4):
            target = "dock:%d" % (8766 + i)
            session = console.Session(target)
            self.assertEqual(session.address, ("dock",8766+i))
            self.assertEqual(session.cmd[-1], 0)  # No passive monitor heartbeat.
            row = console.simulate(0,0,0,0,0,"",console.Monitor(),[0]*4,"can")
            session.push(row)
            record = next(csv.DictReader(io.StringIO(console.csv_data(session.rows).decode("utf-8-sig"))))
            self.assertEqual(record["dock_port"], "J%d"%(i+1))
            self.assertEqual(record["source"], "bridge")
        for bad in ("dock:","dock:1","host:8766:8767",":8766","dock:8770"):
            with self.assertRaises(ValueError):
                console.Session(bad)

    def test_four_listeners_and_wifi_disconnect(self):
        listeners = [Mock() for _ in range(4)]
        for server,client in zip(listeners,self.clients):
            server.accept.return_value = (client,None)
        sockets=SimpleNamespace(socket=Mock(side_effect=listeners),SOL_SOCKET=1,SO_REUSEADDR=2)
        net=Mock()
        net.ifconfig.return_value=("192.0.2.4",)
        net.isconnected.side_effect=[True,True,True,False]
        poll=Mock()
        def cycles():
            yield [(listener,1) for listener in listeners]
            for i,uart in enumerate(self.uarts):
                uart.rx=telemetry(i)
            yield []
            self.clients[3].input=b"[0.2,0]\n"
            yield [(self.clients[3],1)]
        poll.poll.side_effect=cycles()
        select=SimpleNamespace(poll=lambda:poll,POLLIN=1,POLLERR=8,POLLHUP=16)
        with patch.dict(sys.modules,{"socket":sockets,"select":select}), \
             patch.object(dock,"time",SimpleNamespace(ticks_ms=lambda:10)),patch("builtins.print"):
            dock.serve(net,self.uarts)
        for i,listener in enumerate(listeners):
            listener.bind.assert_called_once_with(("192.0.2.4",8766+i))
            self.assertEqual(self.clients[i].output,telemetry(i))
            self.assertTrue(self.clients[i].closed)
            listener.close.assert_called_once()
        self.assertEqual(self.uarts[3].sent[-1],dock.STOP)
        self.assertTrue(all(not u.sent for u in self.uarts[:3]))

    def test_four_telemetry_streams_do_not_mix(self):
        mon = console.Monitor()
        prev = [0]*4
        expected = [bytearray() for _ in range(4)]
        total = 0
        for ms in range(0,45000,100):
            v,w,load,drop,mode=console.take45(ms/1000)
            row=console.simulate(ms,v,w,0,load,drop,mon,prev,mode)
            frame=(json.dumps(row,separators=(",",":"))+"\n").encode()
            total += len(frame)
            for i, link in enumerate(self.dock.links):
                sample=frame[:-2]+b',"id":%d}\n'%(i+1)
                link.uart.rx += sample
                expected[i] += sample
                self.dock.step(link,False,ms)
        self.assertLess(total/45, 11520*.35)
        for i, client in enumerate(self.clients):
            self.assertEqual(client.output, expected[i])
            self.assertFalse(self.uarts[i].sent)

    def test_control_ownership_and_fragmented_commands(self):
        for index in (0,2,3):
            self.feed(index, telemetry())
        self.send(2,b"[0.",1)
        self.send(2,b"25,0]\n",2)
        self.assertEqual(json.loads(self.uarts[2].sent[0]), [.25,0])
        self.send(3,b"[0,0]\n",3)
        self.send(3,b"[0.1,0]\n",4)
        self.assertTrue(self.clients[3].closed)
        self.assertFalse(self.uarts[3].sent)
        self.assertIs(self.dock.owner, self.dock.links[2])
        self.send(2,b"[0.7,0]\n[0,0]\n",5)
        self.assertIsNone(self.dock.owner)
        self.assertEqual(json.loads(self.uarts[2].sent[1]), [0,0])
        self.send(0,b"[0,0.5]\n",6)
        self.send(0,b"",7)
        self.assertEqual(self.uarts[0].sent[-1], dock.STOP)
        self.assertIsNone(self.dock.owner)
        self.assertFalse(self.uarts[1].sent)

    def test_expired_command_cannot_be_replayed(self):
        self.feed(0, telemetry())
        self.feed(1, telemetry())
        self.send(0,b"[1,0]\n",0)
        self.send(0,b"[1,0]\n",dock.COMMAND_MS)
        self.assertEqual(len(self.uarts[0].sent),2)
        self.assertEqual(self.uarts[0].sent[-1],dock.STOP)
        self.assertTrue(self.clients[0].closed)
        self.send(1,b"[0,",1)
        self.send(1,b"1]\n",dock.COMMAND_MS+1)
        self.assertTrue(self.clients[1].closed)
        self.assertFalse(self.uarts[1].sent)
        self.dock.step(self.dock.links[2],False,dock.TELEMETRY_MS)
        self.assertTrue(self.clients[2].closed)
        self.assertFalse(self.uarts[2].sent)

    def test_motion_requires_fresh_telemetry_even_with_a_heartbeat(self):
        self.feed(1, telemetry())
        self.send(1,b"[1,0]\n",0)
        self.send(1,b"[1,0]\n",200)
        self.send(1,b"[1,0]\n",dock.COMMAND_MS)
        self.assertTrue(self.clients[1].closed)
        self.assertEqual(self.uarts[1].sent[-1],dock.STOP)
        self.assertIsNone(self.dock.owner)

    def test_duplicate_connection_and_slow_readers(self):
        duplicate=Client()
        self.assertFalse(self.dock.connect(self.dock.links[0],duplicate,1))
        self.assertTrue(duplicate.closed)
        raw=telemetry()
        self.clients[0].max_send=(len(raw)+1)//2
        self.uarts[0].rx=raw
        self.dock.step(self.dock.links[0],False,2)
        self.dock.step(self.dock.links[0],False,3)
        self.assertEqual(self.clients[0].output,raw)
        self.assertEqual(self.dock.links[0].received,2)
        self.clients[0].max_send=0
        self.uarts[0].rx=b"blocked"
        self.send(0,b"[1,0]\n",4)
        self.dock.step(self.dock.links[0],False,4+dock.BACKPRESSURE_MS)
        self.assertTrue(self.clients[0].closed)
        self.assertEqual(self.uarts[0].sent[-1],dock.STOP)
        self.assertFalse(self.clients[1].closed)

    def test_invalid_commands_do_not_reach_uart(self):
        for invalid in (b"[]\n", b"not JSON\n", b"[true,0]\n", b"[0,NaN]\n",
                        b"[1.21,0]\n", b"[0,-3.1]\n", b"{"*65):
            with self.subTest(command=invalid):
                self.setUp()
                self.feed(1, telemetry())
                self.send(1,b"[0.1,0]\n",0)
                self.send(1,invalid,1)
                self.assertTrue(self.clients[1].closed)
                self.assertEqual(self.uarts[1].sent[-1],dock.STOP)
                self.assertEqual(len(self.uarts[1].sent),2)
                self.assertFalse(self.uarts[0].sent)

    def test_connection_or_another_port_cannot_enable_motion(self):
        self.feed(3, telemetry())
        self.send(0, b"[1,0]\n", 0)
        self.send(1, b"[0,0]\n", 0)
        self.assertEqual(json.loads(self.uarts[1].sent[0]), [0,0])
        self.assertFalse(self.clients[1].closed)
        self.uarts[2].rx = telemetry()  # First frame coincides with an earlier command.
        self.send(2, b"[0,1]\n", 1)
        for index in (0,2):
            self.assertTrue(self.clients[index].closed)
            self.assertFalse(self.uarts[index].sent)
        self.assertIsNone(self.dock.owner)

    def test_permissive_micropython_decoder_cannot_skip_separators(self):
        with patch.object(dock.json, "loads", return_value=[0.2,0]):
            for raw in (b"[0.2 0]", b"[0.2,,0]", b"[0.2,0,]"):
                with self.assertRaises(ValueError):
                    dock.decode(raw)
        line = telemetry().strip()
        with patch.object(dock.json, "loads", return_value=json.loads(line)):
            for raw in (line.replace(b",",b"",1), line.replace(b":",b"",1), line[:-1]+b",}"):
                self.assertIsNone(dock.telemetry(raw, None))

    def test_only_a_complete_line_enables_a_new_command(self):
        raw = telemetry()
        for index in (0,1):
            self.feed(index, raw[:30], 1)
            self.feed(index, raw[30:-1], 2)
            self.assertIsNone(self.dock.links[index].received)
        self.send(0, b"[0,1]\n", 3)
        self.assertFalse(self.uarts[0].sent)
        self.send(1, b"[0,", 3)
        self.feed(1, b"\n", 4)
        self.send(1, b"1]\n", 5)
        self.assertFalse(self.uarts[1].sent)
        raw = telemetry(2)
        self.feed(2, b"bad\n"+telemetry(1, False)+raw[:20], 6)
        self.assertFalse(self.dock.links[2].armed)
        self.feed(2, raw[20:-1]+b"\r\n", 7)
        self.assertEqual(self.dock.links[2].received, 7)
        self.send(2, b"[0,1]\n", 8)
        self.assertEqual(json.loads(self.uarts[2].sent[0]), [0,1])

    def test_corruption_is_forwarded_but_does_not_enable_motion(self):
        for raw in (b"\n", b"{}\n", b"[]\n", b"\xff\n", b"{bad json}\n",
                    b'{"armed":true,"ms":0}\n', telemetry(armed=1),
                    telemetry(ms=-1), telemetry(mode="unknown"), telemetry(v=False),
                    telemetry(w=float("nan")), telemetry(wh=float("inf")),
                    telemetry(gap_ms=-1), telemetry(gyro=[0,0]), telemetry(rpm=[None]),
                    telemetry(fault=[0,0,0,-1]), telemetry(target=[None]*4), telemetry(flags=[1])):
            with self.subTest(raw=raw):
                self.setUp()
                self.feed(0, raw, 1)
                self.assertEqual(self.clients[0].output, raw)
                self.assertIsNone(self.dock.links[0].received)
                self.send(0, b"[1,0]\n", 2)
                self.assertTrue(self.clients[0].closed)
                self.assertFalse(self.uarts[0].sent)

    def test_long_line_cannot_smuggle_a_valid_suffix(self):
        raw = b" "*(dock.MAX_TELEMETRY+1)+telemetry()
        for start in range(0,len(raw),128):
            self.feed(0, raw[start:start+128], start//128)
        self.assertEqual(self.clients[0].output, raw)
        self.assertIsNone(self.dock.links[0].received)
        self.feed(0, telemetry(), 30)
        self.send(0, b"[1,0]\n", 31)
        self.assertEqual(json.loads(self.uarts[0].sent[0]), [1,0])

    def test_disarm_stops_only_the_owner_and_keeps_monitoring(self):
        self.feed(0, telemetry(0,False))
        self.send(0, b"[0,1]\n", 0)
        self.assertFalse(self.uarts[0].sent)
        self.feed(1, telemetry())
        self.send(1, b"[0,1]\n", 1)
        self.feed(2, telemetry(1,False), 2)
        self.assertIs(self.dock.owner, self.dock.links[1])
        self.feed(1, telemetry(1,False), 3)
        self.assertEqual(self.uarts[1].sent[-1], dock.STOP)
        self.assertIsNone(self.dock.owner)
        self.assertFalse(self.clients[1].closed)
        self.feed(1, telemetry(2,False), 900)
        self.assertEqual(self.dock.links[1].received, 900)
        self.assertFalse(self.uarts[2].sent)
        self.feed(3, telemetry())
        self.uarts[3].rx = telemetry(1,False)
        self.send(3, b"[0,1]\n", 2)
        self.assertFalse(self.uarts[3].sent)

    def test_only_advancing_valid_frames_refresh_timeout(self):
        self.feed(0, telemetry(100))
        self.send(0, b"[1,0]\n", 349)
        self.feed(0, b"\n"+telemetry(99)+telemetry(100), 349)
        self.assertEqual(self.dock.links[0].received, 0)
        self.feed(0, telemetry(101), 350)
        self.assertTrue(self.clients[0].closed)
        self.assertEqual(self.uarts[0].sent[-1], dock.STOP)
        self.feed(1, telemetry(100))
        self.feed(1, telemetry(101), 349)
        self.send(1, b"[1,0]\n", 350)
        self.assertEqual(json.loads(self.uarts[1].sent[0]), [1,0])
        self.feed(2, b"bad\n", 999)
        self.feed(2, b"\n", 1000)
        self.assertTrue(self.clients[2].closed)

    def test_reconnect_discards_old_telemetry_and_fragments(self):
        raw = telemetry(101)
        self.feed(0, telemetry(100)+raw[:30])
        self.send(0, b"[1,0]\n", 1)
        self.send(0, b"", 2)
        self.assertEqual(self.uarts[0].sent[-1], dock.STOP)
        self.clients[0] = Client()
        self.uarts[0].rx = raw
        self.assertTrue(self.dock.connect(self.dock.links[0], self.clients[0], 3))
        self.feed(0, raw[30:], 4)
        self.assertIsNone(self.dock.links[0].received)
        self.send(0, b"[1,0]\n", 5)
        self.assertTrue(self.clients[0].closed)
        self.assertEqual(len(self.uarts[0].sent), 2)


class OptionalPIO(unittest.TestCase):
    def setUp(self):
        pin=Mock(side_effect=lambda n,*a,**kw:n)
        self.machine=SimpleNamespace(UART=UART, Pin=pin)
        self.sms=[Mock() for _ in range(8)]
        for sm in self.sms:
            sm.active.return_value=False
        self.rp2=SimpleNamespace(StateMachine=lambda n:self.sms[n], PIO=Mock(),
                                 asm_pio=lambda **kwargs:lambda f:f,DMA=Mock())
        patcher=patch.dict(sys.modules,{"machine":self.machine,"rp2":self.rp2})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.pio=importlib.import_module("pio_uart")
        self.pio.os=SimpleNamespace(uname=lambda:SimpleNamespace(machine="Pico W with RP2040"))

    def test_busy_pio0_uses_pio1_and_distinct_rx_dma(self):
        self.sms[1].active.return_value=True
        channels=[Mock(write=0x20000008,count=self.pio.TRANSFERS) for _ in range(2)]
        self.rp2.DMA.side_effect=channels
        with patch("builtins.print"):
            ports=dock.serial_ports()
        self.assertEqual(len(ports),4)
        self.assertEqual([(u.options["tx"],u.options["rx"]) for u in ports[:2]],[(0,1),(4,5)])
        for sm in self.sms[:4]:
            sm.init.assert_not_called()
        for i,uart in enumerate(ports[2:]):
            self.assertEqual(uart.rx.init.call_args.kwargs["in_base"],9+i*4)
            self.assertEqual(uart.tx.init.call_args.kwargs["out_base"],8+i*4)
            control=channels[i].pack_ctrl.call_args.kwargs
            self.assertEqual(control["treq_sel"],12+2*i)
            self.assertTrue(control["ring_sel"])
            uart.close()
            channels[i].active.assert_called_with(0)
            channels[i].close.assert_called_once()

    def test_no_dma_or_external_claim_keeps_hardware_ports(self):
        self.rp2.StateMachine=Mock(side_effect=ValueError("external claim"))
        with patch("builtins.print"):
            self.assertEqual(len(dock.serial_ports()),2)
            del self.rp2.DMA
            self.assertEqual(len(dock.serial_ports()),2)
        for sm in self.sms:
            sm.init.assert_not_called()

    def test_dma_wrap_and_overrun(self):
        uart=self.pio.Serial.__new__(self.pio.Serial)
        uart.buffer=bytearray(self.pio.RING)
        uart.buffer[-2:]=b"ab"
        uart.buffer[:2]=b"cd"
        uart.cursor=self.pio.RING-2
        uart.dma=Mock(count=self.pio.TRANSFERS-self.pio.RING-2)
        self.assertEqual(uart.read(4)+uart.read(4),b"abcd")
        uart.dma.count-=self.pio.RING+1
        with self.assertRaises(OSError):
            uart.read(1)
        uart.discard()
        self.assertEqual(uart.any(),0)
