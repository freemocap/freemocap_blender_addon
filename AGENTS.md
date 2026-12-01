# FreeMoCap Blender Addon — Agent Guidance

Follow the containing workspace's `AGENTS.md` for Git policy, code comments policy, and continuity/skills.

## Ownership

This repository owns downstream Blender import, visualization, animation, and VRM/scene export. Consume recorded products and upstream public contracts; keep detector mappings and 3D reconstruction algorithms in their owning repositories. Distinguish detector keypoints, mapped observations, and reconstructed landmarks.

## Entry points

- Recording ingestion: [parquet_recording.py](freemocap_blender_addon/freemocap_data_handler/parquet_recording.py)
- Scene & transform projection: [parquet_import.py](freemocap_blender_addon/core_functions/parquet_import.py), [parquet_scene.py](freemocap_blender_addon/core_functions/parquet_scene.py)
- Route capabilities & provenance: [MAIN_RECONCILIATION.md](MAIN_RECONCILIATION.md)
- Validation & packaging: [TESTING.md](TESTING.md), [DEPENDENCIES.md](DEPENDENCIES.md), [SKELLY_VRM.md](SKELLY_VRM.md)
- Source attribution: [CITATIONS.md](CITATIONS.md)

Verify which route and recording products a task targets before changing coordinate transforms, and reuse existing conversions rather than adding duplicates. Blender/dependency installation requires explicit task authorization.
