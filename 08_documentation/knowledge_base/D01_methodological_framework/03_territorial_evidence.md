# D01.03 — Territorial geographies and evidence

**Revision:** r0.1 · **Related:** DEC-02, DEC-03, DEC-05; DEF-01–05; PROC-DEM-01, PROC-FUNC-03, PROC-FUNC-04, PROC-MOB-01, PROC-MOD-01.  
**Evidence:** EVID-05 §§3, 8; EVID-06 §§3.1–3.5; EVID-01 catalogue, library QA, briefing and indicator-building scripts.

## 3.1 Three geographies, not three interchangeable data layers

| Geography | Target construct | Available evidence in Lisbon | Main limitation |
|---|---|---|---|
| Residential | Where people are registered as living and their aggregate characteristics | INE 2021 census estimates redistributed to grids | Not who is present at a particular time or on a street |
| Functional | Where urban activities and structural opportunities are located | OSM mapped activities, transport, road structure, land and buildings | Mapped objects and conditions, not actual attendance, trips or contact |
| Temporal | How presence, activities and opportunities vary by time | No explicit time-dependent indicator model implemented | Static snapshots cannot generate justified hourly presence |

The rationale is to avoid an inappropriate equivalence between a residential area and the activity space of its residents or visitors. The uncertain geographic context problem described by Kwan [R02] is relevant as a scientific warning about the spatial and temporal mismatch between fixed geographical units and actual experiences. It is not a validation of the where&why indicators or a marketing exposure model.

## 3.2 Residential geography

The current residential block contains 14 measures: estimated total and four age-band counts, five corresponding densities, and four age-band proportions. The source supports age-based aggregate characterization, not income, education, employment, purchase intention, consumer preferences or observed mobility. Every estimate is subject to the original census reference and spatial allocation assumptions.

For each age segment s and analysis cell g, the model can represent estimated residents P_s(g), resident density D_s(g) or population proportion R_s(g). They answer different questions:

- Count: how many estimated residents of the segment are allocated to the cell?
- Density: what is the estimated concentration per effective area?
- Share: what proportion of estimated residents belongs to the segment?

A cell with 10 target residents among 10 has a share of 100%, while one with 100 among 500 has 20%. A share-based priority and count-based priority could reverse the ranking. Neither is universally correct. Density can help compare clipped cells of unequal area, but a small sliver may be unstable and should not be treated as a full-size purchasable location. D01.05–06 and D02 will specify the denominator, conservation rules, and undefined shares.

The population allocations are modelled, not observed within individual cells. A finer grid subdivides estimated values; it does not create new demographic observations. Do not identify individual characteristics or purchasing behaviour from area aggregates (ecological inference problem).

## 3.3 Functional geography

Functional conditions are mapped from a versioned taxonomy and geometries. Counts, occupancy, proximity, mobility structure and experimental network accessibility characterize different aspects of context. These measurements can inform audience hypotheses or contact opportunity, depending on the brief. Their catalogue `candidate_role` is a suggestion, not a universal assignment. Do not automatically use every indicator in a score.

| Attractor | Potential evidence if available | What cannot be inferred merely from its mapped existence |
|---|---|---|
| Higher education | Institution location, enrolment, calendar, entrances | Number of students present on the street or their purchases |
| Employment pole | Workplace jobs, building use, operating hours | Actual workers present on a particular date |
| Food service | Mapped restaurant/café objects, capacity if known | Customers, turnover, dwell time or footfall |
| Public transport | Mapped stops/accesses, routes and scheduled supply if available | Passenger counts, service reliability, exposure to a support |
| Retail complex | Extent, entrances, tenant mix and hours | Measured visits or purchases |
| Cultural venue / event | Capacity, schedules, tickets or actual attendance if available | Actual attendance from capacity alone |

OSM points and polygons may describe the same real-world entity or represent several distinct elements of one facility. The current indicator family uses defined record-level counting/union rules, not a comprehensive unique-venue entity-resolution system. An OSM zero generally means no matching mapped record was counted under the specified rule; it does not guarantee real-world absence.

The municipal education and metro layers are supplementary, not the source of the current functional indicator families. The education layer's EPSG:4326 exception is retained in the frozen release; metric integration would first require an explicit reprojection and entity/attribute review. D02 will document its source and actual role.

## 3.4 Temporal geography and mixed-vintage evidence

Let x_j(g,t) be the value of an indicator valid for time t when evidence genuinely supports that representation. A dynamic assessment could use a time-specific population, observed flow or service supply. MVC v1 instead uses x_j(g) from a static library. The census reference year and the OSM/municipal snapshots have different temporal meanings. A mixed-vintage library is not a single contemporaneous measurement of the city.

For later temporal extension (proposed), define the time interval and calendar, the measurement's reference period and representativeness, spatial support, coverage and uncertainty. Distinguish a schedule (planned service) from observed operation and from measured passenger demand. GTFS data may describe service timetables, not actual ridership. Do not synthesize hourly curves from annual census estimates without an explicit defensible model, calibration and validation.

## 3.5 Audience profiles and evidential chain

A profile is a campaign-defined target construct, not necessarily a statistical population category. A useful specification records: segment ID and label, commercial rationale, desired behaviour or relationship to objective, observable attributes, representable attributes, geography and time, candidate indicators, evidence grade, overlaps, excluded assumptions and strategic priority.

Example: a brief targets university students aged 18–25. The 15–24 census band is not the same target: it includes non-students and ages 15–17, excludes age 25, and represents residence. Higher-education POIs indicate institutions, not numbers of students. An honest configuration could explicitly use those as partial and indirect evidence, change the target formulation, or require enrolment and attendance data. It cannot rename those fields into an observed student population.

Multiple audience profiles may overlap; even disjoint residential age bands do not represent a disjoint daytime audience. Strategic priorities are preferences. They are not sample shares, population proportions, probabilities, impressions or deduplicated reach.

## 3.6 Evidence types: record status separately from inference

The historical technical brief requires observed/modelled/proxy/unavailable labels. A useful operational refinement is to treat evidence provenance and inference status separately (proposed documentation convention, not a new implemented database schema).

| Type | Definition | Example |
|---|---|---|
| Observed/reported | Measurement or record from a named provider, with scope | Census aggregate or mapped feature record |
| Derived/modelled | Transformation using stated assumptions | Population allocated to grid, network shortest distance |
| Proxy | Measure used indirectly to represent a different construct | Mapped food-service concentration as structural contact context |
| Unavailable | Required evidence not present or not usable | Observed pedestrian flow |

A single field can be derived and used as a proxy simultaneously. A mapped record is not an observed count of visitors. An estimate can be valid for its own construct while invalid as a measure of a different construct. Record source date, spatial/temporal support, unit, processing, quality, limitations and the campaign-specific link to the construct. D02 provides the individual indicator catalogue; D05 will require the rationale for each selected criterion.

## 3.7 Missingness, zero and uncertainty

Distinguish at least the following:

- Numerical zero: the implemented measure returned zero within its scope (e.g. no matching mapped points in the radius).
- NULL due to censoring: a nearest-distance measure may be undefined because no matching object was found within the search cap.
- NULL due to unavailable network measurement: an anchor could not be connected to the experimental network, for example.
- Undefined ratio: no suitable denominator, e.g. a resident share in a cell with zero estimated residents.
- Not assessed: an entire construct such as site feasibility is outside the current model.
- Uncertain non-null value: a source may be incomplete while still returning a number.

The current evaluator strictly propagates NULL for a selected criterion; it cannot detect all uncertain non-null values. It does not assign a confidence probability to the score. A separate quality report, diagnosis and evidence review remain necessary. A zero mapped count should never be described without the mapping qualification. If an inaccessible network location returns NULL, replacing it with a large distance to penalize it would change the model and misrepresent why it was missing.

## 3.8 What is implemented in the territorial library

The seven blocks contribute 337 indicators **per** resolution. The counts come from the supplied catalogue and integrated-library QA, not seven independent population datasets:

| Block | Indicators | Construct |
|---|---:|---|
| Residential | 14 | Estimated residents, density and composition |
| Functional presence | 167 | Mapped point counts and family density |
| Functional occupation | 36 | Union areas and effective-area shares |
| Functional proximity | 75 | Euclidean nearest distance and context counts |
| Mobility structure | 12 | Mapped network lengths and line density |
| Mobility accessibility | 9 | Experimental network nearest distance and reachable counts |
| Territorial morphology | 24 | Building/land/water area and share |

The original demo uses four of these 337 measures. The remaining fields are potential evidence, not implicit contributions to the score. Their existence does not establish fitness for any particular campaign. The later catalogue will provide every individual definition and calculation family.

## 3.9 Evidence acceptance checkpoint

For each proposed criterion, record (1) intended construct, (2) actual measure and units, (3) spatial and temporal support, (4) direct/indirect relationship and assumptions, (5) missing/zero semantics, (6) alternative evidence, (7) rationale for keeping or rejecting it. Accept only if the intended claim is commensurate with the evidence. Where the relation is indirect, disclose it and, for important decisions, validate against independent observations. A high score based on incomplete evidence must not be presented as high confidence.

**Transfer:** local data sources, definitions, completeness, census years, geocoding, categories and available temporal information must be assessed anew. Preserve the distinctions between geographies, not the Lisbon data inventory by default.
