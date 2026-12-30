# Water Buddy v2 Design System

Implemented on `master` (`aa3c9011` base) across [theme.py](../water_buddy/ui/theme.py), [widgets.py](../water_buddy/ui/widgets.py), [control_center.py](../water_buddy/ui/control_center.py), [qt_overlay.py](../water_buddy/ui/qt_overlay.py), [overlay.py](../water_buddy/ui/overlay.py), and [settings.py](../water_buddy/ui/settings.py).

## Principles

- **Mode:** Operate (compact daily desktop utility preserving Dripsy 2.0 personality).
- **Neutral Dark & Light:** Replaced heavy navy-slate dark (`#0B1020`/`#162036`) and icy light (`#F2F6FB`) with true-neutral near-black (`#0C0C0D`/`#141416`) and neutral paper light (`#F6F6F7`/`#FFFFFF`). Zero gradients, zero resting shadows, zero glowing borders.
- **Color on data and state only:** Dynamic user-selected mascot accent (auto-adjusted for contrast via `_ensure_accent_contrast`) drives progress arcs, today's bar, and focus rings. Primary action buttons use inverted high-contrast neutral (`#F4F4F5` on dark, `#18181B` on light).
- **Native vector affordances:** Animated pill `ToggleSwitch` replaces broken blocky checkboxes; `ChevronComboBox`, `StepperSpinBox`, and `StepperTimeEdit` draw crisp `QPainter` chevrons visible on both dark and light surfaces; `NavButton` draws consistent `16px` outline vector icons.

## Color Tokens

| Role | Dark | Light |
| --- | --- | --- |
| Ground | `#0C0C0D` | `#F6F6F7` |
| Sidebar | `#0C0C0D` | `#FFFFFF` |
| Card surface | `#141416` | `#FFFFFF` |
| Raised / Active nav | `#1D1D20` | `#F0F0F2` |
| Input / Sunken track | `#09090A` | `#FAFAFB` |
| Card border | `#232327` | `#E4E4E7` |
| Control border | `#34343B` | `#D0D0D6` |
| Primary text | `#F4F4F5` | `#111113` |
| Secondary text | `#A8A8AE` | `#52525B` |
| Tertiary / meta text | `#8B8B92` | `#6B6B74` |
| Primary button | `#F4F4F5` / `#0C0C0D` | `#18181B` / `#FFFFFF` |
| Success | `#3FC07A` on `#12261B` | `#1F7A4D` on `#E7F7EE` |
| Warning | `#E5A93C` on `#282012` | `#9A5B0A` on `#FDF3E1` |
| Danger | `#E86B6B` on `#2A1517` | `#C42B34` on `#FDECEC` |

## Typography

Resolved offline from installed system fonts:
- **UI Sans:** `Segoe UI Variable Text` -> `Segoe UI Variable` -> `Inter` -> `Aptos` -> `Segoe UI`
- **Monospace (paths, sprite keys, logs only):** `Cascadia Mono` -> `Cascadia Code` -> `JetBrains Mono` -> `Consolas`
- **Scale:** `22px` page title, `28px`/`22px` tabular KPI figures (`tnum` on Qt 6.7+), `14px` card heading, `13px` body/controls/drink log rows, `12px` sentence-case labels/meta, `11px` floor.

## Upgraded Components

- `NavButton`: `16px` outline vector icons (`dashboard`, `schedule`, `mascot`, `history`, `diagnostics`), neutral active pill.
- `ToggleSwitch`: `36x20` animated pill toggle implementing `isChecked`, `setChecked`, `toggled`, `stateChanged`.
- `ChevronComboBox`, `StepperSpinBox`, `StepperTimeEdit`: Vector chevrons painted cleanly in both themes.
- `SegmentedControl`: Flat track selector for `7D / 14D / 30D` history ranges and the 8 Mascot Studio animation states.
- `HydrationRingWidget`: Thin `9px` flat arc with tabular `count / goal`, percentage, and ml readout.
- `HistoryBarChartWidget`: Square-cornered columns, horizontal gridlines, integer left Y ticks, dashed goal line, and hover tooltips.
- `ColorSwatchButton`: Rounded-square swatches with theme-aware selection ring (visible on both dark and light modes).
- `StatusPill`: Semantic pill used for pace, startup registration, and custom sprite state checklists.
