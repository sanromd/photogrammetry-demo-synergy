# Scene contract (`scene.json`)

Each scene module in `scenes/` has `export(blend_path, json_path)`. It saves the .blend (with an empty named `SubjectCentre`) and writes `scene.json`. The capture, fusion, and render stages read only this file for scene-specific values, so a new scene needs no code changes in `scripts/`.

| Key | Type | Used by | Meaning |
| --- | --- | --- | --- |
| `name` | string | all | Scene name. |
| `subject_centre` | [x, y, z] | 02, 04 | Centre of the action; the wide capture rings and the ragged crop edge are centred on it. |
| `fine_region` | list of [x, y, z, r] | fusion | Spheres that get fine voxels; also the natural centres for close capture rings. |
| `camera_zone` | {min, max} | 02 | Box the capture cameras must stand in (for example, inside the garden walls). |
| `crop_box` | {min, max} | fusion, 04 | Points outside this box are dropped. |
| `fly_keys` | list of [t, [x, y, z], [x, y, z]] | 04 | Fly-through keys: time fraction (0 to 1), camera position, look-at and focus point. Catmull-Rom between keys. |

Units: metres, scene frame, z up. Stage 2 also drops a shot when the camera is inside an object or an object is less than 0.4 m in front of the lens (Blender ray cast).
