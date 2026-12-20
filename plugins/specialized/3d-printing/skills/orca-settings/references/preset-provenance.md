# Preset provenance

Record printer model/revision, modifications, nozzle, firmware, slicer build, plate, filament identity/condition and physical slot. Record printer/process/filament preset IDs, inheritance chain where exposed, effective values, units, source and override scope. Distinguish factory defaults, estimates, community suggestions, measured values and physically verified results. Unknown provenance stays unknown.

Before edits preserve baseline and unsaved state. Back up or export only with authorization; avoid secrets in exported records. Record timestamp, change reason, old/new effective values, affected scopes and evidence. Use a new named preset only on request; never overwrite a baseline silently. Verify read-back and re-slice when needed.

Changes to hardware, nozzle, filament, firmware or slicer semantics can invalidate dependent calibration and preview evidence. Identify affected settings and mark stale; do not silently transfer values across machines or nozzle variants. Retain unrelated verified measurements. Report missing inheritance or compatibility information rather than guessing.
