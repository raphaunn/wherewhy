# where&why MVC 0.1 — Expert campaign workspace (review 01.1)

## 1. Installation and entry point (Windows / QGIS)
Prerequisite: existing operational Campaign Workspace update, registered territorial profile, and saved main project in `09_qgis`. Close the explorer, save the project, restart QGIS and open the saved project. Store `wherewhy_campaign_review_update.zip` in `00_admin/` without extracting. In the QGIS Python Console, run:

```python
import runpy
runpy.run_path('D:/Where&Why/00_admin/wherewhy_campaign_review_update.zip', run_name='__main__')
```

Approve installation. The confirmation **Open the workspace using 07_scripts/wherewhy_workspace_v01.py. No assessment or scenario has been created.** is normal: installation only replaces changed scripts and this manual, archiving previous local bytes with SHA-256. It does not open the operational workspace, publish a result or create a campaign. Close the message, then run:

```python
import runpy
runpy.run_path('D:/Where&Why/07_scripts/wherewhy_workspace_v01.py', run_name='__main__')
```

This is the single normal operational entry point. Do not separately execute editor, store, profile, engine or explorer. Reinstalling identical bytes is a no-op. No original data, policy, assessment or manifest is modified. An unsaved form from an earlier session cannot be recovered; a saved managed draft can be continued.

## 2. Expert workflow and computational meaning
Choose **Create expert campaign** or **Continue managed draft**. Use tabs in order. **Validate & review** does not write files. Row-level form errors identify the affected tab and select the row when possible. General group errors identify the group. These are configuration checks, not scientific validation.

### 2.1 Decision & context
Campaign ID: unique lowercase letters, digits and underscores, beginning with a letter, max 50 characters. Display title: human-readable name. Purpose (`test`/`operational`) is administrative, not validation. Territory and resolution select the registered grid and data. Objective, briefing context/assumptions, campaign-specific limitations and the rationale for dimension weights are required records of expert reasoning. They do not enter the numerical calculation or cause automatic indicator selection. They are stored in the campaign JSON and publication manifest. The model implements modality A; no site availability, permissions, hard constraints, ROI or measured contacts.

### 2.2 Audiences
**Add audience** opens a form. Select a demographic starting point derived from the registered catalogue (all residents, 0–14, 15–24, 25–64, 65+, if corresponding indicators exist) or a custom analytical profile. The demographic option proposes a stable ID and display label and lists available evidence. It does not add a criterion, infer people present, set weights or claim that a profile is commercially validated. Select criteria explicitly in tab 3. Custom profiles require the same evidence and rationale; no unsupported income, interests or behavioural segmentation should be inferred. IDs link criteria to their group and cannot be changed after adding the group; remove linked criteria before removing the group. Display name is descriptive. Reference % is importance inside Audience Fit, not population share or predicted contact share. The weights across audiences total 100%. A sole audience has 100% and fixed bounds. Explain why the profile matters, its evidence, priority and permitted changes. Audience groups need not partition the population; overlapping evidence can lead to double counting. The engine forbids exact repeated indicators, not conceptual redundancy.

### 2.3 Indicators
**Add criterion** → choose an existing named audience or Contact Opportunity → select the exact catalogue ID (search by name or definition). The label is taken from the registered definition automatically; no manual naming required. Choose a preference direction explicitly. Enter numeric lower and upper breakpoints in the original unit; lower < upper. Enter reference weight within the selected group, not global weight. Explain the link to the briefing, direction, breakpoints, weight and allowable variation. **Read distribution** reads min, median, P95, max and non-null count; quantiles are linearly interpolated and not recommendations. Every audience must have at least one criterion; Contact Opportunity must have at least one. Each group totals 100%, and each indicator appears only once in schema v1. Missing selected values leave the final score unscored (not zero). **Browse indicator glossary** dynamically displays the registered catalogue, definitions, units, measurement types, null semantics, limitations and related group; no second catalogue or output file is created. Related-group warnings in review are prompts, not correlation tests.

### 2.4 Strategic priorities and permitted bounds
Audience Fit + Contact Opportunity = 100%. All reference weights are strictly positive in this engine. For an adjustable member, 0 < min < max <= 100 and min <= reference <= max. Both bounds blank means FIXED (not unspecified). At least two members of a group must be adjustable; fixed members retain their reference weights, and the adjustable members share the remaining mass. A 100% single member is fixed. **Suggest exploratory bounds** is opt-in: it proposes 20–80%, widened just enough to contain a reference outside that interval. It is not a validated policy and must be reviewed. Zero is not supported by schema v1; introducing zero needs an explicit change to null semantics and criterion inclusion, not a cosmetic change. The explorer checks bounds and normalizes individual importance multipliers to feasible final shares; control range is 0.25–4×, so not every point inside a declared interval is necessarily reachable by sliders. If both bounds are filled, reference must lie within them. Group sums and feasibility are checked again by the existing engine/explorer. Ranges do not enter the original score, only exploratory alternatives.

### 2.5 Computation
For each criterion x, utility is clamp((x-low)/(high-low),0,1) for increasing saturation; decreasing is one minus that value. Higher raw values are not automatically better; direction and thresholds require an evidence-based hypothesis. For audience a, U_a=sum_i(alpha_ai*u_i); AF=sum_a(p_a*U_a); CO=sum_j(beta_j*u_j); score=w_AF*AF+w_CO*CO. All weights within their group sum to one. Global maximum contribution of an audience criterion is w_AF*p_a*alpha_ai; contact criterion w_CO*beta_j. Actual contribution is that global weight times its utility. All utilities and scores are relative preferences, not probabilities. Reference weights affect default scores; min/max and written rationales do not. New managed campaigns have one `recommended` scenario; diagnostic fields empty, strict null policy, no new functions or feasibility restrictions.

### 2.6 Review and publication
Validate & review checks catalogue/territorial compatibility, numeric inputs, group totals, unique criteria, policy bounds and scorable coverage, and reports global weights and rationales. Review the selected evidence, redundancy, coverage, assumptions, limits and relative contribution. Save draft writes only `campaign.json`. Continue managed draft reopens it. Save & publish writes the draft and invokes the existing engine; if publication fails, the draft remains. A published configuration is immutable in the workspace; changed expert choices need a revision ID. Open Scenario Explorer from the publication confirmation or the workspace. Its six map views distinguish current/original suitability, difference, priority change, audience fit and contact opportunity. It supports live temporary layers, reset, save, verify and reload; saved variants are not new recommendations or dynamically validated zones.

## 3. Didactic glossary and safe interpretation
The authoritative 337 field definitions are the registered `08_documentation/indicator_catalogue_v01.csv`; do not maintain a second manually edited dictionary. The live glossary derives entries from it. D02 will consolidate the full taxonomy and source provenance. The following is a reading guide, not a universal indicator prescription.

| Measure | Meaning | Important caveat |
|---|---|---|
| Residential estimate (`*_est`) | Estimated residents in cell | 2021 census areal interpolation, not observed cell-level counts or daytime presence |
| Residential density (`*_density_km2`) | Estimated people per effective cell km² | Not total residents; density of different age groups may be strongly correlated |
| Residential share (`*_share`) | Estimated subgroup / estimated total residents | Fraction 0–1, undefined if total zero; not campaign audience share |
| Functional count (`*_n`) | Distinct mapped records inside cell | Not observed visitors or necessarily distinct physical venues |
| Context count (`*_pt_r300_n`, `*_pt_r600_n`) | Mapped points inside Euclidean radius from cell anchor | Not inside-cell count, travel-time measure or footfall |
| Polygon area / share | Union area within cell, or divided by effective cell area | Sources/categories may overlap; incomplete mapping; not permission or available sites |
| Nearest distance (`*_nearest_m`) | Distance from anchor to nearest mapped geometry, as defined for the block | Euclidean in functional proximity; NULL if not found within 1000 m; do not treat as zero |
| Mobility length / density | Mapped line length or km per km² | Not traffic, legal pedestrian access or walkability |
| Experimental network distance/count (`walk_*`) | Shortest-path distance or destinations reachable in reconstructed graph | Unverified connectors, possible no snap, not observed trips or verified accessibility |
| Morphology area/share | Mapped building, land or water geometry union in cell | Incomplete and overlapping categories; not suitability/permission by itself |

Before choosing any indicator, write: **decision → hypothesis → measurable phenomenon → source/limitations → preference → threshold rationale → weight rationale → sensitivity/validation**. Statistical distributions help choose breakpoints but cannot establish commercial meaning. No automatic direction or weight should be inferred from `candidate_role`, field names or catalogue definitions. A positive UI validation cannot detect a bad hypothesis, causal mistake, overlap between correlated variables or unsupported segmentation. This is the priority of D01/D04/D05 and subsequent campaign-design validation.

## 4. File layout and inventory
New managed campaign/resolution: `04_models/campaigns/<briefing_id>/<resolution>m/`.
- `campaign.json`: canonical expert configuration including embedded `explorer_policy` (draft or immutable published reference).
- `territorial_assessment_<id>_<res>m.gpkg`: published spatial result.
- `manifest_<id>_<res>m.json`: publication receipt, configuration snapshot, hashes and lineage; not a second editable configuration.
- `qa_assessment_<id>_<res>m.csv`: scored/unscored count and score summaries.
- `explorations/<scenario_id>/`: spatial snapshot, configuration JSON and exploration manifest (three files). No unchanged managed reference is saved as a variant. Save verifies results with the engine; load does not create another assessment.

**Inspect campaigns & files** gives a semantic inventory AND actual file paths in `04_models` and `05_scenarios`, including files without classification and empty directories. It is read-only. Differences from an illustrative diagram are not automatically defects; an inventory without warnings is not proof every old test is identified or disposable. Original `demo_01_v01` is legacy and remains at existing paths (flat references, validation GPKGs, policies and QA in original folders). Do not remove it while using Lisbon demo audit. Legacy saved explorations may have external JSONs or separately published variants. Do not delete unmatched files based on names. Use inventory and reference/manifest associations to review them before moving. No automatic migration or cleanup of legacy data. For new managed tests, close explorer, remove corresponding layers from the project, save project, then **Archive managed campaign**. It moves the entire resolution bundle to `00_admin/archive/campaigns/<id>/<res>m_<timestamp>/`. No permanent deletion. Restore to its exact original active location if needed. Do not move shared territorial data. No reuse of an archived identity through the normal editor.

## 5. Acceptance test (reproduce known pilot; not a real campaign)
Use `test_campaign_review_v01` (or a new suffix if already used) | Display title `Synthetic builder acceptance` | 125 m | test. Objective: `Pre-select territories for a hypothetical cultural activation targeting young residents.` Context: `Synthetic test; same four indicators and breakpoints as the original pilot, no predefined commercial sites.` Limitations: `Residence and mapped activity are proxies; no observed contacts or site feasibility.` Dimension rationale: `65/35 retains the pilot Audience Priority hypothesis for reproducibility, not a commercially optimized allocation.`

Audiences (select demographic presets; IDs generated):
| ID | Reference | Min | Max | Rationale |
|---|---:|---:|---:|---|
| residents_15_24 | 70 | 50 | 90 | Primary age segment of synthetic test; reproduce pilot priority and experimental range. |
| residents_25_64 | 30 | 10 | 50 | Secondary segment; reproduce pilot priority and experimental range. |

Indicators (display labels automatically generated; all increasing saturation):
| Assign to | Indicator ID | Weight | Low | High | Min / Max | Rationale |
|---|---|---:|---:|---:|---|---|
| residents_15_24 | pop_15_24_density_km2 | 100 | 0 | 1940 | both blank | Estimated primary residential concentration; pilot P95 breakpoint, not observed presence. |
| residents_25_64 | pop_25_64_density_km2 | 100 | 0 | 10174 | both blank | Estimated secondary residential concentration; pilot P95 breakpoint, not observed presence. |
| Contact Opportunity | poi_f_food_service_pt_r600_n | 50 | 0 | 193 | 25 / 75 | Nearby mapped food activity as exploratory context proxy; pilot P95; not visitors. |
| Contact Opportunity | tr_f_public_transport_pt_r600_n | 50 | 0 | 58 | 25 / 75 | Nearby mapped transport points as exploratory context proxy; pilot P95; not passenger counts. |

Strategic priorities: Audience Fit 65, Contact Opportunity 35, both min 20 max 80. First temporarily set Audience Fit min to 70 and Validate & review; expect precise bounds error on tab 4. Restore min 20. Validate; expect 6,648 scorable cells if the current registered library matches the pilot. Global weights 45.5%, 19.5%, 17.5%, 17.5%. Save draft: only campaign.json. Continue draft, then Save & publish. Expect four files at bundle root (campaign.json, assessment, manifest, QA). Open Explorer, set food service importance 2× and leave other factors at 1×: contact weights 66.67/33.33%, default immutable. Save scenario `test_variant_01`, check three files inside its folder, reset, Verify & load saved, close: live layer disappears. Use inventory to inspect; remove test layers, save project, archive managed test as a unit. Check legacy demo still opens and run Audit Lisbon demonstrator (pilot-specific). No extra publication just to reproduce saved exploration.

## 6. Scope and acceptance status
Review 01.1 changes editor and inventory only, not the numerical engine, spatial writer, profile, explorer or legacy assessment. Pure Python tests cover form compilation, auto label, preset presence, nine invalid configurations with tab attribution, reference bounds, draft round trip, inventory/archive; the four pilot indicators in the previously supplied GeoPackage reproduce the reference and an exploratory variant over 8,376 cells. GUI, local full registered library, spatial publication and save/verify/load must be accepted in the user's QGIS. No universal ingestion, generic baseline/sensitivity/zone validation for new campaigns, commercial validation, client account system, multi-writer concurrency or WebGIS. Next phase after local acceptance: audit organization, snapshot and exhaustive D01–D05 documentation; no feature expansion unless a blocking defect requires correction.
