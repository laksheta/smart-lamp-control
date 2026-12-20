# Smart Lamp Control

The goal is to turn on a BARDI 12W RGBWW smart bulb when an ESP32 detects motion using Wi-Fi Channel State Information (CSI). Tuya API Explorer provides the first manual check of the bulb's status and power controls.

![Diagram showing Tuya API Explorer reading and changing the power state of a linked BARDI smart bulb](visuals/overview.png)

*Concept diagram of the Tuya cloud test setup.*

## Status

**Prototype.** The bulb was linked in Tuya's Western America data center. API Explorer reported it was on, and the bulb turned off after an off command. TinyTuya discovered the bulb over Wi-Fi. Direct LAN control and the ESP32 motion trigger are pending.

## Project files

- [Tuya setup and API Explorer walkthrough](docs/tuya-setup.md)
- [Cloud, LAN, and motion-trigger validation](tests/README.md)
