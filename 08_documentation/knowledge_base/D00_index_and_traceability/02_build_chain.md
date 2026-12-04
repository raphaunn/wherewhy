# End-to-end build chain — initial map

The dependencies below are an orientation map, not executable instructions. The procedure register has one row per planned procedure, and the script register maps the fifteen final scripts to them. Detailed instructions will be reconciled with inputs, outputs, parameters and checkpoints in D01–D05.

```text
01_data_raw (source snapshots and metadata)
    ↓ PROC-SRC-01 / GEO-01..03
02_data_processed (boundaries, census, OSM extraction and metric CRS)
    ├─ GRID-01 → nominal/clipped 125 m and 250 m grids
    ├─ DEM-01..02 → intersection, aggregation, residential indicators
    ├─ FUNC-01..02 → taxonomy, classified OSM layers, food-service pilot
    ├─ FUNC-03..04 → presence, occupation, proximity and anchors
    ├─ MOB-01 → network structure and experimental accessibility
    └─ MORPH-01 → territorial morphology
    ↓ LIB-01 (join by grid_id, no new spatial join)
03_indicators (337-indicator integrated library, catalogue, stats)
    ↓ LIB-02 (territorial profile: registered content and catalogue hashes)
05_scenarios or managed campaign.json (expert criteria and policy)
    ↓ MOD-01..02 / OPS-01 (published reference)
04_models (assessment GPKG, manifest, QA)
    ├─ VAL-01..02 (Lisbon demo only: baselines, sensitivity, zones)
    ├─ OPS-02 (preview / exploratory snapshot, reference unchanged)
    └─ VIZ-01 (saved project views, styles and interpretation)
    ↓ VAL-03 / OPS-03 / REL-01
Audit, acceptance, archive, recovery and versioned preservation
```

The root directories `00_admin`, `06_outputs`, `07_scripts`, `08_documentation`, `09_qgis` are support, storage, implementation and presentation components, not additional analytical blocks. The two residential aggregation tables in the indicator GPKG and the saved virtual SQL entries are distinct representations; do not conflate their persistence. The earlier food-service pilot is retained but excluded as an independent block from the 337-indicator library.

## Trace a criterion

Example `poi_f_food_service_pt_r600_n`: use the exact catalogue ID in the indicator register; locate PROC-FUNC-04 and `build_functional_context_v01.py`, source classified points, output `functional_proximity_grid_{r}m_v01`, then PROC-LIB-01 and the registered library. In the demo briefing, this field is selected as a contact criterion. PROC-MOD-02 stores its raw value, utility and aggregate score contributions. PROC-VAL-01 evaluates the demo reference against baselines and perturbations. PROC-OPS-02 allows bounded exploratory weighting and stores an explicitly nonvalidated snapshot. The final decision must not be interpreted as measured exposure or campaign ROI.

For the reverse chain start with a published manifest and grid_id; resolve reference configuration, criterion IDs, catalogue, source block, processing procedure and original source. Cross-check hashes before comparing stored scores. For visual outputs identify the exact project layer and renderer, not merely its display name.

## Transfer boundary

The mathematical contracts can be reused under appropriate assumptions. The current data builders retain Lisbon-specific filenames and some fixed expected counts. Moving to a new city is a new documented territorial preparation and QA process, not merely changing the `study_area` string or grid resolution. D01–D05 will explicitly identify which parameters belong to the method, the territorial adapter, the campaign and the technology.
