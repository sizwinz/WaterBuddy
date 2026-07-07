"""
Water Buddy (Dripsy) - Root Application Launcher
"""
import sys
import os

# Ensure the project root is in sys.path for clean package imports
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from water_buddy.main import WaterBuddyApp

def main():
    app = WaterBuddyApp()
    app.run()

if __name__ == "__main__":
    main()
