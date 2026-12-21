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

Test setup on 2026-12-20 used TinyTuya 1.21.2 on Windows with the computer and BARDI bulb on the same local network. Confirm the target bulb before issuing a power command, since more than one bulb can appear in the export. Use the [TinyTuya LAN commands](../docs/tuya-setup.md#test-power-over-the-lan).

| Check | Expected result | Actual result |
| --- | --- | --- |
| Run the TinyTuya wizard for Western America and poll the LAN. | The target bulb appears in the scan and reports its status. | Passed. The wizard discovered the BARDI bulb and showed it was on. |
| Read power on DPS `20` from the Windows computer. | The bulb replies over the LAN with a Boolean power value. | Passed. An independent TinyTuya CLI check using protocol 3.5 returned `true`. |
| Switch the bulb off and back on over the LAN. | The reported power state matches the physical bulb after each command. | Passed on 2026-12-21. The off command and readback returned `false`. The on command and a separate readback returned `true`. The user confirmed the bulb switched successfully. |
| Repeat the status and power check with Internet access disconnected and the local Wi-Fi network active. | The bulb still responds and its reported state matches the physical state. | Pending. |

## Windows desktop app

Run the automated adapter tests from the repository root.

```cmd
py -m unittest discover -s app -v
```

| Check | Result |
| --- | --- |
| Export parsing, power and light readback, HSV encoding, and error handling | Fifteen automated tests passed with simulated device replies. |
| Move the spectrum tracks and switch editor tabs before selecting Apply | Passed with a simulated lamp. Moving the controls updated the preview without sending commands. Power, white controls, color controls, and connection errors also passed in the scripted Windows GUI check. |
| Adjust white temperature and brightness, apply an independent hue, saturation, and color brightness, then return to white | Passed on 2026-12-21 over the LAN from the desktop app. The BARDI bulb reported the requested white and color settings. The original white settings and saved color were restored after the check. |
| Switch power from the desktop app on the physical bulb | Pending. Power switching was verified separately with the TinyTuya CLI. |

## ESP32 motion trigger

Start with the bulb off and the ESP32 motion detector running. Observe the lamp during a 30-second no-motion check, then walk through the monitored area once and record the detector event, command result, and observed lamp state.

| Check | Expected result | Actual result |
| --- | --- | --- |
| Keep the monitored area still for 30 seconds. | The bulb stays off. | Pending. |
| Walk through the monitored area. | The detector emits a motion event and the bulb turns on without a manual app command. | Pending. |
