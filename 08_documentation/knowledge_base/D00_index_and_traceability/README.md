# D00 — Documentation Index & Traceability Register

**Revision:** r0.1 · Phase 0 · 2026-12-04

## Purpose and acceptance standard

A competent GIS operator who did not participate in development should ultimately be able to reconstruct the method from an empty project, reproduce the Lisbon reference given identical source snapshots, understand every metric and decision, and adapt it to another territory. This documentation revision indexes evidence; it does not yet satisfy that independent reconstruction test.

## Reading order and ownership

| ID | Document | Main responsibility | State |
|---|---|---|---|
| D00 | Documentation Index & Traceability | Evidence, IDs, change control, gaps and cross-reference coverage | Initial registers issued |
| D01 | Scientific & Methodological Framework | Conceptual and mathematical model; assumptions; transferable contracts | Planned |
| D02 | Data Architecture & Indicator Catalogue | Source provenance; preparation; exact field and indicator definitions | Planned |
| D03 | Technical Implementation & Reproducibility | Exact procedures, software, dependencies, file inventory, operation and recovery | Planned |
| D04 | Model Validation & Sensitivity | Checkpoints, tests, baseline comparisons, spatial/parameter sensitivity, limits | Planned |
| D05 | Campaign Assessment & Reporting Protocol | Expert briefing, criterion justification, configuration, interaction, interpretation and reporting | Planned |

## Evidence rules

1. A stored result, historical operator report, final code, and reconstructed instruction are distinct evidence types.
2. For current behavior, inspect the final script and configuration; for historical procedure, use contemporary records. Do not replace one with another silently.
3. For identical input reproduction, retain exact source snapshots. A current download may support a new deployment but cannot guarantee the original numerical values.
4. Checkpoint values belong to the Lisbon snapshot, unless the rule is explicitly an invariant. Do not assume portability of CRS, cell count, grid origin, taxonomy or thresholds.
5. Any missing parameter must be marked open or reconstructed, with a test to verify it. Later scientific justification must not be presented as historical motivation without evidence.

## Stable IDs

`PROC-…` identifies a procedure, `SRC-…` identifies a dataset (avoids conflict with document IDs D01–D05), `DEC-…` a decision, `DEF-…` a deferred development, `GAP-…` a limitation in evidence, `AUD-…` a check from the stored final audit, and `EVID-…` an evidence source. Indicator identifiers are exact database field names. File keys are relative paths; dataset keys append the table name. These strings are stable cross-references across Markdown, CSV, Notion and PDF; native Notion relations are optional and not canonical.

## Procedure specification required in D01–D05

Each procedure must include: purpose; scope; input paths/layers/fields and prerequisite checkpoints; exact tools, parameters, expressions/SQL or script entry point; calculations, units, semantics and assumptions; output paths/layers/fields; expected Lisbon values and acceptance criteria; error and recovery guidance; transferability notes; source references with version/hash and line/function where applicable; historical vs reconstructed status. Explicitly document exclusions and deferred alternatives. Use the procedure register as the coverage checklist, not as a substitute for these chapters.

## Lifecycle and technical release

Do not change the audited technical files while writing documentation unless a necessary correction is identified, approved and separately versioned. Keep `v0.1.0-mvc` unchanged if it has been published; documentation commits may follow on main, and a later documentation release can have its own tag. Retain the full local/external backup separately. When updating Notion, replace or update the matching page/database rather than repeatedly appending duplicate rows. Keep original IDs and note the Git commit used for the mirror.

## Navigation

- [01 — Evidence reconciliation](01_evidence_reconciliation.md)
- [02 — Build chain and traceability](02_build_chain.md)
- [Saved virtual queries](evidence/virtual_queries.md)
- [Register directory](../registers/README.md)
