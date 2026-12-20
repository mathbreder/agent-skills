---
name: ke-orca-integration
description: Diagnose OrcaSlicer connectivity and start G-code compatibility for stock or rooted Ender-3 V3 KE printers.
---

# KE Orca integration
Identify slicer exact build, firmware, printer preset, host type, endpoint and installed services. Stock vendor web interface and Moonraker API are distinct; do not assume either is available. USB/local export is a fallback without automatic upload. On modified installations, Fluidd and Mainsail are frontends, not upload protocols. Helper Script documentation lists Fluidd 4408 and Mainsail 4409 (configurable); confirm actual ports and API endpoint, not merely frontend accessibility. Removing vendor web interface can break Creality Print Wi-Fi functionality. Never expose printer ports publicly or request passwords in chat. Use authorized read-only checks and redact tokens. Distinguish connectivity, authentication, upload capability and print execution; no automatic uploads or printing. Inspect exact release notes and issue reproduction before attributing upload failures to a version; PDF claims about 2.5.0/2.5.1/2.5.2 and F005 remain unverified. Review start G-code using [firmware audit](../ke-firmware/references/firmware-audit.md).
Sources: https://guilouz.github.io/Creality-Helper-Script-Wiki/helper-script/fluidd-ender3/ ; https://guilouz.github.io/Creality-Helper-Script-Wiki/configurations/access-to-web-interface/ ; https://github.com/OrcaSlicer/OrcaSlicer/releases .

Read [read-only connectivity checks](references/connectivity.md) and [synthetic acceptance](references/acceptance.md).
