"""Automated unit test suite for Water Buddy package and sprite loader."""
import os
import sys
import tempfile
import unittest
from PIL import Image

# Ensure project root is in sys.path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from water_buddy.graphics.sprite_loader import load_animation_frames
from water_buddy.services import data as datamod


class TestWaterBuddy(unittest.TestCase):
    def test_default_sprite_loading(self):
        cfg = {"character_source": "default", "character_color": "#5DC2E8"}
        frames = load_animation_frames(cfg, size=100)
        for state in ["in", "out", "idle", "happy", "sleepy", "reminder"]:
            self.assertIn(state, frames)
            self.assertGreater(len(frames[state]), 0)
            self.assertEqual(frames[state][0].size, (100, 100))
            self.assertEqual(frames[state][0].mode, "RGBA")

    def test_custom_sprite_loading_and_fallback(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            in_dir = os.path.join(tmpdir, "in")
            os.makedirs(in_dir)
            # Create two dummy PNG frames
            img1 = Image.new("RGBA", (50, 50), (255, 0, 0, 255))
            img2 = Image.new("RGBA", (50, 50), (0, 255, 0, 255))
            img1.save(os.path.join(in_dir, "01.png"))
            img2.save(os.path.join(in_dir, "02.png"))

            cfg = {
                "character_source": "custom",
                "custom_sprites_path": tmpdir
            }
            frames = load_animation_frames(cfg, size=140)
            self.assertEqual(len(frames["in"]), 2)
            self.assertEqual(frames["in"][0].size, (140, 140))
            # Verify 'out' reversed fallback from 'in' when out folder is missing
            self.assertEqual(len(frames["out"]), 2)

    def test_data_logging_custom_amount(self):
        before = datamod.get_today_count()
        new_count = datamod.log_drink(2)
        self.assertEqual(new_count, before + 2)


if __name__ == "__main__":
    unittest.main()
