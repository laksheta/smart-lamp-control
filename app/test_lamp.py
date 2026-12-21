import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from lamp import LampError, LanLamp, load_lamps


def exported_bulb():
    return {
        "name": "Desk bulb",
        "id": "test-device",
        "ip": "192.168.1.100",
        "key": "test-key-1234567",
        "version": "3.5",
        "mapping": {
            "20": {"code": "switch_led"},
            "21": {"code": "work_mode", "values": {"range": ["white", "colour"]}},
            "22": {"code": "bright_value_v2", "values": {"min": 10, "max": 1000, "step": 1}},
            "24": {"code": "colour_data_v2"},
        },
    }


def response(on, mode="white", level=100, color="000003e803e8"):
    return {"dps": {"20": on, "21": mode, "22": level, "24": color}}


class LampTests(unittest.TestCase):
    def load(self, entries):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "devices.json"
            path.write_text(json.dumps(entries), encoding="utf-8")
            return load_lamps(path)

    def setUp(self):
        self.bulb = self.load([exported_bulb()])[0]
        self.lamp = LanLamp(self.bulb)
        self.device = Mock()
        connection = patch.object(self.lamp, "_connect", return_value=self.device)
        connection.start()
        self.addCleanup(connection.stop)

    def test_export_skips_entries_without_local_addresses_and_deduplicates(self):
        offline = {**exported_bulb(), "id": "offline", "ip": ""}
        public = {**exported_bulb(), "id": "public", "ip": "8.8.8.8"}
        self.assertEqual(self.load([offline, public, exported_bulb(), exported_bulb()]), [self.bulb])
        self.assertNotIn(exported_bulb()["key"], repr(self.bulb))

    def test_read_rejects_missing_power_point(self):
        self.device.status.return_value = {"dps": {"1": True}}
        with self.assertRaisesRegex(LampError, "without a power state"):
            self.lamp.read()
        self.device.close.assert_called_once()

    def test_power_uses_mapped_datapoint_and_confirms_with_readback(self):
        self.device.set_status.return_value = response(False)
        self.device.status.return_value = response(False)
        self.assertFalse(self.lamp.set_power(False).on)
        self.device.set_status.assert_called_once_with(False, switch="20")
        self.device.status.assert_called_once()
        self.device.close.assert_called_once()

    def test_power_rejects_readback_mismatch(self):
        self.device.set_status.return_value = response(False)
        self.device.status.return_value = response(True)
        with self.assertRaisesRegex(LampError, "requested power state"):
            self.lamp.set_power(False)

    def test_brightness_writes_the_verified_white_level(self):
        self.device.status.side_effect = [response(True), response(True, level=350)]
        self.device.set_value.return_value = {}
        self.assertEqual(self.lamp.set_brightness(35).brightness, 350)
        self.device.set_value.assert_called_once_with("22", 350)

    def test_brightness_leaves_color_mode_alone(self):
        self.device.status.return_value = response(True, mode="colour")
        with self.assertRaisesRegex(LampError, "white mode"):
            self.lamp.set_brightness(35)
        self.device.set_value.assert_not_called()

    def test_sets_hsv_color_and_mode_together(self):
        self.device.status.side_effect = [response(True), response(True, mode="colour", color="00f003e803e8")]
        self.device.set_multiple_values.return_value = {}
        self.assertEqual(self.lamp.set_color((0, 0, 255)).color, (0, 0, 255))
        self.device.set_multiple_values.assert_called_once_with({"21": "colour", "24": "00f003e803e8"})

    def test_rejects_unconfirmed_color(self):
        self.device.status.side_effect = [response(True), response(True, mode="colour")]
        self.device.set_multiple_values.return_value = {}
        with self.assertRaisesRegex(LampError, "requested color"):
            self.lamp.set_color((0, 0, 255))

    def test_color_cannot_turn_an_off_bulb_on(self):
        self.device.status.return_value = response(False)
        with self.assertRaisesRegex(LampError, "Turn the bulb on"):
            self.lamp.set_color((0, 0, 255))
        self.device.set_multiple_values.assert_not_called()

    def test_white_mode_preserves_saved_white_level(self):
        self.device.status.side_effect = [response(True, mode="colour"), response(True, level=220)]
        self.device.set_value.return_value = {}
        status = self.lamp.set_white()
        self.assertEqual((status.mode, status.brightness), ("white", 220))
        self.device.set_value.assert_called_once_with("21", "white")

    def test_offline_message_does_not_use_raw_device_error(self):
        self.device.status.return_value = {"Error": "raw message with private data", "Err": "905"}
        with self.assertRaisesRegex(LampError, "could not be reached") as error:
            self.lamp.read()
        self.assertNotIn("private data", str(error.exception))


if __name__ == "__main__":
    unittest.main()
