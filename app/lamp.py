"""Read a TinyTuya export and operate a bulb on the local network."""

from contextlib import closing
from dataclasses import dataclass, field
from ipaddress import IPv4Address
import json
from pathlib import Path


class LampError(Exception):
    """A message the app can show without exposing device credentials."""


@dataclass(frozen=True)
class Brightness:
    point: str
    minimum: int
    maximum: int
    step: int

    def percent(self, value: int) -> int:
        return max(1, round(100 * value / self.maximum))

    def raw(self, percent: int) -> int:
        last_step = (self.maximum - self.minimum) // self.step
        steps = round((percent * self.maximum / 100 - self.minimum) / self.step)
        return self.minimum + self.step * min(last_step, max(0, steps))


@dataclass(frozen=True)
class LampConfig:
    name: str
    device_id: str = field(repr=False)
    address: str = field(repr=False)
    key: str = field(repr=False)
    version: float
    power_point: str
    mode_point: str | None
    brightness: Brightness | None
    color_point: str | None


@dataclass(frozen=True)
class LampStatus:
    on: bool
    mode: str | None
    brightness: int | None
    color: tuple[int, int, int] | None = None


def _lamp_config(entry: dict) -> LampConfig | None:
    name = entry.get("name")
    device_id = entry.get("id")
    key = entry.get("key")
    if not all(isinstance(value, str) and value.strip() for value in (name, device_id, key)):
        return None
    if len(key.encode("utf-8")) != 16:
        return None
    try:
        address = IPv4Address(entry.get("ip"))
        version = float(entry.get("version"))
    except (ValueError, TypeError):
        return None
    if not address.is_private or address.is_loopback or address.is_unspecified or address.is_reserved:
        return None
    if version not in (3.1, 3.2, 3.3, 3.4, 3.5):
        return None

    mapping = entry.get("mapping")
    points = {}
    if isinstance(mapping, dict):
        for point, definition in mapping.items():
            if not point.isdigit() or not isinstance(definition, dict):
                continue
            code = definition.get("code")
            if isinstance(code, str):
                points.setdefault(code, (point, definition.get("values")))

    power = points.get("switch_led")
    mode = points.get("work_mode")
    level = points.get("bright_value_v2") or points.get("bright_value")
    color = points.get("colour_data_v2")
    modes = mode[1].get("range", []) if mode and isinstance(mode[1], dict) else []
    color_point = None
    if color and isinstance(modes, list) and "white" in modes and "colour" in modes:
        color_point = color[0]
    if power is None:
        product = entry.get("product_name") or name
        if not isinstance(product, str) or product.casefold() != "bardi light bulb 12w rgbww":
            return None
        power = ("20", None)
        mode = mode or ("21", None)

    brightness = None
    if level and isinstance(level[1], dict):
        limits = level[1]
        minimum = limits.get("min")
        maximum = limits.get("max")
        step = limits.get("step", 1)
        if all(type(value) is int for value in (minimum, maximum, step)):
            if 0 < minimum < maximum and 0 < step <= maximum - minimum:
                brightness = Brightness(level[0], minimum, maximum, step)
    return LampConfig(name.strip(), device_id, str(address), key, version, power[0],
                      mode[0] if mode else None, brightness, color_point)


def load_lamps(path: Path) -> list[LampConfig]:
    """Load lamps with a saved LAN address, key, and supported power mapping."""
    try:
        entries = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise LampError("Choose the devices.json file saved by the TinyTuya wizard.") from None
    except (OSError, UnicodeError, ValueError):
        raise LampError("The device file could not be read. Choose a TinyTuya JSON export.") from None
    if not isinstance(entries, list):
        raise LampError("Choose devices.json from TinyTuya's wizard output.")
    lamps = {}
    for entry in entries:
        if isinstance(entry, dict) and (lamp := _lamp_config(entry)):
            lamps.setdefault(lamp.device_id, lamp)
    if not lamps:
        raise LampError("No supported bulb has a saved LAN address and key. Poll local devices in the wizard and reload.")
    return list(lamps.values())


def _check_reply(reply: object) -> dict:
    if not isinstance(reply, dict):
        raise LampError("The bulb did not reply. Check its power and Wi-Fi connection.")
    error = str(reply.get("Err", ""))
    if error in {"901", "902", "905"}:
        raise LampError("The bulb could not be reached. Check its power and Wi-Fi, then refresh.")
    if error == "914":
        raise LampError("The local key or protocol version was rejected. Rerun the TinyTuya wizard and reload.")
    if "Error" in reply or error:
        raise LampError("The bulb returned an error. Refresh to check its current state.")
    return reply


def _decode_color(value: object) -> tuple[int, int, int] | None:
    if not isinstance(value, str) or len(value) != 12:
        return None
    from tinytuya import BulbDevice

    try:
        rgb = BulbDevice.hexvalue_to_rgb(value, "hsv16")
    except ValueError:
        return None
    return rgb if all(0 <= channel <= 255 for channel in rgb) else None


class LanLamp:
    def __init__(self, config: LampConfig):
        self.config = config

    def _connect(self):
        try:
            import tinytuya
        except ImportError:
            raise LampError("TinyTuya is missing. Install the app requirements and try again.") from None
        config = self.config
        device = tinytuya.Device(config.device_id, config.address, config.key, version=config.version)
        device.set_socketTimeout(2)
        device.set_socketRetryLimit(1)
        device.set_sendRetryLimit(1)
        return device

    def _status(self, device) -> LampStatus:
        config = self.config
        data = _check_reply(device.status()).get("dps")
        if not isinstance(data, dict) or type(data.get(config.power_point)) is not bool:
            raise LampError("The bulb replied without a power state. Check the selected device and refresh.")
        mode = data.get(config.mode_point)
        level = data.get(config.brightness.point) if config.brightness else None
        if config.brightness and (
            type(level) is not int or not config.brightness.minimum <= level <= config.brightness.maximum
        ):
            level = None
        color = _decode_color(data.get(config.color_point)) if mode == "colour" and config.color_point else None
        return LampStatus(data[config.power_point], mode if isinstance(mode, str) else None, level, color)

    def read(self) -> LampStatus:
        with closing(self._connect()) as device:
            return self._status(device)

    def set_power(self, on: bool) -> LampStatus:
        with closing(self._connect()) as device:
            _check_reply(device.set_status(on, switch=self.config.power_point))
            status = self._status(device)
        if status.on != on:
            raise LampError("The bulb did not report the requested power state. Refresh to try again.")
        return status

    def set_brightness(self, percent: int) -> LampStatus:
        brightness = self.config.brightness
        if brightness is None:
            raise LampError("This device export does not identify a brightness control.")
        level = brightness.raw(percent)
        with closing(self._connect()) as device:
            current = self._status(device)
            if not current.on or current.mode != "white" or current.brightness is None:
                raise LampError("Brightness is available while the bulb is on in white mode.")
            _check_reply(device.set_value(brightness.point, level))
            updated = self._status(device)
        if not updated.on or updated.mode != "white" or updated.brightness != level:
            raise LampError("The bulb did not confirm the requested brightness. Refresh to check its level.")
        return updated

    def set_color(self, rgb: tuple[int, int, int]) -> LampStatus:
        if not self.config.mode_point or not self.config.color_point:
            raise LampError("The selected bulb's export does not identify an RGB color control.")
        if not any(rgb):
            raise LampError("Choose a visible color, or use Turn off to darken the bulb.")
        from tinytuya import BulbDevice

        encoded = BulbDevice.rgb_to_hexvalue(*rgb, "hsv16")
        expected = BulbDevice.hexvalue_to_rgb(encoded, "hsv16")
        status = self._set_light_mode("colour", {self.config.color_point: encoded})
        if status.color is None or any(abs(actual - target) > 3 for actual, target in zip(status.color, expected)):
            raise LampError("The bulb did not report the requested color. Refresh to check its current state.")
        return status

    def set_white(self) -> LampStatus:
        return self._set_light_mode("white", {})

    def _set_light_mode(self, mode: str, values: dict) -> LampStatus:
        mode_point = self.config.mode_point
        if not mode_point:
            raise LampError("The selected bulb's export does not identify a light mode control.")
        with closing(self._connect()) as device:
            if not self._status(device).on:
                raise LampError("Turn the bulb on before changing its light mode.")
            if values:
                _check_reply(device.set_multiple_values({mode_point: mode, **values}))
            else:
                _check_reply(device.set_value(mode_point, mode))
            updated = self._status(device)
        if not updated.on or updated.mode != mode:
            raise LampError("The bulb did not confirm the requested light mode. Refresh to check its state.")
        return updated
