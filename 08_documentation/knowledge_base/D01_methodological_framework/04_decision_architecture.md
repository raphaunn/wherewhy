# D01.04 — Decision architecture and mathematical contract

**Revision:** r0.1 · **Related:** DEC-03, DEC-05, DEC-06, DEC-07; DEF-06, DEF-07, DEF-09; PROC-MOD-01, PROC-MOD-02, PROC-VAL-01.  
**Primary evidence:** EVID-01 `07_scripts/run_territorial_assessment_v01.py` (`weights`, `preference`, `validate`, `strict_sum`, `evaluate`), original `05_scenarios/briefing_demo_01_v01.json` and `_125m.json`, `indicator_statistics_v01.csv`, `qa_assessment_demo_01_v01_{125,250}m.csv`. EVID-05 §4 and EVID-06 §3 describe the earlier proposed framework; the following implemented equations supersede their illustrative aggregate notation.

## 4.1 Three dimensions, two implemented scores

| Dimension | Intended interpretation | Implementation in MVC 0.1 |
|---|---|---|
| Audience Fit (AF) | Preference based on evidence relevant to intended audiences | Weighted combination of audience-specific scores |
| Contact Opportunity (CO) | Preference based on structural/contextual conditions plausibly supporting contact | Weighted combination of contact criteria; not audience exposure |
| Site / Activation Feasibility (SF) | Physical, legal, commercial and operational feasibility of concrete options | `not_assessed`; no numerical score, no exclusion constraints |

AF and CO must remain interpretable separately even when combined. A high AF with low CO might describe an area with concentrated target residents but little mapped contact context. A high CO with low AF might describe a functional centre whose users are not represented by residential data. Neither establishes that the target is physically present. SF is neither zero nor one: it is unknown/not assessed by the engine. A high combined score cannot establish the existence of an eligible site.

The library contains diagnostic fields (e.g. cell coverage, mapped building share, water share, walk status). In the demo they are copied for review, not transformed into criteria or gates. They must not be interpreted as implicit penalties. The engine rejects a configuration that declares hard constraints or an assessed feasibility status; it does not silently drop them.

## 4.2 Raw measurement and preference transformation

For grid cell g and selected criterion j, let x_j(g) be the raw value with original units. Let a_j and b_j be finite lower and upper breakpoints, with a_j < b_j. Define clamp(y) = max(0, min(1,y)). The implemented transformations are:

**EQ-D01-01 — Increasing saturation**

$$
u_j^+(g)=\max\left(0,\min\left(1,\frac{x_j(g)-a_j}{b_j-a_j}\right)\right).
$$

For x ≤ a the value is 0; between a and b it increases linearly; for x ≥ b it is 1. This is a normative preference scale, not a population normalization or fitted conversion response. Above the upper breakpoint no further advantage is represented by that criterion.

**EQ-D01-02 — Decreasing saturation**

$$
u_j^-(g)=1-\max\left(0,\min\left(1,\frac{x_j(g)-a_j}{b_j-a_j}\right)\right).
$$

For x ≤ a the value is 1, for x ≥ b it is 0. Example: if a distance criterion has a=100 m and b=600 m, 350 m gives 0.5. If proximity is instead undesirable, a different direction is needed. A raw distance censored to NULL cannot be processed by either function; it is not automatically 600 m or worse.

The engine calls these values utilities (`u_` fields). Strictly, absent a probabilistic preference model they are deterministic value/preference scores. A bounded [0,1] scale permits arithmetic across original units but does not prove equal cardinal meaning across constructs. The analyst must justify the relative meaning of a 0-to-1 change before eliciting weights. D01.07 will examine calibration and trade-offs, including deferred intermediate-optimum functions.

## 4.3 Hierarchical aggregation

Let S be the set of audience profiles, J_s the criteria for audience s, and K the contact criteria. Let w_{sj} be the within-audience weights, α_s the strategic audience weights, v_k the contact weights. All are finite and strictly positive in the current engine; they sum to one within each relevant group. The implementation uses absolute tolerance < 1e-9 for sums. Zero-weight criteria are not an accepted means of excluding a criterion; remove the criterion during expert configuration instead.

**EQ-D01-03 — Audience-specific value**

$$
A_s(g)=\sum_{j\in J_s}w_{sj}u_j(g),\qquad \sum_{j\in J_s}w_{sj}=1.
$$

**EQ-D01-04 — Audience Fit**

$$
AF(g)=\sum_{s\in S}\alpha_s A_s(g),\qquad \sum_{s\in S}\alpha_s=1.
$$

**EQ-D01-05 — Contact Opportunity**

$$
CO(g)=\sum_{k\in K}v_k u_k(g),\qquad \sum_{k\in K}v_k=1.
$$

**EQ-D01-06 — Scenario preference**

$$
S_r(g)=\lambda_r AF(g)+\mu_r CO(g),\qquad \lambda_r+\mu_r=1,\quad \lambda_r,\mu_r>0.
$$

λ and μ denote the two dimension weights for scenario r. The earlier conceptual proposal divided weighted sums by the sum of weights. The final implementation requires normalized weights up front, so no additional denominator is used in evaluation. All groups are nonempty; profile and scenario IDs must be unique; a selected indicator ID may appear only once across all audience and contact groups. That prohibition prevents literal duplication but does not resolve statistical or conceptual redundancy between distinct fields.

Because every scored leaf value lies in [0,1] and the positive normalized coefficients form convex combinations, each complete partial or total score also lies in [0,1] (subject to floating-point rounding). This is a property of the model, not an observed range of outcomes.

## 4.4 Contribution and explanation

Expansion of EQ-D01-06 gives

$$
S_r(g)=\sum_{s\in S}\sum_{j\in J_s}\lambda_r\alpha_s w_{sj}u_j(g)+\sum_{k\in K}\mu_r v_k u_k(g).
$$

The global coefficient of a leaf is the product of the weights on its path. Its realized contribution is the coefficient times its value. This distinction matters: an indicator with high declared importance can contribute little in a cell with low preference value. The global coefficients sum to one for a complete configuration. A criterion's contribution can be reconstructed from stored raw/preference fields and the manifest; the engine does not store a separate global contribution column for every leaf.

| Stored field pattern | Meaning |
|---|---|
| `raw_<indicator>` | Original selected indicator value |
| `u_<indicator>` | Transformed preference value |
| `aud_<audience_id>` | Audience-specific aggregate A_s |
| `audience_fit` | AF |
| `contact_opportunity` | CO |
| `audcon_<scenario_id>` | λ × AF |
| `ctccon_<scenario_id>` | μ × CO |
| `score_<scenario_id>` | Combined S_r |
| `score_status` | `scored` or `unscored_missing_criterion` |
| `site_feasibility` | `not_assessed` |

For two cells g and h in the same scenario, each leaf contributes its effective coefficient times the difference in its preference values. The sum explains the difference in their score. This is a model-based accounting decomposition, not a causal explanation of campaign performance. When comparing scenarios with different parameters, use their actual coefficients and values separately; changes in weights and changes in data are different mechanisms.

## 4.5 Missing-data contract

`strict_sum` returns `None` if any of its input values is `None`. Consequently a missing selected audience criterion makes its audience and AF undefined; a missing contact criterion makes CO undefined; either makes the combined score NULL for every scenario. The other dimension may still be defined and its weighted contribution can be stored. There is no implicit zero imputation, redistribution of weights, or ranking among incomparable incomplete cells. The literal null policy in the configuration is `unscored`. Non-finite or invalid numeric values are errors rather than accepted NULL substitutes.

Unselected fields do not affect scoring. In particular, NULL in a diagnostic field does not cause the strict score rule to fire. This is an important distinction between missing required evidence and missing supplementary information. A complete numerical score does not imply that all available information or all relevant real-world conditions are known.

**Proposed future rule:** define mandatory eligibility separately as a tri-state gate (eligible, excluded, unresolved). Compute a recommendation score only for eligible units when feasibility is required. Do not equate excluded with score 0, or unresolved with either exclusion or permission. No such gate is implemented in v1. A later extension needs explicit tests, schema changes and evidence requirements (DEF-06).

## 4.6 Compensatory logic and its assumptions

The weighted sum allows trade-offs between criteria. A low value on one leaf may be offset by high values on others. It is appropriate only where such substitution is acceptable, and the relative value scales and weights are meaningfully specified. Additive value models require suitable preferential independence assumptions; mere statistical independence or low correlation is not sufficient [R03]. Conversely high correlation can suggest double-counting but is not itself proof of preference dependence. The current engine validates numerical and structural consistency, not these substantive assumptions.

For example, high mapped transport concentration cannot compensate for a legally forbidden activation site. Likewise a mandatory audience requirement should not be hidden inside a small positive coefficient if its absence makes the alternative unacceptable. This is why site constraints are conceptually separate and rejected in current configurations instead of silently implemented as a soft score. Preference elicitation should compare meaningful swings over the actual breakpoint intervals rather than use vague notions of importance independent of scale. This is an expert procedure, not an automated result of the MVC.

## 4.7 The original Lisbon configuration (stored evidence)

Objective: preselect territories for a hypothetical cultural or recreational activation without predefined commercial sites. Two profiles represent resident age bands; they are not measured audiences for a real campaign. Both resolutions use identical preference breakpoints and weights.

| Dimension/profile | Indicator | Low | High | Local weight |
|---|---|---:|---:|---:|
| AF / young | `pop_15_24_density_km2` | 0 | 1940 | 1.00 |
| AF / adult | `pop_25_64_density_km2` | 0 | 10174 | 1.00 |
| CO | `poi_f_food_service_pt_r600_n` | 0 | 193 | 0.50 |
| CO | `tr_f_public_transport_pt_r600_n` | 0 | 58 | 0.50 |

The four functions are increasing saturation. The strategic audience weights are 0.70 young and 0.30 adult. The food-service and public-transport measures are counts of mapped elements in Euclidean context, not observed visitors or passenger volumes. Upper breakpoints are based on the 250 m indicator P95 values (1939.9960, 10174.0596, 193, 58 respectively). This is an exploratory scaling choice. It does not show that the campaign has a real response saturation at those values. Reusing the same breakpoints at 125 m isolates the effect of spatial support better than recalibrating to a separate percentile, but does not eliminate all spatial differences.

| Scenario | λ AF | μ CO | Effective young | Effective adult | Effective food | Effective transport |
|---|---:|---:|---:|---:|---:|---:|
| `audience_priority` | 0.65 | 0.35 | 0.455 | 0.195 | 0.175 | 0.175 |
| `contact_priority` | 0.35 | 0.65 | 0.245 | 0.105 | 0.325 | 0.325 |

These parameters do not generalize to other campaigns. Both are published synthetic reference scenarios; choosing the contact-priority scenario is not evidence that it is commercially optimal. The final explorer allows authorized adjustments from a selected reference, without changing its published configuration. Its mathematical normalization contract is the subject of D01.08.

## 4.8 Worked teaching example (not a measured cell)

Consider a hypothetical cell with raw values young density 970 residents/km², adult density 5087 residents/km², 193 mapped food-service points and 29 transport elements within 600 m. The inputs were deliberately chosen to simplify arithmetic; they do not represent a known grid ID.

| Leaf | Raw | Preference |
|---|---:|---:|
| Young | 970 | 970/1940 = 0.5 |
| Adult | 5087 | 5087/10174 = 0.5 |
| Food service | 193 | 193/193 = 1.0 |
| Transport | 29 | 29/58 = 0.5 |

AF = 0.70 × 0.5 + 0.30 × 0.5 = 0.5.

CO = 0.50 × 1.0 + 0.50 × 0.5 = 0.75.

Audience-priority score = 0.65 × 0.5 + 0.35 × 0.75 = 0.5875.

Contact-priority score = 0.35 × 0.5 + 0.65 × 0.75 = 0.6625.

The four leaf contributions to the first score are 0.2275, 0.0975, 0.1750 and 0.0875; to the second they are 0.1225, 0.0525, 0.3250 and 0.1625. They sum exactly to the respective scores in decimal arithmetic. The difference of 0.075 is caused by altered dimension preference, not new territorial data or increased campaign reach. If the transport value becomes NULL, CO and both combined scores become NULL while AF remains 0.5. If transport becomes a valid measured zero, CO becomes 0.5 and both scores are 0.5. These are different states.

## 4.9 Computational checkpoints and implementation trace

The following checks are appropriate for the pure mathematical functions before using any spatial deployment. They were executed against the supplied final Python evaluator in library mode without invoking QGIS. See the accompanying verification CSV and references page for the precise scope. Tests do not rebuild or recalculate the spatial library.

1. Increasing/decreasing endpoint, midpoint and clipping tests.
2. Rejection of reversed breakpoints and nonfinite raw values.
3. Strict NULL behavior and explicit valid zero behavior.
4. Exact worked example and dimension contribution reconciliation.
5. Configuration validation using the actual 337-indicator catalogue and declared diagnostic columns; reject repeated indicators, non-normalized weights, B and hard constraints.

Stored Lisbon QA reports 1,728 scored / 0 unscored cells for 250 m and 6,648 / 0 for 125 m, under both original scenarios. Means at 250 m are 0.2822961 (audience) and 0.3033447 (contact); at 125 m 0.2821518 and 0.3071429. The reported min/max are 0/1. These are checks on this snapshot, not acceptance thresholds for new campaigns. The current four selected criteria have no NULL in the stored statistics; that does not establish universal completeness across all 337 fields. D04 will evaluate the wider evidence, baselines, sensitivity and independent reconstruction limitations.

**Transfer checkpoint:** preserve the equations, units, strict missingness and configuration invariants if the current decision contract is adopted. Reconsider the selected constructs, direction, breakpoints, strategic priorities, trade-offs and operational constraints for each context. An alternative nonadditive method or a mandatory gate constitutes a changed contract that must be separately documented and validated. Never make the model more flexible by silently overriding the expert reference.
