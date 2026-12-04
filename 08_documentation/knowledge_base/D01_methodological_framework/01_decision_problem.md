# D01.01 — Decision problem and scientific positioning

**Revision:** r0.1 · **Related:** DEC-01, DEC-02, DEC-03, DEC-05, DEC-07; PROC-MOD-01, PROC-MOD-02, PROC-XFER-01.  
**Evidence:** EVID-04 §§0, 2, 4; EVID-05 §§1–4, 8, 11, 14; EVID-06 §§2–3; EVID-01 final engine and demonstration configurations. See the references page.

## 1.1 What the method is intended to improve

A marketing team frequently needs to translate an ambiguous commercial brief into decisions about geographical concentration, context and location. The relevant problem is not simply to display a population distribution or find a busy street. It is to define which geographical alternatives are relevant to the specific objective, which evidence can distinguish them, which trade-offs are acceptable, and how the resulting preference can be explained to a decision-maker.

where&why is a territorial intelligence and spatial decision-support method for that translation. It has a reusable territorial measurement infrastructure and a configurable, expert-defined decision model. A territory is not intrinsically good or bad; an area can be suitable for one briefing and inappropriate for another. A model therefore does not start with a fixed global ranking of cities or neighbourhoods.

The initial buyer and user hypothesis is an agency or marketing planning team that needs to prioritize areas or compare available locations. The operational value proposition is to reduce unsupported assumptions and make decisions reproducible, comparable and explainable. Neither the existence of this need in every agency nor the size of any commercial benefit has yet been established by the MVC.

The scientific tradition is spatial multicriteria decision analysis (GIS-MCDA), which connects geographical evidence to a structured decision model [R01]. The present contribution is an application-specific workflow, not an assertion that weighted sums, spatial joins or suitability maps are novel. The application-specific distinction between residence, functional context and operational feasibility is an explicit design choice of where&why, not a theorem derived from the literature.

## 1.2 Formal specification of a decision

Define a decision instance by the tuple (notation introduced here for documentation, not a literal JSON schema):

$$
\mathcal D=(m, O, U, T, \mathcal S, \mathcal I, F, W, H, Q)
$$

| Symbol | Meaning | Example in MVC 0.1 |
|---|---|---|
| m | Assessment modality | A |
| O | Decision objective | Preselect territories for a hypothetical cultural/recreational activation |
| U | Universe of alternatives | Clipped analysis grid of Lisbon |
| T | Temporal reference or supported observation period | Static mixed-source snapshot; no time-varying model |
| S | Audience profiles | Residents aged 15–24 and 25–64 |
| I | Selected indicator definitions and values | Two age densities, two mapped proximity counts |
| F | Preference functions and breakpoints | Increasing saturation, 0 to specified upper breakpoint |
| W | Hierarchical normalized weights and scenario priorities | Audience weights, criterion weights and dimension weights |
| H | Mandatory admissibility conditions | No operational constraints implemented in v1 |
| Q | Evidence, coverage, provenance and uncertainty information | Catalogue, diagnostic fields, QA, declared limitations |

This notation separates the decision specification from the implementation. A briefing is only meaningful once the alternatives, evidence and interpretation are explicit. Changing the objective, eligibility, selected indicators, functions or evidence snapshot can change the decision problem itself; changing weights within an approved policy explores preferences within a fixed problem.

For Modality A the spatial unit is denoted g. The selected raw territorial measurements form a vector x(g). For each defined scenario r the model returns a dimensionless preference score S_r(g), separately reported partial scores, and an assessment status. Where a selected criterion is absent, the implemented score is NULL rather than a numerical substitute. The current score is not a calibrated probability and does not have a population, currency or exposure unit.

## 1.3 Descriptive, evaluative and prescriptive layers

Keep three operations distinct:

| Layer | Question | Example |
|---|---|---|
| Description | What is measured or estimated? | 100 mapped food-service points within a 600 m Euclidean radius |
| Evaluation | How desirable is this measurement under the brief? | A bounded increasing preference up to a stated threshold |
| Recommendation | What should the decision-maker investigate or do? | Consider the area, subject to evidence quality and operational verification |

The measurement must remain accessible even after evaluation. A criterion is not merely an indicator field: it is that field assigned a decision role, a transformation, a weight, a missing-value rule and a rationale. A criterion with high numerical variation may be irrelevant to a particular campaign. Conversely a commercially essential criterion may not be represented by any available indicator; this is a reason to narrow or decline the assessment rather than fabricate an input.

The score provides a conditional ordering (with possible ties), not an instruction to spend money. An expert recommendation additionally requires a comparison with plausible alternatives and evidence of limitations, feasible scope and practical follow-up. The MVC's original demonstrator is synthetic and exploratory; it is not itself a client recommendation.

## 1.4 What the current method does not estimate

The following quantities require separate evidence and modelling: observed person counts, trajectories, pedestrian or vehicle flow, audience exposure to a particular face of a support, unique reach, impressions, sales, conversion, causal campaign uplift and return on investment. A high suitability score is not an estimate of any of them. A score of 0.8 is not an 80% chance of success. Two units with scores 0.8 and 0.4 do not imply twice the expected audience or profit.

Likewise, comparing a multicriteria score with a simple baseline describes how the method changes the priority list; it does not establish that the revised list performs better in the field. Demonstrating a causal effect would require an appropriate study design and outcome measures, not merely a more detailed map.

## 1.5 Decision lifecycle and reproducibility

The conceptual sequence is:

```text
Decision brief and universe
  -> audience profiles and testable territorial hypotheses
  -> source/evidence assessment
  -> reusable territorial measurements
  -> expert selection, preference functions and weights
  -> immutable published reference
  -> permitted exploratory variants and explanation
  -> shortlist / geographical recommendations with limitations
  -> operational and outcome verification (when available)
```

The territorial library is built before campaign-specific weighting. Its values should not be redefined each time a client adjusts a preference. The reference configuration identifies the registered territory, resolution, data contract, criteria and scenario. An exploration does not create an equivalent expert recommendation. The reference is preserved, and a saved variant carries its provenance.

Current implementation uses QGIS, PyQGIS, GeoPackage, JSON and CSV. These are implementation choices; the methodological distinction between measurement, preference and recommendation should survive a different storage or interface stack. Reproduction requires the same source snapshots, transformations and contracts. A new snapshot is an updated analysis, not a guaranteed numerical reproduction.

## 1.6 First expert checkpoint (PROC-MOD-01, conceptual specification)

Before selecting indicators, produce a short decision statement answering: who is deciding; what alternative is selectable; what is the objective; who is the audience; what location and period are relevant; which observations are available; what is unknown; which requirements are mandatory; and what the output can legitimately support.

**Accept:** a well-delimited problem whose output is consistent with the decision. **Stop:** the brief asks for actual impressions but only resident estimates and POIs are available, or legal feasibility is mandatory and unknown. Reframe the task explicitly, acquire new evidence, or decline the claim. Do not silently relax the requirement in the scoring engine.

**Transfer:** repeat the decision statement for each campaign and territory. A reusable methodology is not a universal indicator weighting scheme. D05 will operationalize this as a briefing form, evidence check and expert configuration walkthrough.
