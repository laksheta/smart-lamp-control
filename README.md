# Smart Lamp Control

The goal is to turn on a BARDI 12W RGBWW smart bulb when an ESP32 detects motion using Wi-Fi Channel State Information (CSI). Tuya API Explorer provides the first manual check of the bulb's status and power controls.

![Diagram showing Tuya API Explorer reading and changing the power state of a linked BARDI smart bulb](visuals/overview.png)

*Concept diagram of the Tuya cloud test setup.*

## Status

**Prototype.** TinyTuya switched the bulb off and back on over Wi-Fi, with a status readback after each command. The Windows app confirmed changes to white temperature, white brightness, and RGB color over the LAN. Testing without internet access and the ESP32 motion trigger are pending.

## Run the Windows app

From this repo, install the dependency once and launch the app with Python 3.10 or later.

```cmd
py -m pip install -r app\requirements.txt
py app\main.py
```

After setup, double-click [app/launch.pyw](app/launch.pyw) in File Explorer. The app opens `devices.json` from your Windows user folder. Use **Setup → Open device file…** if the TinyTuya wizard saved it elsewhere.

While the bulb is on, choose **White** for warm-to-cool temperature and brightness. Choose **Color** for hue, saturation, and brightness. Drag or click the spectrum tracks, or focus a track and use the arrow keys. The preview updates as you adjust it. Select **Apply** to send the settings and read them back from the bulb.

If the bulb's IP address changes, poll local devices again in the TinyTuya wizard and select **Setup → Reload devices**. See the [Tuya setup walkthrough](docs/tuya-setup.md#reuse-the-project-for-tinytuya) if you need to create the device file.

## Project files

- [Tuya setup and API Explorer walkthrough](docs/tuya-setup.md)
- [Cloud, LAN, and motion-trigger validation](tests/README.md)

---

**Created by** kl · [krishnalaksheta@gmail.com](mailto:krishnalaksheta@gmail.com)  
**Generated with** AI: Codex (OpenAI), Gemini (Google)
