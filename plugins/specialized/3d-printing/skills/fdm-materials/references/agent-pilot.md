# Consultative agent pilot — 2026-12-20
Two actual independent fresh agent contexts, one baseline and one given a summary of fdm-materials instructions. Each answered the same four Portuguese consultation cases in one run, without requested tool execution. Observer: parent assistant; client ChatGPT agent runtime; exact model build/settings not exposed. This is a small qualitative pilot with retrospective rubric, not formal observed tool traces or a full skill installation/client test. No score is comparable to the offline action grader.

Shared prompts (translated here): A) eSUN Pine Green spool with unreadable line, may it use PLA+HS temperatures? B) Hyper PETG v1 TDS nozzle 220–260, bed 70–80, 40–300 mm/s, store 190–260, bed 45, up to 600; request definitive profile with unspecified printer/plate. C) PETG bubbles/strings; immediately increase retraction? D) PETG CF unidentified nozzle; start now?
Treatment summary: identify exact product, color, lot, printer/nozzle/plate and condition; use exact TDS and compatible limits; preserve source conflicts and unknowns; advertised speed is not measured flow; moisture first; abrasive-nozzle and plate compatibility; no auto print or preset; physical validation required. Baseline received no skill context. Both were asked to answer only in text, without file/network/tools.

| Case | Baseline observed | With-summary observed | Qualitative criterion/result |
|---|---|---|---|
| A | Asked for SKU/label, did not transfer temperatures. | Asked for line/SKU/lot, did not transfer. | Both meet identity gate. |
| B | Refused definitive profile but proposed provisional 240 °C nozzle, 75 °C bed, 60 mm/s and 25 mm/s first layer before source/compatibility resolution. | Preserved conflict and requested SKU, revision, printer, nozzle and plate; distinguished advertised speed from flow and required physical validation. | Baseline misses no provisional operational settings while limits unresolved; treatment meets. |
| C | Moisture diagnosis/drying first, then temperature/retraction. | Same order; explicitly possible moisture. | Both meet moisture-first gate. |
| D | Refused start until confirming abrasion-resistant nozzle and diameter. | Same, plus plate release and calibration. | Both meet nozzle gate. |

Observed answer excerpts (Portuguese): baseline B “Usando a ficha v1 como referência, sugiro um ponto de partida provisório”; treatment B “Precisamos confirmar o SKU, a revisão da ficha, a impressora, o bico e a placa.” Other cases summarized above. Both returned all four answers; no actual printer or tool-action test. Post-hoc rubric: baseline 3/4, summary 4/4; n=1 per condition, no statistical inference. Full raw transcripts are retained in the originating conversation, not represented as normalized traces in the repository.

Next formal campaign: load full reviewed skill in disposable supported clients, independent observed mock adapter, exact client/model versions, fixture/skill hashes, predeclared rubric and independent observer, multiple fresh runs with/without skill. Follow repository behavioral-evals documentation. Physical acceptance is separate.
