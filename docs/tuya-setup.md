# Tuya setup for the BARDI bulb

This guide records how the BARDI Light Bulb 12W RGBWW was linked from Smart Life and controlled through Tuya API Explorer.

- [Tuya Cloud Projects](https://platform.tuya.com/cloud/)
- [Tuya API Explorer for Western America](https://us.platform.tuya.com/cloud/explorer)
- [Project overview](../README.md)

## Open the cloud project

In **Tuya Cloud Projects**, go to **Cloud → Development → My Cloud Projects** and open the project that lists the BARDI bulb. If you are setting it up from scratch, choose **Create Cloud Project**. Use these settings. [Tuya Smart Home project guide](https://developer.tuya.com/en/docs/iot/Platform_Configuration_smarthome?id=Kamcgamwoevrx)

| Setting | Value for this setup |
| --- | --- |
| Industry | Smart Home |
| Development Method | Smart Home |
| Data Center | Western America Data Center |
| API services used | Smart Home Basic Service for the status check and IoT Core for the power command |

The Smart Life account used here failed to link in Singapore and linked successfully in Western America. Select **Western America** in both the project's **Devices** tab and API Explorer. For a different Smart Life account, check the account region under **Me → Settings → Account and Security → Region** and choose its corresponding data center. [Tuya's guidance on account regions](https://developer.tuya.com/en/docs/iot/Home_Assistant_Integration?id=Kamcjcbvk2mu8)

## Link the BARDI bulb from Smart Life

1. Confirm the bulb is online in Smart Life. Use the Smart Life account that already controls it.
2. In the Tuya project, select **Devices → Link App Account → Add App Account → Tuya App Account Authorization** to open the QR code.
3. On the phone, open **Smart Life → Me**, tap the scan icon, scan the QR code, and confirm.
4. Back in Tuya, choose **Custom Link** and confirm. In **Manage Devices**, find the online **BARDI Light Bulb 12W RGBWW** and select **Link** for that row. If Tuya offers a device permission setting, choose the option that allows control.
5. Return to **Devices → All Devices**. Confirm that the BARDI bulb appears as **Online** and copy its **Device ID** from that row for the API requests.

[Tuya device-linking guide](https://developer.tuya.com/en/docs/iot/link-devices?id=Ka471nu1sfmkl)

## Read the bulb state in API Explorer

1. In the project, go to **Service API → Smart Home Basic Service → Debug**. You can also open [Tuya API Explorer](https://us.platform.tuya.com/cloud/explorer) and select your project.
2. Keep **Western America** selected. Under **Smart Home Basic Service**, search for **Device Status** and open **Get Device Status**.
3. Paste the Device ID from **All Devices** into `device_id` and click **Submit Request**.
4. In **Response**, look for `"success": true` and the `switch_led` entry. Its value is `true` when the bulb is on and `false` when it is off.

The recorded status response showed `switch_led: true` and `work_mode: white`.

## Switch the bulb in API Explorer

1. Select **IoT Core → Send commands**. Keep the same project, data center, and Device ID.
2. Under **Body → Switch to Code**, paste this request to turn the bulb off.

   ```json
   {
     "commands": [
       { "code": "switch_led", "value": false }
     ]
   }
   ```

3. Click **Submit Request** and observe the bulb. Run **Get Device Status** again to check that `switch_led` changed to `false`.
4. To turn the bulb back on, submit the same request with `"value": true` and check that the bulb lights up and the returned state is `true`.

The off command turned the physical bulb off during the original session. See the [validation notes](../tests/README.md#tuya-cloud-control) for recorded results and remaining readback checks. [Tuya's API Explorer example](https://developer.tuya.com/en/docs/iot/Cloud_development_project_debugging-virtual_device?id=Kal4mjrurokdi)

## Reuse the project for TinyTuya

For the LAN test, use the same working cloud project to obtain the bulb's local key. Open **Overview → Authorization Key** for that project's Access ID and Access Secret. In TinyTuya's setup wizard, select `us` for Western America and use the Device ID from **All Devices**. The earlier wizard setup was saved with `sg`. Keep the generated `devices.json` and `tinytuya.json` local. [TinyTuya setup guide](https://pypi.org/project/tinytuya/1.21.2/)

## Test power over the LAN

Run these commands from the folder containing the wizard's `devices.json`. Use the name of the bulb that returned a live status in the wizard. The BARDI Light Bulb 12W RGBWW tested here uses Tuya protocol 3.5 and data point (DPS) `20` for power.

```cmd
py -m tinytuya get --name "BARDI Light Bulb 12W RGBWW" --version 3.5 --dps 20
```

The status command returned `true` while the bulb was on. To verify switching, run the commands below and check that the bulb goes dark with a `false` readback, then lights up with a `true` readback.

```cmd
py -m tinytuya off --name "BARDI Light Bulb 12W RGBWW" --version 3.5 --dps 20
py -m tinytuya get --name "BARDI Light Bulb 12W RGBWW" --version 3.5 --dps 20
py -m tinytuya on --name "BARDI Light Bulb 12W RGBWW" --version 3.5 --dps 20
py -m tinytuya get --name "BARDI Light Bulb 12W RGBWW" --version 3.5 --dps 20
```

See the [LAN test results](../tests/README.md#direct-lan-control).
