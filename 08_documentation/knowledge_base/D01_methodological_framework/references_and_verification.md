# D01 — Evidence, references and verification notes

**Revision:** r0.1 · Part I · 2026-12-04

## Internal evidence

Use the canonical D00 `evidence_source_register.csv` for filenames, versions and SHA-256 signatures. The original source documents are historical, not automatically the current contract.

| Evidence ID | Relevant material used in Part I | Treatment |
|---|---|---|
| EVID-01 | Final supplied ZIP; `07_scripts/run_territorial_assessment_v01.py` functions `weights`, `number`, `preference`, `validate`, `strict_sum`, `evaluate`; `05_scenarios/briefing_demo_01_v01.json`, `_125m.json`, `interaction_policy_demo_01_v01.json`; `08_documentation/indicator_catalogue_v01.csv`, `indicator_statistics_v01.csv`, `qa_assessment_demo_01_v01_{125,250}m.csv`, `qa_indicator_library_v01.csv`; original manifests and profile | Authoritative for implemented behavior and stored reference parameters/results |
| EVID-04 | Ignite Foundations v0.3 (22 November), §§0, 2, 4 | Strategic hypotheses and MVC design; not proof of market validation |
| EVID-05 | Territorial Intelligence Project v0.2 (15 November), §§1–4, 5, 8, 11, 14 | Earlier conceptual model and validation plan; later decisions supersede |
| EVID-06 | Technical development brief, §§2–3 | Explicit modality and scientific requirements |
| EVID-08 | Targeted historical conversation retrieval: 16 and 22 November (two modalities, commercially compatible and purchasable same-format candidates); 27 November (separate dimensions and open/closed universes); 2 December (residential vs functional distinction and deferred dasymetric comparison) | Historical clarification; the whole conversation was not independently recovered verbatim |

## External scientific references (verified for this installment)

These references provide methodological context, not retrospective proof of the correctness of the Lisbon thresholds, weights or marketing hypotheses. They are cited in the chapters by stable reference IDs.

- **R01.** Malczewski, J. (2006). GIS-based multicriteria decision analysis: a survey of the literature. *International Journal of Geographical Information Science*, 20(7), 703–726. https://doi.org/10.1080/13658810600661508 — positions GIS-MCDA within spatial decision support; no claim that this review prescribes the where&why formula.
- **R02.** Kwan, M.-P. (2012). The Uncertain Geographic Context Problem. *Annals of the Association of American Geographers*, 102(5). https://doi.org/10.1080/00045608.2012.687349 — spatial and temporal mismatch between assigned contexts and experienced contexts; used as a caution, not as marketing-specific validation.
- **R03.** Greco, S., Słowiński, R., & Wallenius, J. (2025; online 30 July 2024). Fifty years of multiple criteria decision analysis: From classical methods to robust ordinal regression. *European Journal of Operational Research*, 323(2), 351–377. https://doi.org/10.1016/j.ejor.2024.07.038 — review of value/utility modelling, including the conditions of additive representation. Do not treat this as empirical support for the demo weights.

Further dedicated bibliography for spatial interpolation, MAUP, spatial accessibility, weighting, sensitivity, data quality and transferability belongs to the second installment. External literature is used to scrutinize choices rather than to manufacture a historical rationale that was not recorded.

## Verification scope

`equation_check_register.csv` records documentation-stage tests run on the pure Python evaluator in library mode. They require no QGIS import because `main()` is not called. The original source files have not been modified. The test catalog is the actual final 337-field indicator catalogue; the validation check includes the declared diagnostic field names as a simulated column set, not inspection of a live GeoPackage schema. Numerical examples are synthetic unless explicitly labelled as stored Lisbon QA. No spatial pipeline, GUI, remote repository or commercial field validation was rerun for this installment. Stored audit results remain separate evidence.

## D00 integration

`coverage_register.csv` maps the new chapters to decisions, procedures and deferred work. It is an additive supplement to the D00 r0.1 registers; do not overwrite or duplicate the original register entries. The status of D01 is **Part I drafted, mathematical checks executed; remaining chapters and independent transfer test pending**. In the D00 index, change D01 from Planned to that status and link the D01 index. The D00 evidence gap register remains open.

### Optional reproduction of documentation checks

`evidence/check_d01_equations.py` is a documentation-only test harness, not a production pipeline script. From a Python interpreter use `python check_d01_equations.py "D:/Where&Why" "D:/WhereWhy_architecture_audit/d01_equations_recheck.csv"` (run from the evidence folder or specify the script path). A QGIS Python console can alternatively use `runpy.run_path` with explicit `sys.argv`, restoring it afterwards; no GUI or GeoPackage is required. The output must be a new path; existing results are not overwritten. There is no need to run these checks during routine campaign operation.
