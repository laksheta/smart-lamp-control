# Validation plan and results

[Project overview](../README.md)

## First milestone

Use Tuya API Explorer to switch one linked bulb off and back on, then confirm the physical bulb and reported power state agree after each command.

### Setup

Use a BARDI 12W RGBWW bulb linked from Smart Life to the Tuya cloud project. Select the Western America data center and the linked bulb's device ID in API Explorer.

| Check | Expected result | Actual result |
| --- | --- | --- |
| Run **Get Device Status** while the bulb is on. | The request returns success and `switch_led` is `true`. | Passed in the prior project session. The returned status showed `switch_led: true`. |
| In **IoT Core → Send Commands**, send `{"commands":[{"code":"switch_led","value":false}]}`. | The lamp goes dark. | Passed in the prior project session. The user confirmed the bulb turned off. |
| Run **Get Device Status** again. | The request returns success and `switch_led` is `false`. | Pending. |
| Send the same command with `value` set to `true`, then run **Get Device Status** again. | The bulb lights up and `switch_led` is `true`. | Pending. |

The status read was a Tuya cloud API check. The off result was a physical observation reported by the user. The prior checks came from the [Smart Lamp Control Methods chat](https://chatgpt.com/c/6b2014b7-09b0-83ec-b937-c4a09d335f45) and were recorded here without rerunning them.
