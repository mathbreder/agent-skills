# Orcaslicer Print Planning

Planejamento de mesas de impressão 3D no OrcaSlicer via MCP e verificação de paredes de furos em peças OpenSCAD.

**Status:** em desenvolvimento (`0.1.0-dev`). Não publicado no catálogo até revisão.

## Skills

- [orcaslicer-print-planning](skills/orcaslicer-print-planning/SKILL.md): distribuir objetos em plates, trocas de cor, fatiamento, avisos de torre de purga e salvamento.
- [openscad-hole-wall-check](skills/openscad-hole-wall-check/SKILL.md): medir a parede abaixo de um furo passante por corte em z, corrigir localmente e regenerar STLs com diâmetro de furo paramétrico.

## Requisitos

- OrcaSlicer com servidor MCP habilitado (`--mcp`) para a skill de planejamento.
- OpenSCAD com exportação SVG de `projection(cut=true)` (testado com 2021.01) e Python 3 para a skill de parede.

## Validação

Sem testes executáveis neste plugin. A verificação é feita pelos critérios de cada SKILL.md e precisa ser confirmada em uso real antes da publicação.

## Publicação

Revisar as skills, atualizar `version.json` e os manifestos, alterar `status` para `published` e regenerar os catálogos somente após revisão. Consulte o guia de desenvolvimento do marketplace.
