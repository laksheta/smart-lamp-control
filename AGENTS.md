# Agent instructions

- Keep the root `README.md` short. Open with a brief description, embed an overview visual from `visuals/` immediately after the intro (with descriptive alt text; caption concept visuals and mockups), summarize current **Status**, and link key files under **Project files**. Put detailed setup or operating notes in `docs/` and link them from the root README.
- Keep detailed checks and measurements in [tests/README.md](tests/README.md). Record automated test, simulated GUI, LAN/cloud API, and physical bulb/ESP32 checks separately with date, setup, and observed outcome. Report which checks you ran and which remain pending.
- Keep decisions, measurements, blockers, and next steps inside the repository so future sessions never depend on external chat history.
- When finishing a task or milestone, follow `.agents/skills/verify-and-ship/SKILL.md` to run applicable checks, update `tests/README.md` and `README.md`, commit cleanly, and push completed work to the configured remote.
- Keep Git commits focused on one coherent change. Start the subject with an imperative verb, keep the first line short, and omit the trailing period. Add a blank line and body only when reasoning or trade-offs need explanation.

## Project-specific notes

- **Stack / target:** Python 3.10+ Windows desktop app (`app/main.py`, `app/launch.pyw`) using TinyTuya (protocol 3.5) over local LAN for a BARDI 12W RGBWW smart bulb; planned ESP32 Wi-Fi CSI motion trigger.
- **Run / build:** `py -m pip install -r app\requirements.txt` then `py app\main.py`.
- **Test / verify:** `py -m unittest discover -s app -v`.
- **Constraints / gotchas:** Never commit `devices.json` or Tuya local keys/credentials. Confirm target bulb ID before sending live LAN commands when multiple devices exist in the export.
