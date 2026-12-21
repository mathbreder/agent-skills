# Nesting Acceptance Criteria

1. Independent brute-force triangle/segment oracle confirms zero proven collisions and satisfied positive clearance across every placement.
2. Concave L/U parts pass AABB false-positive checks without overlapping true geometry.
3. True through-holes accept smaller fitting parts only when clearance and toolpaths permit; covered cavities reject interior placements.
4. Incompatible thermal/machine/bed/sequence mixes are partitioned or rejected when forced onto one plate.
5. Same seed produces identical placements across repeated runs.
6. Benchmark compares at least two strategies (plus optional native Arrange where available) on identical inputs/constraints, reporting plate count, utilization, runtime, peak memory, unplaced items, and repeatability.
