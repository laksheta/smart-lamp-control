# Smart Lamp Control

The goal is to turn on a BARDI 12W RGBWW smart bulb when an ESP32 detects motion using Wi-Fi Channel State Information (CSI). Tuya API Explorer provides the first manual check of the bulb's status and power controls.

![Diagram showing Tuya API Explorer reading and changing the power state of a linked BARDI smart bulb](visuals/overview.png)

*Concept diagram of the Tuya cloud test setup.*

## Status

**Prototype.** Tuya API Explorer read the bulb's status and switched it off. TinyTuya switched the bulb off and back on over Wi-Fi, with a status readback after each command. Testing with internet access disconnected and triggering the bulb from the ESP32 are pending.

## Project files

- [Tuya setup and API Explorer walkthrough](docs/tuya-setup.md)
- [Cloud, LAN, and motion-trigger validation](tests/README.md)
