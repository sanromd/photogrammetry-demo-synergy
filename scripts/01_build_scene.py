"""Build a scene from scenes/<name>.py and write the .blend plus the scene contract (scene.json).

Run:  python 01_build_scene.py NAME OUT.blend OUT.json
NAME is a module in scenes/ that has export(blend_path, json_path), for example cat_garden.
"""
import importlib, os, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "scenes"))
name, blend, js = sys.argv[1:4]
if os.path.exists(blend) and os.path.exists(js):
    print(f"exists: {blend}"); sys.exit(0)
importlib.import_module(name).export(blend, js)
print(f"wrote {blend} and {js}")
