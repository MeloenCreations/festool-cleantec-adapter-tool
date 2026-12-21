# Binary STL and OpenSCAD Nightly Manifold Backend

We generate paid **Production Files** as binary STL (`--export-format=binstl`) using `openscad-nightly` (`--backend=manifold` with `QT_QPA_PLATFORM=offscreen`) in Debian-slim Docker rather than Debian stable's CGAL-only `openscad` (`2021.01`) or OpenSCAD 3MF export.

## Considered Options

- **Debian stable OpenSCAD `2021.01` (CGAL)**: Single-threaded Nef polyhedra take ~36 s for straight adapters and multi-minute/OOM durations for bent `hull()` adapters at `facet = 0.25`; Manifold delivers ~10×–100× speedups via oneTBB.
- **OpenSCAD `.3mf` export**: Produces geometry-only 3MF without Bambu Studio `project_settings.config`, H2D printer presets, or PETG/perimeter profiles, triggering "geometry data only" dialogs with no workflow benefit over binary STL.

## Consequences

- Manifold replaces CGAL's `Simple: yes` log line with `Top level object is a 3D object (manifold): Status: NoError`, so test and worker validation must accept either backend's manifold indicator plus binary STL header/triangle verification.
