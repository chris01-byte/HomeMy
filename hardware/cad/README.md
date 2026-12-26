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

## Derived Parts

- [`lidar-window/`](lidar-window/README.md): the slotted acrylic LiDAR window
  ring "freie Sicht für Lidar" (STEP in the coordinates of `homemy.step`, flat
  development as DXF, drawing, and checks). It is a separate file; `homemy.step`
  is unchanged and does not contain this ring.
