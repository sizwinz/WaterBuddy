# Step-by-Step Guide: Creating Custom AI Mascot Sprites & Animations From Your Photos

This guide will walk you step-by-step through transforming your own photo into a personalized animated desktop mascot for **Water Buddy** using modern AI image and video generation tools.

---

## Phase 1: Create Your Base Avatar (Image Generation)

To make your mascot look clean on your desktop, we need to convert your real-life photo into a 2D/3D cartoon or chibi character isolated against a solid background.

### Recommended Tools
* **ChatGPT Plus (DALL-E 3)**: Easiest for natural language descriptions and prompt adjustments.
* **Midjourney v6**: Best for artistic quality and character consistency (using `--cref`).
* **Leonardo.ai / Stable Diffusion**: Excellent free/freemium alternatives with background removal tools.

### Step 1: Analyze Your Photo Traits
Pick 3–4 defining visual traits from your photo (e.g., *brown curly hair, black framed glasses, blue hoodie, friendly smile*).

### Step 2: Generate the Base "Idle" Character
Use the following prompt structure in your AI tool of choice:

> **Master Avatar Prompt:**
> `"A full-body cute 3D chibi cartoon game mascot character of a person with [YOUR TRAITS: e.g., curly brown hair, black framed glasses, wearing a cozy teal hoodie and sneakers], holding a cute sparkling glass of water. Expressive large joyful eyes, friendly gentle smile, smooth Pixar-style 3D render, vibrant soft studio lighting. Full body shot, standing idle facing forward, completely isolated against a pure white background. Clean sharp edges, no shadows on the background, game asset sprite."`

*💡 **Pro Tip**: Requiring a **"pure white background"** or **"solid bright magenta (#FF00FF) background"** is crucial! It makes removing the background in Phase 3 effortless.*

---

## Phase 2: Generate the 6 Required Mascot Poses

Water Buddy uses 6 distinct animation states. In ChatGPT or Midjourney, ask the AI to modify the pose while keeping the character identity identical (in Midjourney, append `--cref [URL_OF_YOUR_BASE_IMAGE] --cw 100` to your prompts).

### 1. `idle` (Default Waiting State)
> **Prompt:** `"Same exact chibi character with [YOUR TRAITS], standing idle and looking forward with a calm, happy expression, blinking gently. Full body shot isolated on pure white background, game asset sprite."`

### 2. `reminder` (When It's Time to Drink!)
> **Prompt:** `"Same exact chibi character with [YOUR TRAITS], waving excitedly with one hand while holding up a large sparkling glass of water in the other hand, pointing at the viewer with an encouraging cheerful smile. Full body shot isolated on pure white background, game asset sprite."`

### 3. `happy` (Celebration After You Log a Drink!)
> **Prompt:** `"Same exact chibi character with [YOUR TRAITS], drinking water from the glass with closed cheerful eyes and rosy blushing cheeks, jumping with joy as tiny magical sparkles and water droplets float around them. Full body shot isolated on pure white background, game asset sprite."`

### 4. `sleepy` (During Snooze or Quiet Hours)
> **Prompt:** `"Same exact chibi character with [YOUR TRAITS], sitting down nodding off to sleep, yawning with eyes closed, a small blue 'Zzz' text bubble floating above their head. Full body cozy sleepy pose isolated on pure white background, game asset sprite."`

### 5. `in` (Slide-In Entrance from the Right Screen Edge)
> **Prompt:** `"Same exact chibi character with [YOUR TRAITS], leaning and peeking into the frame from the right side with a curious, energetic expression, stepping into the scene. Full body shot isolated on pure white background, game asset sprite."`

### 6. `out` (Slide-Out Exit Back to the Right Edge)
> **Prompt:** `"Same exact chibi character with [YOUR TRAITS], turning towards the right side and waving goodbye over their shoulder with a warm smile as they walk off-screen to the right. Full body shot isolated on pure white background, game asset sprite."`

---

## Phase 3: Animate Your Poses (Image-to-Video Generation)

To make your mascot feel truly alive when sliding in or celebrating, feed your static images into an **Image-to-Video AI tool**.

### Recommended Video AI Tools
* **Luma Dream Machine** (Free tier available, very smooth motion)
* **Runway Gen-3 Alpha / Gen-2** (Industry standard for image-to-video)
* **Kling AI / Pika Labs / Viggle AI** (Great for character animation and emotes)

### Step-by-Step Animation Prompts
Upload your generated static image for each pose and apply these motion prompts:

#### 🎬 For `in` (Slide-In Animation Sequence):
> **Motion Prompt:** `"The cute chibi character smoothly slides and jumps into view from off-screen on the right side, landing stably in the center with a joyful bouncy cheer and waving at the camera. High frame rate, smooth 3D game animation, solid white background remains completely static and unchanged."`

#### 🎬 For `out` (Slide-Out Exit Sequence):
> **Motion Prompt:** `"The cute chibi character happily waves goodbye to the camera, turns to the right, and smoothly walks and slides off-screen to the right side until completely out of view. Smooth 3D game exit animation, solid white background remains completely static and unchanged."`

#### 🎬 For `happy` (Drinking & Cheering Sequence):
> **Motion Prompt:** `"The chibi character takes a big refreshing gulp of water from their glass, wipes their mouth with a satisfied happy sigh, and does a little celebratory jump as shimmering sparkles pop around them. Solid white background remains static."`

#### 🎬 For `idle` (Subtle Breathing / Blinking Loop):
> **Motion Prompt:** `"Subtle idle loop animation: the chibi character stands in place, gently breathing up and down with subtle chest movement and blinking their eyes once every few seconds. No camera movement or zooming, solid white background remains static."`

---

## Phase 4: Background Removal & Exporting to Water Buddy

Water Buddy's custom engine supports both **Animated GIFs / WebPs** and **PNG Frame Sequences**.

### Step 1: Remove the Solid Background
Before dropping files into Water Buddy, you must remove the white/magenta background so your mascot floats transparently on your desktop:
* **Online (Free & Fast)**: Upload your images, GIFs, or videos to [Ezgif.com](https://ezgif.com/effects) (use the "Replace color with transparency" / Green Screen tool) or [Unscreen.com](https://www.unscreen.com/) (for videos/GIFs).
* **AI Background Removers**: Use [remove.bg](https://www.remove.bg/), Canva, or Adobe Free Background Remover for static PNGs.
* **CLI / Python**: Run `pip install rembg` and use `rembg i input.png output.png`.

### Step 2: Place Files in `assets/custom/`
Organize your transparent files into their corresponding folders inside `assets/custom/`:

```
assets/
└── custom/
    ├── in/
    │   ├── 001.png   <-- Option A: Sequence of PNG frames (001.png, 002.png...)
    │   └── OR in.gif <-- Option B: A single transparent animated GIF!
    ├── out/
    │   └── out.gif   <-- (Optional: if omitted, Water Buddy automatically plays in/ in reverse!)
    ├── idle/
    │   └── idle.gif  <-- Animated breathing/blinking GIF (or static PNG)
    ├── happy/
    │   └── happy.gif <-- Cheering/drinking animation
    ├── reminder/
    │   └── reminder.png <-- Alert pose
    └── sleepy/
        └── sleepy.png
```

### Step 3: Activate in Water Buddy
1. Right-click the droplet icon in your Windows system tray and open **Settings**.
2. Under **Display & Animation Mode**, change **Character Source** to **Custom AI Sprites**.
3. Verify the Folder path points to `assets/custom` and click **Save Settings**.
4. Your custom AI avatar is now live!
