# where&why — D04 | Model Validation and Sensitivity
**Version:** 0.1 — exploratory evidence for demo_01_v01, 2 December 2026  
**Scope:** Lisbon, modality A, 125/250 m. Internal technical dossier, not a commercial validation report.

## 1. Evidence and scope
Calculations independently reproduced from the previously supplied `ww_lisboa_indicators.gpkg` (residential and functional proximity layers), the original demo JSON and the interaction policy. 1,728 and 6,648 cells. Latest integrated library, published assessments, local mobility repair and PyQGIS execution were not available for inspection at this checkpoint. The demo uses four inputs already present in the earlier dataset; mobility and morphology are not scored. Local execution must verify stored scores, raw inputs, geometry and IDs against the current library. No independent observed contact or campaign outcome data.

## 2. Reference models and interpretation
B01: total residential population density. B02: primary target (15–24) residential density. B03: demo contact-only utility (equal food service and transport context weights); an internal ablation, not an independent centrality measure. Compare rank correlation (Spearman with average tied ranks) and top-decile membership (ceil(0.10 × scored cells), score descending and grid_id ascending as deterministic tie break). Top membership does not represent a fixed area or an optimal selection. Tied scores at the cutoff can change membership under another tie rule.

| Resolution | Scenario | Baseline | Spearman | Top overlap |
|---|---|---|---:|---:|
| 250 | Audience priority | B01 | 0.9418 | 133/173 (76.9%) |
| 250 | Audience priority | B02 | 0.9386 | 131/173 (75.7%) |
| 250 | Audience priority | B03 | 0.8485 | 72/173 (41.6%) |
| 250 | Contact priority | B01 | 0.8668 | 72/173 (41.6%) |
| 250 | Contact priority | B02 | 0.8572 | 68/173 (39.3%) |
| 250 | Contact priority | B03 | 0.9362 | 128/173 (74.0%) |
| 125 | Audience priority | B01 | 0.9192 | 517/665 (77.7%) |
| 125 | Audience priority | B02 | 0.9158 | 519/665 (78.0%) |
| 125 | Audience priority | B03 | 0.8370 | 250/665 (37.6%) |
| 125 | Contact priority | B01 | 0.8369 | 278/665 (41.8%) |
| 125 | Contact priority | B02 | 0.8273 | 273/665 (41.1%) |
| 125 | Contact priority | B03 | 0.9294 | 476/665 (71.6%) |

Earlier diagnostics: 250 m youth/adult density Spearman 0.988, AF vs total density 0.995, food/transport context 0.743. The demographic model offers limited segment differentiation in this demonstration. Changes in ranking are evidence of computational differentiation, not commercial improvement. No artificial decorrelation or forced divergence is recommended. Future campaign-specific criteria should be justified through target concentration, composition and/or functional hypotheses with explicit evidence limitations.

## 3. Sensitivity design
For each original scenario, use the three permitted weight groups from the interaction policy: AF 20–80%, youth 50–90%, food 25–75%; complementary weights sum to one. Evaluate 27 combinations (lower/reference/upper in each group), and six one-at-a-time weight extremes. Threshold test is internal only: each of the four saturation highs multiplied by 0.8 or 1.2 independently, then all four jointly at each factor (10 tests); fixed weights, functions and zero lower breakpoints. These perturbations are experimental ranges, not confidence intervals. No stochastic sampling or implied probability distribution. Preserve the original configurations. Use identical thresholds across resolutions; previously calculated cross-resolution area-weighted absolute mean differences were about 0.0114 (audience) and 0.0110 (contact), after aggregating 125 m scores to 250 m. This is a separate numerical stability test, not higher accuracy of source data.

| Resolution | Scenario | Minimum top overlap, joint weights | Minimum top overlap, thresholds | Default top cells selected in all 27 weight tests |
|---|---|---:|---:|---:|
| 250 | Audience | 45.7% | 82.1% | 49/173 |
| 250 | Contact | 45.1% | 90.2% | 49/173 |
| 125 | Audience | 44.8% | 78.3% | 186/665 |
| 125 | Contact | 47.2% | 90.8% | 186/665 |

Frequency per cell = number of designed tests where cell is in top decile / number of designed tests. Weight frequency and threshold frequency are separate; neither is probability of success. Broad policy ranges can alter more than half of original top cells. The stable core is useful as a diagnostic, not a mandatory filter or proof of true suitability. Do not select one scenario as a real expert recommendation without a real briefing.

## 4. Territorial units
Take the default top 10% of scored cells per scenario (not the stable core). Link only grid-neighbor cells that share more than 0.01 m of actual polygon intersection length; diagonal neighbors do not connect. Union components; confirm total area against source cells. Rank components by area-weighted mean original score, with deterministic tie break. Flag areas below 50,000 m², do not delete; this is an exploratory minimum-size flag, not a requirement, and single full 250 m cells exceed it while single 125 m cells do not. Area-weighted mean raw values and effective utility contributions describe each zone, not population sums or distinct POI counts across overlapping neighborhoods. Contribution means sum to mean score. A large component may contain multiple distinct local contexts; no automatic administrative or commercial site labels.

| Resolution | Scenario | Top cells | Components | Components >= 5 ha | Largest component (km²) | Total selected area (km²) |
|---|---|---:|---:|---:|---:|---:|
| 250 | Audience | 173 | 43 | 43 | 4.313 | 10.728 |
| 250 | Contact | 173 | 7 | 7 | 9.938 | 10.813 |
| 125 | Audience | 665 | 98 | 31 | 2.828 | 10.322 |
| 125 | Contact | 665 | 16 | 6 | 9.469 | 10.391 |

Independent geometry test on earlier GPKG with Shapely; area conservation passed. A single giant component, especially contact priority, is not sufficiently operational as a recommendation by itself. Interpret it as a broad priority belt, then use detailed local diagnostics and agency requirements. Do not impose arbitrary subdivision solely to produce a neat shortlist.

## 5. Local execution and acceptance
`07_scripts/validate_assessment_demo_v01.py` selects a published manifest, reads the current assessment and integrated library, checks the four stored raw inputs and recomputes scores to 1e-9. Outputs separate `04_models/validation_demo_01_v01_<res>m.gpkg`, two robustness and two zone layers (one per original scenario), plus baseline, sensitivity, zone CSVs and validation manifest in `08_documentation/`. No overwrite of published assessment. Run for both resolutions. Check top counts, component counts, area and scores against the independent reference; investigate deviations, including numerical ties, rather than silently accepting them. Script syntax and pure numerical/geometric logic tested independently; QGIS writer/rendering and current local dataset remain unverified. If a partial write occurs, preserve its outputs and check integrity before rerun.

## 6. Next validation gates
- Technical: inspect the latest integrated library, published assessments, manifests, QA and repaired local scripts. Verify explorer reset and exported variant reproduction.
- Construct validity: justify each criterion using the actual campaign decision, appropriate geography of audience, provenance, uncertainty, redundancy and feasible competing alternatives. Assess whether the model adds decision-relevant information beyond baselines. Do not claim observed audience from OSM or resident densities.
- External: expert/agency review of zones and alternatives, operational feasibility and eventual observed campaign outcomes where available. Do not infer success, contact counts, ROI or causal effect from score or robustness alone.
- Release: preserve code/data/config snapshots, checksums, environment, relative paths and restore test. Record unresolved licenses and source metadata. Freeze technological expansion after local acceptance; further features need a demonstrated decision or operational need.
