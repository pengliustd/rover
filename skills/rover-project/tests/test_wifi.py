"""No network or generated output is needed to check the Wi-Fi selector."""
import contextlib
import io
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "rover-select/scripts"))
import wifi


class WifiSelection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = wifi.catalog()

    def names(self, **filters):
        return {r["name"] for r in wifi.candidates(self.rows, **filters)}

    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(wifi.main([*args, "--json"]), 0)
        return json.loads(out.getvalue())

    def test_sources_and_ranges(self):
        self.assertEqual(len(self.names()), len(self.rows))
        for row in self.rows:
            with self.subTest(name=row["name"]):
                self.assertTrue(row["source"].startswith("https://"))
                self.assertTrue(row["revision"] and row["uart"] and row["package"])
                self.assertIn(row["antenna"], ("onboard", "external"))
                self.assertIn(row["form"], ("board", "module"))
                self.assertGreater(min(row["width_mm"], row["length_mm"]), 0)
                low, high = row["supply_v"]
                self.assertTrue(0 < low <= 3.3 <= high)
                self.assertNotIn("batch_cny", row)
                if row["can"] in ("classic", "fd"):
                    self.assertGreater(row["channels"], 0)
                    self.assertTrue(row["soc_caps"].startswith("https://"))

    def test_dock_selects_only_the_specified_board(self):
        rows = self.run_cli("--dock")["candidates"]
        self.assertEqual([r["name"] for r in rows], ["Raspberry Pi Pico W"])
        self.assertEqual(rows[0]["supply_pin"], "VSYS")
        self.assertIn("PIO", rows[0]["uart"])
        self.assertIn("J5", rows[0]["note"])
        self.assertIn("Raspberry Pi Pico 2 W", self.names(form="board"))
        self.assertFalse(self.names(form="module", dock=True))
        self.assertFalse(self.names(can="classic", dock=True))

    def test_radio_and_antenna_constraints(self):
        c6 = self.names(search="esp32-c6", wifi6=True, antenna="external")
        self.assertEqual(c6, {"ESP32-C6-WROOM-1U"})
        self.assertFalse(self.names(search="ESP32-C6", band=5))
        self.assertIn("ESP32-C5-WROOM-1", self.names(band=5, wifi6=True, antenna="onboard"))
        self.assertIn("Ai-WB2-12F", self.names(search="安信可", max_size=(16, 24)))
        self.assertNotIn("ESP-01S", self.names(search="安信可", max_size=(16, 24)))

    def test_classic_fd_and_unspecified_peripherals(self):
        classic, fd = self.names(can="classic"), self.names(can="fd")
        self.assertIn("ESP32-C6-WROOM-1", classic - fd)
        self.assertIn("ESP32-C5-WROOM-1", fd)
        self.assertTrue(fd <= classic)
        self.assertFalse(classic & {"CB3S", "Ai-WB2-12F", "ESP-01S", "ESP-12F"})

    def test_supply_rating_and_strict_lower_bound(self):
        self.assertFalse(self.names(form="module", supply=5))
        self.assertNotIn("Ai-WB2-12F", self.names(supply=2.7, current_ma=500))
        self.assertIn("Ai-WB2-12F", self.names(supply=2.7, current_ma=501))
        self.assertIn("ESP32-C3-MINI-1", self.names(supply=3.3, current_ma=500))
        self.assertNotIn("ESP-12F", self.names(current_ma=500))
        self.assertIn("ESP-12F", self.names(current_ma=501))
        self.assertNotIn("ESP32-C5-WROOM-1", self.names(current_ma=599))
        self.assertNotIn("CB3S", self.names(current_ma=1000))

    def test_local_quotes_are_explicit_and_ranked_by_batch(self):
        # Synthetic test numbers only. No market prices are distributed.
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "quotes.json"
            prices = {"ESP-01S": dict(module_cny=2, support_cny=8, setup_cny=10),
                      "ESP-12F": dict(module_cny=5, support_cny=1, setup_cny=20)}
            path.write_text(json.dumps(dict(quantity=10, prices=prices)), encoding="utf-8")
            result = self.run_cli("--quotes", str(path))
            self.assertEqual([(r["name"], r["batch_cny"]) for r in result["candidates"]],
                             [("ESP-12F", 80), ("ESP-01S", 110)])
            prices["ESP-12F"]["setup_cny"] = -1
            path.write_text(json.dumps(dict(quantity=10, prices=prices)), encoding="utf-8")
            with self.assertRaises(ValueError):
                wifi.quote_totals(path, self.rows)

    def test_reject_invalid_inputs(self):
        for args in (["--supply", "nan"], ["--current-ma", "0"], ["--max-size", "16", "-1"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                wifi.main(args)
            self.assertEqual(exc.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
