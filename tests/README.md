# Validation plan and results

[Project overview](../README.md)

## Tuya cloud control

Use Tuya API Explorer to switch one linked bulb off and back on, then confirm the physical bulb and reported power state agree after each command.

### Setup

Use a BARDI 12W RGBWW bulb linked from Smart Life to the Tuya cloud project in Western America. The [Tuya setup walkthrough](../docs/tuya-setup.md) has the portal links, project settings, and exact API Explorer steps.

| Check | Expected result | Actual result |
| --- | --- | --- |
| Run **Get Device Status** while the bulb is on. | The request returns success and `switch_led` is `true`. | Passed in the prior project session. The returned status showed `switch_led: true`. |
| In **IoT Core → Send Commands**, send `{"commands":[{"code":"switch_led","value":false}]}`. | The lamp goes dark. | Passed in the prior project session. The user confirmed the bulb turned off. |
| Run **Get Device Status** again. | The request returns success and `switch_led` is `false`. | Pending. |
| Send the same command with `value` set to `true`, then run **Get Device Status** again. | The bulb lights up and `switch_led` is `true`. | Pending. |

The status read was a Tuya cloud API check. The off result was a physical observation reported by the user. The prior checks came from the [Smart Lamp Control Methods chat](https://chatgpt.com/c/6b2014b7-09b0-83ec-b937-c4a09d335f45) and were recorded here without rerunning them.

## Direct LAN control

Run the checks from a computer on the same Wi-Fi network as the bulb. Confirm the target bulb before issuing a power command, since a scan can return more than one device.

| Check | Expected result | Actual result |
| --- | --- | --- |
| Scan the LAN with TinyTuya. | The target bulb appears in the scan. | The earlier scan detected the BARDI bulb and reported Tuya protocol 3.5. |
| Read the bulb's status and switch it off and back on over the LAN. | The reported power state matches the physical bulb after each command. | Pending. The earlier TinyTuya setup encountered Tuya error `1106` during cloud device lookup. |
| Repeat the status and power check with Internet access disconnected and the local Wi-Fi network active. | The bulb still responds and its reported state matches the physical state. | Pending. |

## ESP32 motion trigger

Start with the bulb off and the ESP32 motion detector running. Observe the lamp during a 30-second no-motion check, then walk through the monitored area once and record the detector event, command result, and observed lamp state.

| Check | Expected result | Actual result |
| --- | --- | --- |
| Keep the monitored area still for 30 seconds. | The bulb stays off. | Pending. |
| Walk through the monitored area. | The detector emits a motion event and the bulb turns on without a manual app command. | Pending. |
