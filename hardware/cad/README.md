# HomeMy CAD

[`homemy.step`](homemy.step) is the HomeMy STEP model supplied as
`HomeMY_V2.step.zip`. The original `HomeMY_V2.step` was renamed without changing its
contents. macOS archive metadata is not included.

The model is stored with Git LFS because it exceeds GitHub's regular Git file
size limit. Install Git LFS before cloning, or fetch the model in an existing
checkout:

```sh
git lfs install
git lfs pull
```

- File size: 119,756,801 bytes.
- SHA-256: `46d2ce68e5f2d179f7abac3a7a173e5e476d11da2bdcd0452cb6fbc11e6db7c6`.
- Import checks: ZIP CRC and STEP opening/closing markers passed. CAD geometry
  validation was not performed.

The bell in this model is V2. Its narrowed replacement is in
[`hardware/bell/`](../bell/README.md).

## Newer Export

[`export-2026-11-20/Roboter_HomeMY.step`](export-2026-11-20/Roboter_HomeMY.step) is the
owner's newest export of the whole robot, of 2026-11-20, 18:13. It is a normal Git file,
no Git LFS needed. Until 2026-12-26 it lay only in the repository of Amadeus
(`CAD_usdz Datei/` on `main`).
Compared body by body with V2: every remaining body has the same name and the same
place. Gone are the old arm draft (42 bodies) and six wheel screws; new is the LiDAR
window ring as a closed body. The arm of today is in `chris01-byte/roboterarm-robstride`.

- File size: 40,035,419 bytes.
- SHA-256: `867b65a9150838198be78d96ecee93362a794e50de33a21a3735b6e3bce2336a`.

## Derived Parts

- [`lidar-window/`](lidar-window/README.md): the slotted acrylic LiDAR window
  ring "freie Sicht für Lidar" (STEP in the coordinates of `homemy.step`, flat
  development as DXF, drawing, and checks). It is a separate file; `homemy.step`
  is unchanged and does not contain this ring.
