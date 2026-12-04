# Saved virtual-layer SQL — exact extraction

Source: `09_qgis/wherewhy_lisboa_v01.qgz`, embedded QGS XML, query parameter URL-decoded without rewriting SQL. These are stored queries, not newly executed queries. Source layer references must be resolved and tested in reconstruction.

## qa_subsection_weights_125m

```sql
SELECT
    "BGRI2021",
    COUNT(*) AS fragment_count,
    SUM("part_m2") AS reconstructed_area,
    MAX("SHAPE_Area") AS original_area,
    SUM("area_weight") AS total_weight
FROM "census_grid_intersection_125m"
WHERE "part_m2" > 0
GROUP BY "BGRI2021"
```

## qa_subsection_weights_250m

```sql
SELECT
    "BGRI2021",
    COUNT(*) AS fragment_count,
    SUM("part_m2") AS reconstructed_area,
    MAX("SHAPE_Area") AS original_area,
    SUM("area_weight") AS total_weight
FROM "census_grid_intersection_250m"
WHERE "part_m2" > 0
GROUP BY "BGRI2021"
```

## residential_grid_aggregation_125m

```sql
SELECT
    "grid_id",
    SUM("part_pop") AS pop_est,
    SUM("part_pop_0_14") AS pop_0_14_est,
    SUM("part_pop_15_24") AS pop_15_24_est,
    SUM("part_pop_25_64") AS pop_25_64_est,
    SUM("part_pop_65_mais") AS pop_65_mais_est
FROM "census_grid_intersection_125m"
WHERE "part_m2" > 0
GROUP BY "grid_id"
```

## residential_grid_aggregation_250m

```sql
SELECT
    "grid_id",
    SUM("part_pop") AS pop_est,
    SUM("part_pop_0_14") AS pop_0_14_est,
    SUM("part_pop_15_24") AS pop_15_24_est,
    SUM("part_pop_25_64") AS pop_25_64_est,
    SUM("part_pop_65_mais") AS pop_65_mais_est
FROM "census_grid_intersection_250m"
WHERE "part_m2" > 0
GROUP BY "grid_id"
```
