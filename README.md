<p align="center">
  <img src="assets/branding/logo.png" width="112" alt="Water Buddy logo" />
</p>

<h1 align="center">Water Buddy</h1>

<p align="center">
  An offline desktop hydration companion starring <strong>Dripsy</strong>, with live hydration tracking, smart scheduling, and a dual-theme Control Center.
</p>

<p align="center">
  <img src="assets/screenshots/dripsy_2_showcase.png" width="760" alt="Dripsy 2.0 Animation and Accessory Showcase" />
</p>

## Highlights

- **Procedural Mascot Engine**: Smooth anti-aliased vector character with 8 animation states, internal hydration fill, 7 palettes, and 6 swappable accessories.
- **Native Translucent Overlay**: True 32-bit RGBA desktop pet and slide-in reminder popup with automatic Tkinter fallback when PySide6 is unavailable.
- **Dual-Theme Control Center**: Neutral dark and light modes with live intake ring, 7/14/30-day trend charts, schedule controls, Mascot Studio, and diagnostics.
- **Custom Sprite Support**: Drop in your own animated GIFs or PNG sequences per state, with automatic validation and fallback to Dripsy.
- **Smart Scheduling**: Quiet hours, auto-snooze, midnight pause expiry, active streak protection, and synthesized local reminder sounds.
- **100% Local & Private**: Zero accounts, zero telemetry, and atomic local JSON storage with automatic backup recovery.

## Preview

<table>
  <tr>
    <td align="center" width="46%">
      <img src="assets/screenshots/dripsy_demo.gif" width="320" alt="Water Buddy live reminder demo" /><br />
      <sub>Live demo</sub>
    </td>
    <td align="center" width="54%">
      <img src="assets/screenshots/reminder_popup.png" width="100%" alt="Floating reminder popup" /><br />
      <sub>Reminder overlay</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="assets/screenshots/dashboard.png" width="100%" alt="Overview in Dark Mode" /><br />
      <sub>Overview (Dark)</sub>
    </td>
    <td align="center" width="50%">
      <img src="assets/screenshots/dashboard_light.png" width="100%" alt="Overview in Light Mode" /><br />
      <sub>Overview (Light)</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="assets/screenshots/mascot_studio.png" width="100%" alt="Mascot Studio in Dark Mode" /><br />
      <sub>Mascot Studio (Dark)</sub>
    </td>
    <td align="center" width="50%">
      <img src="assets/screenshots/mascot_studio_light.png" width="100%" alt="Mascot Studio in Light Mode" /><br />
      <sub>Mascot Studio (Light)</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="assets/screenshots/schedule.png" width="100%" alt="Schedule in Dark Mode" /><br />
      <sub>Schedule (Dark)</sub>
    </td>
    <td align="center" width="50%">
      <img src="assets/screenshots/schedule_light.png" width="100%" alt="Schedule in Light Mode" /><br />
      <sub>Schedule (Light)</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="assets/screenshots/history.png" width="100%" alt="History in Dark Mode" /><br />
      <sub>History (Dark)</sub>
    </td>
    <td align="center" width="50%">
      <img src="assets/screenshots/history_light.png" width="100%" alt="History in Light Mode" /><br />
      <sub>History (Light)</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="assets/screenshots/diagnostics.png" width="760" alt="System Diagnostics" /><br />
  <sub>Diagnostics</sub>
</p>

## Installation

### Prebuilt Binary (Windows)

Download the latest executable from [GitHub Releases](https://github.com/sizwinz/WaterBuddy/releases) and run it directly. No Python installation is required.

### Run from Source

Requires **Python 3.10+**. Windows 10/11 is recommended; macOS and Linux are supported via PySide6.

```bash
git clone https://github.com/sizwinz/WaterBuddy.git
cd WaterBuddy
pip install -r requirements.txt
python main.py
```

To run silently without a console window on Windows:

```bash
pythonw main.py
```

## CLI Options

| Flag | Description |
| --- | --- |
| `--ui {auto,qt,tk}` | Select UI backend (`auto` prefers PySide6 Qt) |
| `--reset-position` | Reset the mascot overlay to the bottom-right corner |
| `--diagnostics` | Print runtime diagnostics as JSON and exit |
| `--export-assets DIR` | Export Dripsy animated GIFs and showcase sheet to `DIR` |
| `--version` | Print version and exit |

## Custom Sprites

Place animated GIFs or PNG frame sequences in `assets/custom/{in,out,idle,happy,sleepy,reminder}/` and switch to **Custom AI Sprites / GIFs** in **Mascot Studio**. See [`docs/CUSTOM_SPRITES.md`](docs/CUSTOM_SPRITES.md) for generation prompts, and optionally optimize heavy GIFs with `python scripts/optimize_sprites.py`.

## Data Locations

| Platform | Configuration & Stats | Logs |
| --- | --- | --- |
| Windows | `%APPDATA%/WaterBuddy/` | `%LOCALAPPDATA%/WaterBuddy/logs/waterbuddy.log` |
| macOS | `~/Library/Application Support/WaterBuddy/` | `~/Library/Caches/WaterBuddy/logs/waterbuddy.log` |
| Linux | `$XDG_CONFIG_HOME/WaterBuddy/` | `$XDG_STATE_HOME/WaterBuddy/logs/waterbuddy.log` |

Legacy root-level `config.json` and `stats.json` files are migrated automatically on first launch.

## Development

```bash
python -m unittest discover -s tests -v
```

Tests run against isolated temporary directories and never modify local user data. Visual tokens and component guidelines live in [`docs/DESIGN.md`](docs/DESIGN.md). Release notes are published on the [Releases](https://github.com/sizwinz/WaterBuddy/releases) page.

## License

MIT. See [`LICENSE`](LICENSE) for details.
