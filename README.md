# Smart Lamp Control

A project to read and switch a BARDI 12W RGBWW smart bulb from a computer. The first prototype uses Tuya API Explorer to verify the bulb's status and power controls.

![Diagram showing Tuya API Explorer reading and changing the power state of a linked BARDI smart bulb](visuals/overview.png)

*Concept diagram of the Tuya cloud test setup.*

## Status

The bulb was linked in Tuya's Western America data center. API Explorer reported it was on, and the bulb turned off after an off command. A full off/on round trip with status readback is the first remaining check. A standalone controller is still planned.

## Project files

- [Validation plan and results](tests/README.md)
