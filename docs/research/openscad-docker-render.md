# Headless OpenSCAD STL/3MF Rendering & Docker Packaging

**Ticket:** Wayfinder Research #10 — Vacuum Adapter Shop (`apps.meloencreations.com/vacuum`: Dockerized Python FastAPI + SQLite + OpenSCAD worker)  
**Target Codebase Analyzed:**
- `/home/user/vacuum-adapter/festool-cleantec-adapter-tool/generate.py`
- `/home/user/vacuum-adapter/festool-cleantec-adapter-tool/scad/cleantec_adapter.scad`

---

## Executive Summary & Recommendations

1. **Use Binary STL (`--export-format=binstl`) as the primary deliverable; optionally offer 3MF only if file-size savings matter for customer downloads.** OpenSCAD's 3MF export works headlessly via `lib3mf`, writes an indexed + DEFLATE-compressed mesh with explicit `millimeter` units (~3–10× smaller than binary STL), and produces **geometry-only** 3MF files—it cannot embed Bambu Studio print profiles (`Metadata/project_settings.config`, plate layout, PETG/3–4 perimeter settings, or H2D printer presets). In Bambu Studio, opening an OpenSCAD `.3mf` triggers a "geometry data only" import with no workflow advantage over a binary `.stl` (which Bambu Studio imports directly as mm).
2. **Do NOT use Debian Bookworm/Trixie's stock `openscad` (`2021.01`) in production; use an OpenSCAD nightly snapshot (2024–2026+) with `--backend=manifold`.** Debian Bookworm (`2021.01-6`) and Trixie (`2021.01-8`) both ship 2021.01, which only has single-threaded CGAL Nef polyhedra and lacks the Manifold backend. With `facet = 0.25` (~560–720 sides/circle), straight adapters take ~36 s under CGAL and bent `hull()` adapters (`bent_adapter()` with up to 40–90+ pairwise `hull()` steps) can take minutes or exhaust memory. Manifold (`--backend=manifold`, now default in recent snapshots) typically yields **10×–100×+ speedups**, dropping straight renders to ~1–3 s and making bent adapters feasible in a web worker.
3. **Update manifold validation: `Simple: yes` disappears under Manifold.** CGAL prints `Top level object is a 3D object (Nef polyhedron): Simple: yes`, whereas Manifold prints `Top level object is a 3D object (manifold): Status: NoError` (plus `Genus`, `Vertices`, `Facets`) and supports structured JSON via `--summary geometry --summary-file <path>`. Pair OpenSCAD status checking with a fast post-export `trimesh` check (`mesh.is_volume`, `mesh.is_watertight`, `mesh.is_winding_consistent`, single connected component / positive volume).
4. **Headless packaging:** For pure STL/3MF mesh export (no PNG thumbnails), `QT_QPA_PLATFORM=offscreen` avoids X11/Xvfb overhead—or even better, copy a headless-capable nightly binary from the official OBS Debian repository (`openscad-nightly` from `download.opensuse.org/repositories/home:/t-paul/Debian_12/` or `Debian_13/`) or the official `openscad/openscad` Docker image (`openscad/docker-openscad`) into a slim `python:3.12-slim-bookworm`/`trixie` runtime image. Keep `xvfb-run -a` only if adding server-side PNG preview rendering later.
5. **Worker hardening:** Replace `generate.py`'s unbounded in-process `subprocess.run()` with a dedicated background worker process, strict wall-clock `timeout`, `RLIMIT_AS` / container cgroup memory limits, bounded concurrency (1–2 concurrent Manifold renders, since Manifold parallelizes across cores via oneTBB), and clean temp-dir / SIGKILL process-group cleanup.

---

## 1. Current Implementation & Geometry Profile

### Current CLI Invocation (`generate.py`)
In `generate.py` (lines 24 and 261–282):
- **Serialization:** A single process-local `RENDER_LOCK = threading.Lock()` serializes renders.
- **Headless env:** Sets `env["QT_QPA_PLATFORM"] = "offscreen"`.
- **Command:**
  ```python
  ["openscad", "--export-format=binstl", "-o", str(stl_path), str(scad_path)]
  ```
- **Gaps for production web worker:** No `--backend` flag, no subprocess `timeout`, no memory/CPU cap, no `--summary` diagnostics, no post-export mesh validity check (only checks `result.returncode != 0 or not stl_path.exists()`).

### Geometry Complexity (`scad/cleantec_adapter.scad`)
- **Facet density (lines 96–99, 780–785):** Default `facet = 0.25` mm, `resolution = 0`, invoking `smooth_resolution()` with `$fn = 0; $fa = 0.5; $fs = 0.25;`.
  - For a 44.5 mm OD CLEANTEC socket (circumference ≈ 139.8 mm), `$fs = 0.25` produces **~560 facets around each cylinder** (clamped by `$fa = 0.5` to 720 facets above radius 28.65 mm).
- **Straight centered adapter (`centered_adapter()`, lines 622–649):** `difference()` of outer/inner `union()` of cylinders, plus `rotate_extrude()` for Dyson tip (`dyson_solid()`, lines 366–386, polygon touching `x = 0`), three 46° `rotate_extrude()` CLEANTEC locking shelves (`locking_lip()`, lines 312–324), and optional `rotate_extrude()` stopper rings (`stopper_ring()`, lines 493–500).
- **Edge-aligned straight adapter (`edge_adapter()`, lines 652–685):** Adds two `hull()` operations (outer shell + inner bore transition) across two ~560-sided `cylinder(h = 0.4)` disks.
- **Bent adapter (`bent_adapter()`, lines 701–763, and `bent_stopper()`, lines 526–620):**
  - Centered bend: `bend_steps = max(6, round(abs(angle) / 8))` (up to 11 steps at 90°), executing `2 × bend_steps` pairwise `hull()` calls across ~560-sided disks, unioned and `difference()`d.
  - Edge-aligned bend: `blend_steps = max(16, round(blend_len / 2))` (often 20–45+ steps), executing **40–90+ pairwise `hull()` calls** on high-facet disks inside `union()` and `difference()`.
  - Optional `bent_stopper()` adds `steps = max(6, round(span / 1.0))` × up to 2 (`both`) `difference()` calls, each subtracting a pairwise `hull()` from another pairwise `hull()`.

This geometry profile—high-facet circular extrusions combined with chains of pairwise `hull()` + `union()` + `difference()`—is the exact workload where CGAL Nef polyhedra degrade severely and Manifold excels.

---

## 2. Binary STL (`binstl`) vs. 3MF (`3mf`)

### Debian Package & OpenSCAD Nightly Support

| Distribution / Build | OpenSCAD Version | `lib3mf` Dependency | `--export-format=binstl` | `--export-format=3mf` | `-O export-3mf/...` Options | `--backend=manifold` |
|---|---|---|---|---|---|---|
| Debian 12 (Bookworm) `openscad` | `2021.01-6` | `lib3mf1` (`1.8.1+ds-4`) | Yes (CLI format supported; ASCII was legacy default) | Yes (via `lib3mf1`, headless) | Limited / post-2021.01 options absent | **No** (CGAL only) |
| Debian 13 (Trixie) `openscad` | `2021.01-8` | `lib3mf1t64` (`1.8.1+ds-5`, 64-bit `time_t` ABI) | Yes | Yes (via `lib3mf1t64`, headless) | Limited / post-2021.01 options absent | **No** (CGAL only) |
| OpenSCAD Nightly Snapshots (2024–2026) | `2024.xx`–`2026.xx` (master) | `lib3mf1` or `lib3mf2` (`export_3mf_v1.cc` / `export_3mf_v2.cc`) | Yes | Yes (headless; supports `-O export-3mf/*`, `--enable=lazy-union`) | Yes (`unit`, `color-mode`, `material-type`, `decimal-precision`, `add-meta-data`) | **Yes** (default in 2025–2026 snapshots) |

**Sources:**
- Debian Bookworm `openscad` (`2021.01-6`) & `lib3mf1` (`1.8.1+ds-4`): https://packages.debian.org/bookworm/openscad, https://packages.debian.org/bookworm/lib3mf1
- Debian Trixie `openscad` (`2021.01-8`) & `lib3mf1t64` (`1.8.1+ds-5`): https://packages.debian.org/trixie/openscad, https://packages.debian.org/trixie/lib3mf1t64
- OpenSCAD 2021.01 release notes (lib3MF v2.0 API support, 3MF internal-cavity winding fix #3133): https://github.com/openscad/openscad/releases/tag/openscad-2021.01
- OpenSCAD CLI manual (`--export-format`, `binstl`, `asciistl`, `3mf`, `-O`, `--help-export`): https://en.wikibooks.org/wiki/OpenSCAD_User_Manual/Using_OpenSCAD_in_a_command_line_environment
- OpenSCAD 3MF exporter implementation (`src/io/export_3mf_v1.cc`, `src/io/export_3mf_v2.cc`): https://github.com/openscad/openscad/tree/master/src/io

### Does Headless 3MF Export Work?
Yes. OpenSCAD exports 3MF headlessly via `-o adapter.3mf` or `--export-format=3mf` using the linked `lib3mf` library (no GUI or OpenGL context required). In nightly builds, fine-grained 3MF options are configurable via `-O export-3mf/<key>=<value>` (inspectable via `openscad --help-export`), including `unit=millimeter`, `decimal-precision`, `add-meta-data`, `color-mode`, and `material-type`.

**CLI pitfall to avoid:** When exporting multiple files in one invocation (multiple `-o` flags), `--export-format` applies globally in older builds and can override format inference across targets; if exporting both STL and 3MF from one render, rely on file extensions (`-o adapter.stl -o adapter.3mf`) or verify behavior with your pinned nightly binary.

### Binary STL vs. OpenSCAD 3MF for Bambu Studio / Bambu H2D

| Criterion | Binary STL (`binstl`) | OpenSCAD 3MF (`3mf`) | Bambu Studio Project `.3mf` |
|---|---|---|---|
| **Data stored** | Uncompressed triangle soup (80-byte header + 4-byte count + 50 bytes/triangle); duplicated vertices; no units | ZIP (DEFLATE) archive containing `3D/3dmodel.model` XML with indexed vertices, explicit `millimeter` units, optional color/metadata | ZIP archive (`3MF` + Production Extension) with mesh + `Metadata/project_settings.config`, `Metadata/model_settings.config`, plate layout, filament/AMS mapping, H2D/printer profile, optional sliced G-code |
| **Typical file size** | Larger (e.g., 100k triangles ≈ 5.0 MB raw; compresses well over HTTP gzip/zstd) | **~3×–10× smaller on disk** (indexed vertices + ZIP DEFLATE) | Slightly larger than raw 3MF (includes thumbnails/configs) |
| **Bambu Studio UX** | Drops directly onto plate as geometry (assumed mm, which matches `cleantec_adapter.scad`) with zero warning dialogs | Opens as **"geometry data only"** (no Bambu print settings/profile attached); user still selects H2D printer, PETG filament, and 3–4 perimeters manually | Opens as full ready-to-print project |
| **Multi-part / multi-color** | Single fused mesh | Supports multi-object with `--enable=lazy-union` (unneeded for single-piece vacuum adapters) | Full AMS paint/plate support |
| **Slicer compatibility** | 100% universal across all slicers and CAD tools | High across modern slicers (Bambu Studio, OrcaSlicer, PrusaSlicer, Cura) | Bambu Studio / OrcaSlicer specific configs |

**Sources:**
- 3MF Core Specification (indexed mesh, XML in OPC ZIP container, explicit units): https://3mf.io/specification/
- Bambu Lab Wiki — Bambu Studio & 3MF project format: https://wiki.bambulab.com/en/software/bambu-studio

**Verdict for the vacuum adapter shop:**
- **For printing on Bambu H2D / Bambu Studio, OpenSCAD's 3MF provides NO slicer-profile advantage over binary STL.** Because vacuum adapters are single-material, single-body parts modeled natively in millimetres, Bambu Studio treats an OpenSCAD `.3mf` strictly as raw geometry (just like `.stl`), and cannot populate PETG / 3–4 wall loop / H2D profiles from it.
- **Keep Binary STL (`--export-format=binstl`) as the canonical output** for universal slicer compatibility, simple `trimesh` validation, and zero "geometry data only" dialog friction in Bambu Studio.
- **When 3MF becomes worthwhile:** Only if (a) you want smaller on-disk/download artifacts (~3×–10× smaller than uncompressed binary STL, though HTTP `gzip`/`brotli` narrows transfer size for downloads), or (b) in a future phase you post-process/package a real Bambu Studio `.3mf` template (injecting the rendered mesh into a pre-configured Bambu H2D PETG 4-wall `.3mf` project, or invoking Bambu Studio CLI). Note that OpenSCAD alone cannot produce a Bambu print profile.

---

## 3. Rendering Performance & `--backend=manifold`

### CGAL (OpenSCAD 2021.01) vs. Manifold (OpenSCAD 2024–2026 Nightlies)
- **CGAL Nef Polyhedra (2021.01 default):** Uses exact arbitrary-precision arithmetic on half-edge Nef polyhedra on a **single CPU thread**. High-facet curved primitives (`$fs = 0.25` → ~560–720 facets/circle) and chained `hull()` + `difference()` operations cause severe runtime and RAM growth.
- **Manifold (`elalish/manifold`, integrated in OpenSCAD master):** Uses double-precision floating-point coordinates with guaranteed topological 2-manifold invariants, bounding volume hierarchy (BVH) broad-phase collision, and **multi-threaded parallel execution via oneTBB** (`MANIFOLD_PAR=ON`).
- **Default status:** Introduced opt-in (`--enable=manifold`, later `--backend=manifold`) in 2023–2024 snapshots and transitioned to the **default backend** in 2025–2026 development snapshots (tracked under OpenSCAD's "Make Manifold the default backend" effort, PR `#5833` / issue `#4825`). Passing `--backend=manifold` explicitly guarantees Manifold is selected regardless of snapshot date or user config.

**Sources:**
- `elalish/manifold` architecture, TBB parallelization (`MANIFOLD_PAR`), and CGAL benchmarks: https://github.com/elalish/manifold
- OpenSCAD CLI `--backend` documentation: https://en.wikibooks.org/wiki/OpenSCAD_User_Manual/Using_OpenSCAD_in_a_command_line_environment
- OpenSCAD repository & Manifold-default milestone (`openscad/openscad`): https://github.com/openscad/openscad

### Expected Speedup on `cleantec_adapter.scad` (`facet = 0.25`)
Published Manifold vs. CGAL benchmarks on OpenSCAD CSG workloads (repeated `hull()`, `rotate_extrude()`, high-`$fn` `difference()`) consistently show **20×–100×+ speedups** (and up to 100×–1000× on heavy multi-boolean CGAL bottlenecks):

| Adapter Variant (`facet = 0.25`) | Dominant OpenSCAD Ops | CGAL (`2021.01`) | Expected Manifold (`--backend=manifold`) |
|---|---|---|---|
| **Straight centered** (`centered_adapter`) | ~560-facet cylinders + `rotate_extrude` + `difference` | ~36 s (measured baseline) | **~0.5–3 s** (~12×–70× faster) |
| **Straight edge-aligned** (`edge_adapter`) | Above + 2 high-facet `hull()` | ~45–90+ s | **~1–4 s** |
| **Bent centered** (`bent_adapter`, 45°–90°) | 12–22 high-facet `hull()` + `union` + `difference` | Minutes (2–10+ min) | **~2–8 s** |
| **Bent edge-aligned + stopper** (`blend_steps` 20–45+) | 40–90+ high-facet `hull()` + `bent_stopper` `difference`s | Multi-minute / OOM / timeout risk | **~3–15 s** |

*(Exact timings depend on VPS vCPU count and RAM because Manifold scales across cores via oneTBB; benchmark representative straight, 90° edge-bent, and Dyson/CLEANTEC+stopper presets inside the target container before finalizing timeout thresholds.)*

### Critical Breaking Change: `Simple: yes` Output Under Manifold
OpenSCAD's `RenderStatistic` console summary **changes format between CGAL and Manifold**:

**CGAL (`CGAL_Nef_polyhedron`) output:**
```text
Top level object is a 3D object (Nef polyhedron):
   Simple:     yes
   Vertices:   ...
   Halfedges:  ...
   Edges:      ...
   Halffacets: ...
   Facets:     ...
   Volumes:    2
```

**Manifold (`ManifoldGeometry`) output:**
```text
Top level object is a 3D object (manifold):
   Status:     NoError
   Genus:      ...
   Vertices:   ...
   Facets:     ...
```

**Implications for worker code & CI checks:**
1. **`Simple: yes` is NOT emitted under Manifold.** Any regex or assertion checking `"Simple: yes"` in stderr will fail after switching from CGAL to Manifold.
2. **Under Manifold, check `Status: NoError`** (and absence of `ERROR:` / `WARNING:` geometry corruption messages) and/or pass `--summary geometry --summary-file <tmp>/summary.json` to parse structured JSON geometry statistics directly rather than scraping human-readable stderr.
3. **Also verify `dyson_solid()` (`rotate_extrude` polygon touching `x = 0`) and `bent_stopper()` under Manifold** in automated smoke tests, because Manifold enforces strict 2-manifoldness and any coplanar/degenerate self-touching artifact in edge-case parameters will either be rejected (`Status != NoError`) or caught by post-export mesh validation.

**Sources:**
- OpenSCAD `RenderStatistic.cc`: https://github.com/openscad/openscad/blob/master/src/core/RenderStatistic.cc
- OpenSCAD CLI `--summary` / `--summary-file` documentation: https://en.wikibooks.org/wiki/OpenSCAD_User_Manual/Using_OpenSCAD_in_a_command_line_environment

---

## 4. Headless Execution, Concurrency, Limits & Manifold Validation

### `QT_QPA_PLATFORM=offscreen` vs. `xvfb-run` vs. `-DHEADLESS=ON`
- **Pure mesh export (`.stl` / `.3mf`):** Geometry evaluation (CGAL or Manifold) runs entirely on CPU and does **not** need an OpenGL framebuffer or X11 display.
  - Standard GUI-linked binaries (Debian `openscad`, OBS `openscad-nightly`, extracted AppImage) may still initialize Qt/platform plugins on startup and fail with `Could not load the Qt platform plugin "xcb"` if `DISPLAY` is unset. Setting **`QT_QPA_PLATFORM=offscreen`** (as `generate.py` already does) resolves this cleanly without installing X11 or spawning an Xvfb server per job.
  - Source builds compiled with CMake **`-DHEADLESS=ON`** strip Qt/GUI dependencies altogether (smallest binary, zero display env needed), though they cannot render `.png` previews.
- **PNG preview rendering (`-o preview.png --imgsize=...`):** Requires an OpenGL context (OpenCSG/Mesa software rendering or EGL). On GUI-linked binaries without EGL configured, `QT_QPA_PLATFORM=offscreen` can fail to create an OpenGL context; wrap PNG renders with **`xvfb-run -a`** (`-a` auto-selects a free display number to avoid lock collisions under concurrency) and `libgl1` + `libgl1-mesa-dri` (llvmpipe).
  - **Recommendation:** Since the shop worker only needs STL/3MF export (web preview is already client-side in `index.html`), use **`QT_QPA_PLATFORM=offscreen`** without `xvfb` to keep the container lean and fast. Add `xvfb-run -a` only if server-side PNG snapshots are later added.

**Sources:**
- OpenSCAD CMake build options (`-DHEADLESS=ON`, `-DENABLE_MANIFOLD=ON`, `-DENABLE_LIB3MF=ON`): https://github.com/openscad/openscad/blob/master/CMakeLists.txt
- OpenSCAD official Docker repository (EGL / Xvfb notes): https://github.com/openscad/docker-openscad

### Concurrency, Timeout & Memory Hardening (Python Worker)
1. **Separate worker process / job queue (not FastAPI request thread):** Persist render jobs in SQLite (`pending` → `running` → `succeeded` / `failed`), and execute OpenSCAD in a dedicated worker loop (or bounded `ProcessPoolExecutor` / background consumer).
2. **Low concurrency (1–2 workers max per container):**
   - Unlike CGAL (single-threaded), **Manifold is multi-threaded via oneTBB** and will saturate available CPU cores for a single render. Running many concurrent OpenSCAD processes causes TBB thread oversubscription and multiplies peak RAM linearly.
   - Start with **`MAX_CONCURRENT_RENDERS = 1`** on a 2–4 vCPU VPS (or `2` on 4+ vCPUs with ample RAM), and optionally pin CPU quota via Docker (`--cpus=2` / `deploy.resources.limits.cpus`).
3. **Hard timeout + process-group kill:**
   - Launch OpenSCAD in its own session (`start_new_session=True` in `subprocess.Popen`) and enforce a hard timeout (e.g., **60 s** under Manifold; 180 s if CGAL fallback is ever used). On timeout, send `os.killpg(proc.pid, signal.SIGKILL)` so no orphaned child processes linger.
4. **Memory limits:**
   - Enforce a container memory limit (`--memory=2g` or `4g` depending on VPS, `--oom-kill-disable=false`) AND optional per-subprocess `RLIMIT_AS` (e.g., 1.5–2.0 GB via `preexec_fn` or `prlimit`) so a pathological parameter combo (e.g., `diameter=200`, `wall_length=500`, `angle=90`, `alignment="edge"`, `stopper="both"`) fails fast with an error instead of OOM-killing the FastAPI/SQLite host.
   - Tighten input parameter bounds in `generate.py` / FastAPI (e.g., cap `diameter`, `wall_length`, `top_wall_length`, and do not allow untrusted users to lower `facet` below `0.25` or pass arbitrary SCAD code—always generate SCAD via `substitute()` from validated numeric/enum parameters!).
5. **Deterministic caching:** Hash the canonical parameter tuple + template SHA-256 + OpenSCAD version string as a cache key in SQLite/disk so identical configurations serve instantly without re-rendering.

### Post-Export Manifold Validation in Python
Do not trust exit code `0` alone (OpenSCAD can exit `0` after emitting geometry warnings or producing an empty/inverted mesh on edge-case inputs). Validate in two layers:

1. **OpenSCAD output + summary check:**
   - Run with `--backend=manifold --summary geometry --summary-file <tmp>/summary.json`.
   - Assert `returncode == 0`, output file exists and size > 84 bytes (minimum binary STL header + count), no `ERROR:` lines in stderr, and either `Status: NoError` in stderr or valid non-zero facet count in `summary.json`.
2. **Independent mesh verification with `trimesh`** (fast, pure Python + NumPy, ~20–100 ms for a 100k-triangle binary STL):
   ```python
   import trimesh

   mesh = trimesh.load(str(stl_path), file_type="stl", force="mesh")
   assert isinstance(mesh, trimesh.Trimesh)
   assert len(mesh.faces) > 0
   assert mesh.is_watertight        # every edge shared by exactly 2 faces
   assert mesh.is_winding_consistent  # adjacent face orientations agree
   assert mesh.is_volume            # watertight + consistent winding + positive outward volume
   assert mesh.volume > 0
   # Optional: verify single contiguous solid (no detached floating artifacts)
   assert mesh.body_count == 1
   ```
   - Note: `mesh.is_watertight` alone does **not** catch flipped normals; **`mesh.is_volume`** checks watertightness + consistent winding + outward-facing normals (positive volume) together.

**Sources:**
- `trimesh.Trimesh` (`is_watertight`, `is_winding_consistent`, `is_volume`, `body_count`): https://trimesh.org/trimesh.base.html

---

## 5. Recommended Minimal Debian-Based Docker Setup

### Packaging Options Compared

| Option | OpenSCAD Version | Manifold? | `lib3mf`? | Image Size & Maintenance | Verdict |
|---|---|---|---|---|---|
| **A. OBS `openscad-nightly` APT repo on `python:3.12-slim-bookworm` or `trixie`** | Nightly master (`2025`–`2026`) | **Yes** | **Yes** | Medium (~500–700 MB with Qt/runtime libs); clean `apt-get install`, supports `amd64` (check arch availability for `arm64`) | **Recommended primary option** (simplest to build & patch) |
| **B. Multi-stage copy from official `openscad/openscad` Docker image** (`openscad/docker-openscad`) | Nightly master (`trixie`/`bookworm` tag) | **Yes** | **Yes** | Medium; relies on upstream Docker Hub tags (`openscad/openscad:trixie` or `dev`) and matching base Debian ABI (`trixie-slim`) | **Strong alternative** (pin by image digest `@sha256:...`) |
| **C. Multi-stage source build with `-DHEADLESS=ON -DENABLE_MANIFOLD=ON -DENABLE_LIB3MF=ON`** | Pinned git commit | **Yes** | **Yes** | **Smallest runtime image** (~250–350 MB, zero Qt/X11 libs), fully reproducible multi-arch (`amd64`/`arm64`), but ~10–20 min cold CI build | **Best for ultra-minimal / pinned / ARM64 production** |
| **D. Extracted Nightly AppImage (`--appimage-extract`)** | Nightly snapshot from `files.openscad.org/snapshots/` | **Yes** | **Yes** | Works without FUSE in Docker, but bundles duplicate Qt/GL libs (~400+ MB extracted) and requires pinning snapshot filenames | Viable fallback if OBS repo is unavailable |
| **E. Debian `apt install openscad`** | `2021.01-6` / `2021.01-8` | **No** | Yes (`lib3mf1` / `lib3mf1t64`) | Slow CGAL only (~36 s straight, minutes for bent) | **Do not use** |

**Sources:**
- OpenSCAD Downloads & OBS Nightly repo (`home:/t-paul`): https://openscad.org/downloads.html, https://files.openscad.org/OBS-Repository-Key.pub, https://download.opensuse.org/repositories/home:/t-paul/Debian_12/, https://download.opensuse.org/repositories/home:/t-paul/Debian_13/
- Official OpenSCAD Dockerfiles & Docker Hub: https://github.com/openscad/docker-openscad, https://github.com/openscad/docker-openscad/blob/main/openscad/trixie/Dockerfile, https://hub.docker.com/r/openscad/openscad
- OpenSCAD Nightly AppImage snapshots: https://files.openscad.org/snapshots/

### Reference Minimal Dockerfile (Option A: `python:3.12-slim-bookworm` + OBS `openscad-nightly`)

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    QT_QPA_PLATFORM=offscreen \
    OPENSCAD_BIN=openscad-nightly

# 1. Install OpenSCAD nightly (includes Manifold backend + lib3mf) from official OBS repo
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        gnupg \
    && curl -fsSL https://files.openscad.org/OBS-Repository-Key.pub \
        -o /etc/apt/trusted.gpg.d/obs-openscad-nightly.asc \
    && echo "deb https://download.opensuse.org/repositories/home:/t-paul/Debian_12/ /" \
        > /etc/apt/sources.list.d/openscad-nightly.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        openscad-nightly \
        libgl1 \
    && apt-get purge -y --auto-remove gnupg \
    && rm -rf /var/lib/apt/lists/*

# Sanity check at build time: verify Manifold backend & binary STL work headlessly
RUN openscad-nightly --version \
    && printf 'cube(10);\n' > /tmp/check.scad \
    && openscad-nightly --backend=manifold --export-format=binstl \
        -o /tmp/check.stl /tmp/check.scad \
    && rm -f /tmp/check.scad /tmp/check.stl

# 2. Install Python app dependencies (FastAPI, Uvicorn, trimesh, numpy, etc.)
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 3. Run as non-root user
RUN useradd --create-home --shell /usr/sbin/nologin appuser
COPY --chown=appuser:appuser . /app
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

*(Note: For Debian 13 / Trixie, swap `python:3.12-slim-trixie` and `Debian_13/` in the OBS repo URL. If deploying on ARM64 where OBS packages may lag, switch to Option C with `-DHEADLESS=ON -DENABLE_MANIFOLD=ON -DENABLE_LIB3MF=ON`.)*

### Recommended Worker Invocation
```python
cmd = [
    os.environ.get("OPENSCAD_BIN", "openscad-nightly"),
    "--backend=manifold",
    "--export-format=binstl",
    "--summary=geometry",
    "--summary-file", str(summary_path),
    "-o", str(stl_path),
    str(scad_path),
]
```
With:
- `env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}`
- `start_new_session=True`, `timeout=60` (kill process group on expiry)
- Post-render `summary.json` + `trimesh` (`is_volume`, `is_watertight`, `is_winding_consistent`, `body_count == 1`) validation
- SQLite-backed job queue + content-addressed STL cache on persistent volume.

---

## Primary Sources Cited

1. **OpenSCAD User Manual — Command Line Environment:** https://en.wikibooks.org/wiki/OpenSCAD_User_Manual/Using_OpenSCAD_in_a_command_line_environment
2. **OpenSCAD Official Downloads & OBS Nightly Instructions:** https://openscad.org/downloads.html
3. **OpenSCAD Nightly Snapshot Files:** https://files.openscad.org/snapshots/
4. **OpenSCAD OBS Signing Key & Debian Repositories:** https://files.openscad.org/OBS-Repository-Key.pub, https://download.opensuse.org/repositories/home:/t-paul/Debian_12/, https://download.opensuse.org/repositories/home:/t-paul/Debian_13/
5. **OpenSCAD Source Repository (`CMakeLists.txt`, `RenderStatistic.cc`, `src/io/export_3mf_*.cc`):** https://github.com/openscad/openscad, https://github.com/openscad/openscad/blob/master/CMakeLists.txt, https://github.com/openscad/openscad/blob/master/src/core/RenderStatistic.cc, https://github.com/openscad/openscad/tree/master/src/io
6. **OpenSCAD 2021.01 Release Notes:** https://github.com/openscad/openscad/releases/tag/openscad-2021.01
7. **OpenSCAD Official Docker Repository & Docker Hub:** https://github.com/openscad/docker-openscad, https://github.com/openscad/docker-openscad/blob/main/openscad/trixie/Dockerfile, https://hub.docker.com/r/openscad/openscad
8. **Debian Official Packages (Bookworm & Trixie):** https://packages.debian.org/bookworm/openscad, https://packages.debian.org/bookworm/lib3mf1, https://packages.debian.org/trixie/openscad, https://packages.debian.org/trixie/lib3mf1t64
9. **Manifold Geometry Library (`elalish/manifold`):** https://github.com/elalish/manifold
10. **3MF Consortium Specification:** https://3mf.io/specification/
11. **Bambu Lab Wiki — Bambu Studio:** https://wiki.bambulab.com/en/software/bambu-studio
12. **Trimesh API Documentation:** https://trimesh.org/trimesh.base.html
