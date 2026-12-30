import os
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from water_buddy.graphics import character
from water_buddy.graphics.sprite_loader import (
    inspect_custom_sprites,
    load_animation_bank,
    resize_to_square,
)


class TestDripsyV2Character(unittest.TestCase):
    def test_normalize_hex_color(self):
        self.assertEqual(character.normalize_hex_color("#abc"), "#AABBCC")
        self.assertEqual(character.normalize_hex_color("4cc3f7"), "#4CC3F7")
        self.assertEqual(character.normalize_hex_color("not-a-color", "#123456"), "#123456")
        self.assertEqual(character.normalize_hex_color(None, "#123456"), "#123456")

    def test_all_animation_states_compute_and_render(self):
        for state in character.ANIMATION_STATES:
            pose = character.compute_pose(state, 0.35, hydration_ratio=0.65)
            self.assertIsNotNone(pose)
            img = character.render_character(size=96, color="#4CC3F7", pose=pose, accessory="leaf", supersample=2)
            self.assertEqual(img.size, (96, 96))
            self.assertEqual(img.mode, "RGBA")
            # Ensure character actually drew non-transparent pixels
            alpha_extrema = img.getchannel("A").getextrema()
            self.assertGreater(alpha_extrema[1], 200, f"State {state} rendered blank")

    def test_all_accessories_render_cleanly(self):
        for acc_id, _label in character.ACCESSORIES:
            img = character.draw_droplet(size=80, color="#4AD6B8", accessory=acc_id)
            self.assertEqual(img.size, (80, 80))
            self.assertEqual(img.mode, "RGBA")

    def test_tray_icon_states(self):
        for paused, quiet in ((False, False), (True, False), (False, True)):
            icon = character.render_tray_icon("#4CC3F7", size=64, progress=0.62, paused=paused, quiet=quiet)
            self.assertEqual(icon.size, (64, 64))
            self.assertEqual(icon.mode, "RGBA")

    def test_export_state_gif_creates_animated_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "happy.gif"
            character.export_state_gif("happy", out, size=80, accessory="crown")
            self.assertTrue(out.exists())
            with Image.open(out) as gif:
                self.assertTrue(getattr(gif, "is_animated", False))
                self.assertGreater(getattr(gif, "n_frames", 0), 4)

    def test_resize_to_square_smooth_vs_binary_alpha(self):
        src = Image.new("RGBA", (60, 40), (80, 180, 255, 100))
        bin_img = resize_to_square(src, 40, binary_alpha=True)
        smooth_img = resize_to_square(src, 40, binary_alpha=False)
        self.assertEqual(bin_img.size, (40, 40))
        self.assertEqual(smooth_img.size, (40, 40))
        # Binary thresholding turns alpha=100 into 0
        self.assertEqual(bin_img.getchannel("A").getpixel((20, 20)), 0)
        # Smooth alpha preserves intermediate translucency for Qt
        self.assertEqual(smooth_img.getchannel("A").getpixel((20, 20)), 100)

    def test_inspect_and_load_animation_bank_with_corrupt_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            idle_dir = Path(tmp) / "idle"
            idle_dir.mkdir()
            Image.new("RGBA", (32, 32), (10, 200, 255, 255)).save(idle_dir / "01.png")
            (idle_dir / "broken.png").write_bytes(b"not a real png")

            report = inspect_custom_sprites(tmp)
            self.assertTrue(report.exists)
            self.assertEqual(report.states["idle"].frame_count, 1)
            self.assertEqual(report.states["idle"].invalid_files, ("broken.png",))
            self.assertTrue(report.states["sleepy"].fallback_used)

            bank = load_animation_bank(
                {"character_source": "custom", "custom_sprites_path": tmp, "character_color": "#4CC3F7"},
                size=64,
                binary_alpha=False,
            )
            self.assertEqual(bank.source, "custom")
            self.assertEqual(len(bank.frames["idle"]), 1)
            self.assertGreater(len(bank.frames["sleepy"]), 1)
            self.assertEqual(len(bank.durations_ms["idle"]), 1)


if __name__ == "__main__":
    unittest.main()
