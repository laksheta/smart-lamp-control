"""Read a TinyTuya export and operate a bulb on the local network."""

from colorsys import hsv_to_rgb
from contextlib import closing
from dataclasses import dataclass, field
from ipaddress import IPv4Address
import json
from pathlib import Path


class LampError(Exception):
    """A message the app can show without exposing device credentials."""


@dataclass(frozen=True)
class LevelRange:
    point: str
    minimum: int
    maximum: int
    step: int

    def percent(self, value: int) -> int:
        return max(int(self.minimum > 0), round(100 * value / self.maximum))

    def raw(self, percent: int) -> int:
        last_step = (self.maximum - self.minimum) // self.step
        steps = round((percent * self.maximum / 100 - self.minimum) / self.step)
        return self.minimum + self.step * min(last_step, max(0, steps))


@dataclass(frozen=True)
class ColorSetting:
    hue: int
    saturation: int
    brightness: int

    def rgb(self) -> tuple[int, int, int]:
        rgb = hsv_to_rgb(self.hue / 360, self.saturation / 1000, self.brightness / 1000)
        return tuple(round(channel * 255) for channel in rgb)


@dataclass(frozen=True)
class LampConfig:
    name: str
    device_id: str = field(repr=False)
    address: str = field(repr=False)
    key: str = field(repr=False)
    version: float
    power_point: str
    mode_point: str | None
    brightness: LevelRange | None
    temperature: LevelRange | None
    color_point: str | None


@dataclass(frozen=True)
class LampStatus:
    on: bool
    mode: str | None
    brightness: int | None
    temperature: int | None = None
    hsv: ColorSetting | None = None

    @property
    def color(self) -> tuple[int, int, int] | None:
        return self.hsv.rgb() if self.mode == "colour" and self.hsv is not None else None


def _level_range(point: tuple | None, *, starts_at_zero: bool = False) -> LevelRange | None:
    if point is None or not isinstance(point[1], dict):
        return None
    limits = point[1]
    minimum = limits.get("min")
    maximum = limits.get("max")
    step = limits.get("step", 1)
    if not all(type(value) is int for value in (minimum, maximum, step)):
        return None
    if not (minimum == 0 if starts_at_zero else minimum > 0):
        return None
    if not 0 < step <= maximum - minimum:
        return None
    return LevelRange(point[0], minimum, maximum, step)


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
    temperature = points.get("temp_value_v2") or points.get("temp_value")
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

    return LampConfig(name.strip(), device_id, str(address), key, version, power[0],
                      mode[0] if mode else None, _level_range(level),
                      _level_range(temperature, starts_at_zero=True), color_point)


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


def _decode_color(value: object) -> ColorSetting | None:
    if not isinstance(value, str) or len(value) != 12:
        return None
    from tinytuya import BulbDevice

    try:
        hue, saturation, brightness = BulbDevice.hexvalue_to_hsv(value, "hsv16")
    except ValueError:
        return None
    if not all(0 <= channel <= 1 for channel in (hue, saturation, brightness)):
        return None
    return ColorSetting(round(hue * 360) % 360, round(saturation * 1000), round(brightness * 1000))


def _read_level(data: dict, level: LevelRange | None) -> int | None:
    if level is None:
        return None
    value = data.get(level.point)
    return value if type(value) is int and level.minimum <= value <= level.maximum else None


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
        color = _decode_color(data.get(config.color_point)) if config.color_point else None
        return LampStatus(
            data[config.power_point], mode if isinstance(mode, str) else None,
            _read_level(data, config.brightness), _read_level(data, config.temperature), color,
        )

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
        if not any(rgb):
            raise LampError("Choose a visible color, or use Turn off to darken the bulb.")
        from tinytuya import BulbDevice

        return self._set_encoded_color(BulbDevice.rgb_to_hexvalue(*rgb, "hsv16"))

    def set_hsv(self, color: ColorSetting) -> LampStatus:
        if not (0 <= color.hue < 360 and 0 <= color.saturation <= 1000 and 10 <= color.brightness <= 1000):
            raise LampError("Choose a valid hue, saturation, and brightness.")
        from tinytuya import BulbDevice

        encoded = BulbDevice.hsv_to_hexvalue(
            color.hue / 360, color.saturation / 1000, color.brightness / 1000, "hsv16",
        )
        return self._set_encoded_color(encoded)

    def _set_encoded_color(self, encoded: str) -> LampStatus:
        if not self.config.mode_point or not self.config.color_point:
            raise LampError("The selected bulb's export does not identify an RGB color control.")
        expected = _decode_color(encoded)
        status = self._set_light_mode("colour", {self.config.color_point: encoded})
        actual = status.hsv
        if actual is None or expected is None:
            raise LampError("The bulb did not report the requested color. Refresh to check its current state.")
        hue_diff = abs(actual.hue - expected.hue)
        if (expected.saturation > 0 and min(hue_diff, 360 - hue_diff) > 1
                or abs(actual.saturation - expected.saturation) > 2
                or abs(actual.brightness - expected.brightness) > 2):
            raise LampError("The bulb did not report the requested color. Refresh to check its current state.")
        return status

    def set_white(self, *, temperature: int | None = None, brightness: int | None = None) -> LampStatus:
        values = {}
        expected = {}
        for name, percent in (("temperature", temperature), ("brightness", brightness)):
            if percent is None:
                continue
            level = getattr(self.config, name)
            if level is None:
                raise LampError(f"The device export does not identify a white {name} control.")
            value = level.raw(percent)
            values[level.point] = value
            expected[name] = value
        status = self._set_light_mode("white", values)
        if any(getattr(status, name) != value for name, value in expected.items()):
            raise LampError("The bulb did not confirm the white settings. Refresh to check its state.")
        return status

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
