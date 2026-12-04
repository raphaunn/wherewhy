# Phase 0 — Evidence reconciliation

## Evidence available

The final supplied ZIP was reopened, CRC-checked and inspected. It contains 72 files: 15 scripts, 41 documentation/evidence files, three scenario/policy files, ten QGIS files and three JSON contracts at the ZIP root. Canonical project destinations for the three root JSONs are recorded in the source package register; the ZIP is not itself a runnable directory tree. All 15 Python files parsed using Python AST; this is a syntax check, not PyQGIS execution.

The earlier read-only architecture snapshot, dated 2026-12-03T20:05:39.966794+00:00, contains 140 files, 41 directories, 2,216,626,727 bytes and 101 GeoPackage table records across 17 files. The final project has 109 saved layer entries; 109 IDs match the older project snapshot. Four entries are virtual SQL and one is an online OSM basemap. Multiple project views may reference the same table. The current XML was inspected, but QGIS runtime layer validity cannot be verified without the full environment.

## Integrity and contract checks performed here

- Source ZIP SHA256: `721a44b6a1dfd0f4ba393bc438b951865b29cbdf13d2965455862d039198c034`.
- Catalogue: 337 unique indicator IDs; catalogue SHA256 matches the registered territorial profile.
- Statistics: 674 rows; 337 indicators × two resolutions.
- The two original briefing JSON files match the respective manifest configuration objects and byte hashes.
- Final QML renderers: nine styles inspected; the baseline contains four explicit binary rules, with no explicit NULL rule.
- Four saved virtual queries were extracted and preserved in `evidence/virtual_queries.md`.
- Final audit report: 35 PASS entries, no claim of rerun in this phase. Its scope is a stored-value audit of the Lisbon Modality A demonstrator.

## Reported technical environment

- python: 3.12.15 (main, Oct  2 2026, 17:29:02) [MSC v.1944 64 bit (AMD64)]
- platform: Windows-11-10.0.26300-SP0
- sqlite: 3.53.4
- qgis: 3.44.15-Solothurn
- gdal: GDAL 3.13.3 "Iowa City", released 2026/08/13
- proj: 9.8.1

## Territorial library reference

| Block | Indicators |
|---|---:|
| residential | 14 |
| functional_presence | 167 |
| functional_occupation | 36 |
| functional_proximity | 75 |
| mobility_structure | 12 |
| mobility_accessibility | 9 |
| territorial_morphology | 24 |
| Total | 337 |

The profile records EPSG:3763, 6,648 cells at 125 m and 1,728 at 250 m. Content signatures bind sorted grid identifiers, effective area, all catalogue values and GeoPackage geometry bytes. The profile hashes were read; the spatial content signatures were not recomputed because the full registered integrated GeoPackage was not supplied in this packet.

## Historical evidence vs final state

The earlier snapshot records 6,648 matched and scored cells in the structured Campaign Builder acceptance comparison, zero differing cells and zero status mismatches at absolute tolerance 1e-8. This compares stored raw values, utilities, areas, dimensions and final scores, not geometry equivalence or commercial effectiveness. The acceptance bundle itself is not in the supplied documentation ZIP. The operator reported archiving it, deleting the informal `test1` files, completing cleanup and obtaining the new 35-PASS audit. A verified post-clean inventory and copied-release recovery output have not been supplied.

The original data catalogue remains an historical record. Its OSM reprojection pending and municipal data absent statuses are stale relative to the pre-clean inventory and final scripts. The higher-education layer is registered EPSG:4326 (75 features) in the earlier snapshot; metro stations EPSG:3763 (50 features). Neither is a direct input to current OSM-derived education/public transport metrics. Reprojection is required before future metric integration. Do not edit the technical release merely to align cosmetic consistency.

Exact census field spellings in the inventory are `N_INDIVIDUOS_0_14`, `N_INDIVIDUOS_15_24`, `N_INDIVIDUOS_25_64`, `N_INDIVIDUOS_65_OU_MAIS`; preserve the source schema, not older paraphrases. Population redistribution uses `SHAPE_Area` as original area in historical design; exact expressions and checks will be reconciled in D02/D03. The final code and actual stored QA take precedence over early expected values.

## Open evidence gates

See `../registers/evidence_gap_register.csv`. The available history is not a complete transcript; targeted retrieval and manual GIS reconstruction remain necessary. Final raw datasets and the complete generated spatial release are not in this ZIP; older attachments must not be mislabeled as current. Exact source acquisition dates/licences and all manual parameters cannot yet be claimed verified. No complete new-territory execution or third-party reconstruction has been performed. None of these gaps prevents drafting D01 with explicit qualifications.
