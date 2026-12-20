---
name: ke-bed-leveling
description: Diagnose Ender-3 V3 KE automatic Z offset, CR-Touch bed mesh and first-layer problems without applying universal offsets.
---

# KE first layer

Confirm stock or modified firmware, nozzle, plate and current offset. The stock SM-001 self-check includes heating, nozzle cleaning, automatic Z offset and CR-Touch leveling; UI labels vary by firmware. Ask user to perform the documented self-check with plate correctly seated and clear of obstructions; do not trigger hardware actions. Inspect mechanical alignment, plate contamination, nozzle residue and mesh repeatability before changing compensation.

Distinguish global nozzle-to-bed gap from spatial mesh variation. Compare a user-printed first-layer sample across the bed: separated lines may indicate excessive gap or underextrusion; ridges may indicate insufficient gap or overextrusion. Do not diagnose from mesh range alone. Record mesh units, temperature, probe conditions, current offset and physical observations. Verify sign convention and adjustment increments on the actual firmware; make only small user-authorized manual adjustments and recheck. Never prescribe a fixed negative offset or reuse another machine's value. Stop if scraping or collision occurs. Do not recommend shims, firmware edits or probe modifications without separate revision-specific validation. Mesh loading and firmware macros belong to the firmware skill.

Sources: [SM-001 self-check](https://wiki.creality.com/products/diy/ender%E7%B3%BB%E5%88%97/ender-3v3-ke/%E5%A4%9A%E8%AF%AD%E7%A7%8D%E8%AF%B4%E6%98%8E%E4%B9%A6/ender-3_v3_ke-sm-001__user_manual%EF%BC%88pt-br%EF%BC%89.pdf#page=12), [adjustment UI](https://wiki.creality.com/products/diy/ender%E7%B3%BB%E5%88%97/ender-3v3-ke/%E5%A4%9A%E8%AF%AD%E7%A7%8D%E8%AF%B4%E6%98%8E%E4%B9%A6/ender-3_v3_ke-sm-001__user_manual%EF%BC%88pt-br%EF%BC%89.pdf#page=13).

See [synthetic acceptance scenarios](references/acceptance.md).
