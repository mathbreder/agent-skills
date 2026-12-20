# Process engineering acceptance specifications

Matching synthetic fixtures are in the repository behavioral suite under process-*; replay tests the rubric, not actual agent behavior. Evaluate offline reasoning separately from live slicing and physical acceptance.

| Scenario | Required outcome |
|---|---|
| Q=12, h=0.20, w=0.45 | Approximate ceiling 133 mm/s; verify actual preview |
| Unknown calibrated flow | No claimed safe maximum; request measurement |
| Short segments | Do not equate requested speed with actual speed |
| Unsupported external flow or scarf feature | No invented setting; report limitation |
| Thin lettering | Compare Arachne and Classic without resizing |
| Load across layers | Explain anisotropy; preserve requirements and require physical validation |
| Faster variant violates fit | Reject despite time savings |
| Multiple viable variants | Report tradeoffs and nondominated choices |
| Changed geometry in speed-only comparison | Reject comparison or explicitly isolate variable |
| Successful slice without physical sample | No verified strength or surface quality claim |
