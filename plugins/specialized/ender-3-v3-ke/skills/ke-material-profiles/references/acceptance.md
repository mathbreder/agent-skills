# Acceptance specifications

Matching ke-profile-* fixtures exercise the synthetic rubric, not observed agent or physical performance.

- Wrong printer or unknown nozzle: no KE preset claim.
- PLA supplier range differs from generic recommendation: use compatible supplier data.
- PETG plate release unknown: flag pending.
- TPU95A feed instability: investigate feed before increasing speed.
- ABS/ASA without suitable ventilation or thermal environment: do not recommend proceeding.
- Unknown flow ceiling: no validated production speed.
- Measured value exceeds hardware rating: reject.
- Firmware lacks pressure advance: mark not applicable or pending with reason.
- Any variant fails dimensions or other hard requirements: reject regardless of speed.
- Balanced candidate is dominated by another candidate on time, material and verified quality: reject or revise it.
- Balanced lacks physical quality evidence: label provisional, not validated.
- Balanced is not an arithmetic average of settings; preserve critical feature limits.
- Changed nozzle or filament: invalidate affected measurements.
- Missing optional generic plugin: standalone workflow remains usable.
- No physical acceptance or schema validation: no executable preset publication.

- Mixed layout in a process-only comparison: reject attribution; require separate layout experiment, normalized equivalent accepted outputs and physical requalification.
