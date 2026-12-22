# Shared point-cloud format

All dense backends (OpenMVS, COLMAP PatchMatch) and the sparse SfM cloud are written in one format, so the render stage and the experiments read them the same way. Writer and reader: `scripts/common.py` (`write_cloud_ply`, `read_cloud_ply`).

File: PLY, `format binary_little_endian 1.0`, one element `vertex`.

| Property | Type | Required | Meaning |
| --- | --- | --- | --- |
| `x`, `y`, `z` | float | yes | Position in metres, in the scene frame (z up), after Sim3 alignment of the SfM model to the ground-truth cameras. |
| `red`, `green`, `blue` | uchar | yes | sRGB colour, mean of the image colours that voted for the point. |
| `views` | ushort | yes | Number of depth maps that agree on the point (each map votes once per voxel). For the sparse cloud: SfM track length. |
| `conf` | float | no | Mean depth confidence of the votes (OpenMVS confidence; 1 where a backend gives none). |
| `size` | float | no | Voxel edge in metres (fine or coarse). The renderer can size squares from it. |
| `nx`, `ny`, `nz` | float | no | Unit normal. Not written yet; reserved for 3DGS initialisation. |

Fusion rules (`scripts/fuse_depthmaps.py`): fine voxels (default 2 mm) inside the scene's `fine_region` spheres, coarse voxels (default 12 mm) elsewhere; points outside `crop_box` are dropped; a voxel is kept when at least `--min-views` maps vote for it (default 2). The renderer then filters by `views` (demo: at least 10).

Because both backends use this one fusion, a threshold such as `views >= 10` means the same for OpenMVS and PatchMatch.
