# D01.02 — Assessment modalities and admissible alternatives

**Revision:** r0.1 · **Related:** DEC-01, DEC-03; DEF-06, DEF-08; PROC-MOD-01, PROC-XFER-01.  
**Evidence:** EVID-04 §2, EVID-05 §§2, 4, 5; EVID-06 §§2.1–2.2; historical user clarification of 2026-11-22; EVID-01 `run_territorial_assessment_v01.py:validate()`.

## 2.1 One infrastructure, two different decision problems

| Attribute | A — Territorial Assessment | B — Location Assessment |
|---|---|---|
| Universe | Open geographical study area | Closed set of concrete alternatives supplied/verified for the same decision |
| Question | Where should a campaign concentrate geographically? | Which available and compatible options should the agency choose? |
| Spatial support | Cells, areas or other justified territorial units | Individual points/supports and their appropriate areas of influence |
| Core evidence | Audience, activities, morphology, mobility/context | Relevant territorial evidence plus inventory, support and operational attributes |
| Inventory dependency | No preselected commercial points required | Essential; candidates must be purchasable/eligible and comparable |
| Output | Maps, priority territories, scenarios, explanations | Conditional ranking/shortlist of eligible candidates; costs/coverage if supported |
| Channel scope | May inform multichannel geographic planning, not predict performance without channel data | Circumscribed to the compatible format being selected |
| MVC status | Implemented subset of Modality A | Conceptual only; not implemented |

They can be commissioned separately. B need not be preceded by A; A does not require that a suitable support be available in every high-scoring area. Shared territorial data do not imply identical criteria or aggregation rules.

## 2.2 Modality A: open geographical assessment

Let Ω be the defined study territory, and let G be the set of its analysis units. The universe is open in the commercial sense: it is not limited to a vendor's existing inventory. It is still geographically bounded by Ω and the analysis contract. A context buffer used to obtain neighbouring features is not an enlargement of the decision universe.

$$
U_A=\{g\in G:\operatorname{area}(g\cap\Omega)>0\}
$$

This is the conceptual universe for the current clipped-grid approach. The actual grid keys and geometries are registered in the territorial profile. A cell can be evaluated under several scenarios with the same evidence. The method may identify adjacent high-priority cells and merge them into zones for communication, but a zone is not a licensed activation site and does not resolve a specific procurement decision.

The current pilot evaluates 1,728 cells at 250 m and 6,648 at 125 m. These are counts of the supplied Lisbon snapshot, not general rules. The two resolutions are separate analytical supports, not interchangeable points. Site feasibility is not assessed; the current engine does not implement mandatory exclusions. If a brief requires restrictions that cannot be represented, the expert must explicitly restrict the intended task or stop; a score from v1 cannot certify eligibility.

### Illustrative use

A cultural programme needs a geographical shortlist for further investigation of urban activations. It does not yet know the individual rentable venues or media supports. Assess the relevant population and functional context across the study territory; then inspect the candidate zones and operational options. This is A. If the programme instead asks where 20 available, identical-format posters should be bought, the question has changed to B.

## 2.3 Modality B: a closed, commercially admissible set

**Historical requirement:** the user's clarification of 22 November supersedes broader candidate-site language in the earlier strategic document. Each B analysis must compare only concrete options commercially purchasable and compatible with the same format and briefing. Do not mix billboards, mupis, event spaces and sampling activations in one undifferentiated ranking.

Proposed formalization (not implemented): let C be the candidate inventory and E_i the verified eligibility state of candidate i under the format, period and mandatory requirements. Use three states, eligible, ineligible and unresolved. The admissible decision universe is

$$
U_B=\{i\in C:E_i=\mathrm{eligible}\}.
$$

Candidates whose eligibility is unresolved must be reported separately and confirmed before a purchase recommendation. Ineligible candidates are excluded for explicit reasons. Eligibility is not a benefit criterion to compensate with a high audience score. Availability must be checked for the relevant campaign dates, not assumed from the existence of a support on a map.

A future candidate record should have a stable ID, location/geometry, format/class, evidence of purchase eligibility, availability interval, price basis (including comparable duration and units), supplier, mandatory restrictions, candidate-specific attributes and provenance. This is a proposed contract, not an existing file or schema.

### Five analytical components

| Component | Purpose | Examples and caution |
|---|---|---|
| Eligibility | Define admissible options | Compatible format, permission, availability, minimum requirements |
| Territorial fit | Measure appropriate surrounding context | Audience fit or functional context; not audience on the support |
| Support attributes | Represent candidate-specific performance conditions | Orientation, sightlines, dimensions, access, illumination; require data |
| Economic efficiency | Compare cost against a justified benefit measure | Cost per unit of observed reach only if reach is independently supported |
| Evidence quality | Indicate what is verified and what is unknown | Supplier claims, observed data, proxy and missing fields |

The analyst must not infer the exposure of a support from the score of the cell containing it. The cell's context can be useful evidence, but an actual support has a direction, location, access and effective field of visibility that may differ sharply from its neighbours. Network and line-of-sight methods would need their own validated inputs. No such site-specific model is implemented in MVC 0.1.

### Ranking is not portfolio optimization

For individual comparison, an expert may define a preference value V_i on eligible candidates; a high rank is relative to that inventory, not proof of absolute adequacy. If all options fail essential performance expectations, recommend none or obtain a new inventory.

Selecting several supports is a distinct constrained optimization problem. A purely illustrative additive formulation is

$$
\max_{z_i\in\{0,1\}}\sum_{i\in U_B} V_i z_i,\qquad \sum_{i\in U_B}c_i z_i\leq B.
$$

Here z_i denotes selection, c_i the comparable cost, B the budget. This is not the current algorithm and is only appropriate if the defined benefit is additive across selected supports. Summed suitability may double count the same audiences or contexts. A realistic coverage objective can instead be a set function F(Z) of selected locations, where incremental benefit is F(Z ∪ {i}) − F(Z). Such an objective requires credible information on overlapping reach or the explicitly chosen coverage proxy; the MVC does not supply it. Do not label suitability per euro as ROI, or sum preference scores as impressions.

## 2.4 Modality selection checkpoint

| Brief | Correct response |
|---|---|
| Identify where to focus a city-wide student awareness campaign before locations are known | A, with suitable audience evidence and declared limitations |
| Compare 25 available mupis of the specified format for a fixed period | B, once eligibility and format are confirmed |
| Compare posters, event venues and social media audiences in one site ranking | Reject the mixed B universe; separate decision problems or define an explicitly different cross-channel framework |
| Pick a shortlist with the largest measured reach from a list with no reach or visibility data | Obtain evidence or redefine the task to contextual fit; do not claim measured reach |
| Identify the cheapest portfolio covering distinct audiences | Future constrained selection problem, not an individual score ranking |

**Transferability:** the open/closed distinction and compatibility rules are methodological invariants for the defined product. Geometry, inventory, format, cost definitions and context are campaign-specific. A future B implementation should pass its own eligibility, missing-data and economic/coverage validation. Current `validate()` explicitly accepts schema v1 and modality A only, so no B JSON should be submitted to the current engine.
