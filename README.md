# Water Buddy 💧

A customizable, animated desktop hydration companion ("Dripsy") that floats on your desktop, reminds you to drink water on a smart schedule, and supports **Custom AI-Generated Avatars**!

---

## ✨ Features

- **🎨 Two Display Modes**:
  - **Slide-in Overlay (Default)**: Keeps your screen clean while you work. When a reminder is due, your buddy slides smoothly onto the screen, delivers a reminder popup, celebrates when you drink, and slides back out.
  - **Always-on-Top Desktop Pet**: Stays permanently visible on your screen like a Shimeji companion. When you snooze a reminder, your pet actually takes a nap (`sleepy` animation) on your desktop until the next timer finishes!
- **🤖 Custom AI Sprites Engine**: Switch from default vector graphics to your own custom animated GIFs or sprite sequences! Bring any AI-generated character to life with dedicated animations for entrance (`in`), exit (`out`), drinking (`happy`), snoozing (`sleepy`), idle, and reminding.
- **⏱️ Live System Tray Countdown**: Never guess if your snooze timer is running! Right-click or hover over the Water Buddy icon in your Windows taskbar to see a real-time countdown tracker (e.g., `⏱ Next Reminder: in 14m 20s (at 3:45 PM)`).
- **🔥 Daily Goals & Streak Tracking**: Track daily glass goals (default 8 glasses). Each successful day builds your consecutive streak badge (stored locally).
- **🌙 Smart Scheduling**:
  - **Quiet Hours**: No notifications overnight (default 23:00–07:00), fully customizable.
  - **Auto-Snooze**: Unanswered popups automatically snooze after 2 minutes so they don't block your screen.
  - **Pause Today**: One-click silence from the system tray for when you're in a presentation or meeting.
- **🚀 Zero-Configuration Startup**: Option to launch silently with Windows boot via user registry (no admin rights required).
- **🔒 100% Offline & Private**: Built with Python and Tkinter/Pillow. No external data tracking or cloud dependencies.

---

## 🛠️ Installation & Setup

### Requirements
- **Windows 10/11** (recommended for true transparent canvas keying via `-transparentcolor`).
- **Python 3.10+**

### Quick Start
1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/WaterBuddy.git
   cd WaterBuddy
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the app:
   ```bash
   python main.py
   ```
   *(Note: The first run automatically generates `config.json` and `stats.json` in the root directory to store your personal settings and drink history).*

### Running Silently in Background
To run Water Buddy without keeping a terminal console window open, use `pythonw`:
```bash
pythonw main.py
```

---

## 🎮 Custom AI Sprites Mode

Want to replace the default vector droplet with your own anime mascot, 3D robot, or pet? Water Buddy includes a dedicated custom asset loader!

1. Check out our step-by-step AI prompt engineering guide in **[`assets/custom/AI_PROMPTS_GUIDE.md`](assets/custom/AI_PROMPTS_GUIDE.md)** for Midjourney, DALL-E 3, Luma Dream Machine, and Kling AI.
2. Place your animated GIFs or sequence frames into the appropriate folders inside `assets/custom/`:
   ```
   assets/custom/
     ├── in/        # Slides onto screen
     ├── out/       # Slides off screen
     ├── idle/      # Floating / blinking loop
     ├── happy/     # Drinking celebration (+1 / +2 glasses)
     ├── sleepy/    # Snoozed / sleeping animation
     └── reminder/  # Hydration alert loop
   ```
3. **Automated Optimization**: Need to resize heavy GIFs or clean up transparent backgrounds? Run our bundled optimizer utility:
   ```bash
   python assets/custom/optimize_sprites.py
   ```
4. Open **Settings** from the tray icon or right-click menu, select **Custom AI Sprites**, and click **Save**!

---

## 📁 Project Architecture

```
WaterBuddy/
  ├── main.py                     # Root entry point
  ├── requirements.txt            # Package dependencies (Pillow, pystray)
  ├── config.example.json         # Example configuration schema
  ├── water_buddy/
  │     ├── main.py               # App lifecycle, tray icon menu, countdown tracker
  │     ├── ui/
  │     │     ├── overlay.py      # Character animation loop, dragging, speech bubbles
  │     │     └── settings.py     # Settings window UI & validation
  │     ├── graphics/
  │     │     ├── character.py    # Runtime procedural Pillow vector renderer
  │     │     └── sprite_loader.py# Custom sprite / GIF frame extraction & keying
  │     └── services/
  │           ├── config.py       # Config JSON file management
  │           ├── data.py         # Daily drink stats & streak calculator
  │           └── startup.py      # Windows Run registry integration
  └── assets/custom/              # Sample AI sprites & optimization tools
```

---

## 🧪 Running Tests
Water Buddy includes unit test coverage for hydration stat logging, streak calculations, and configuration file I/O:
```bash
python -m unittest discover -s tests
```

---

## 📄 License
This project is licensed under the MIT License - see the [`LICENSE`](LICENSE) file for details.
