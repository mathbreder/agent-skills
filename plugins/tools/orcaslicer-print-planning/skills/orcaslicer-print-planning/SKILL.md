---
name: orcaslicer-print-planning
description: "Planeja mesas de impressao 3D no OrcaSlicer via MCP: distribui objetos em plates, insere trocas de cor, fatia, resolve avisos de torre de purga e salva o 3MF."
---

# Planejamento de mesas no OrcaSlicer (MCP)

## Quando usar

Montar, reorganizar ou conferir plates de impressao no OrcaSlicer quando o agente tem as ferramentas `mcp__orcaslicer__*`.

## Pre-requisitos

- Abrir o build com MCP habilitado, por exemplo `orca-slicer.exe --mcp --datadir <pasta-de-dados>`. Sem isso o servidor fica em `CONNECTION_CLOSED`.
- Nunca exibir o token do MCP nem o conteudo de `server.json` em mensagens ou logs.
- Nao sobrescrever um 3MF existente sem confirmacao explicita. Salvar (`project_save` com `overwrite: true`) so depois de o usuario pedir.

## Geometria das plates

- Ler `plate_list` antes de qualquer posicionamento: cada plate tem `origin` e `size`. Em projetos reorganizados pelo usuario, a ordem e a origem mudam.
- Com mesa de 220 x 220 mm e espacamento de 264 mm entre plates, a origem segue um grid. Nao presuma a origem; use a retornada.
- `object_transform` com `position` (modo `absolute`) usa coordenadas de cama; o retorno informa `plate` e `offset`. Verifique o retorno.

## Receitas

**Importar em uma plate especifica**
1. `plate_select` na plate alvo. `project_import` adiciona os objetos na plate **atual**.
2. `project_import` com `silent: true` e caminhos absolutos. Duplicar o mesmo caminho cria dois objetos.

**Mover objeto entre plates**
- Objeto ja em uma plate: `object_transform {object_id, plate: N}` (sem `position`).
- Objeto fora de todas as plates (`outside` em `object_list`): primeiro `object_transform {object_id, mode: "absolute", position: [110, 110, 6.7]}` (cai na plate 0), depois `object_transform {object_id, plate: N}`. Chamar so com `plate` retorna `off every plate`.
- `object_arrange` so reorganiza objetos que ja estao em plates indicadas. Peças listadas em `off_plate` nao foram posicionadas.

**Arranjar e verificar**
- `object_arrange {plates: N, spacing: S}`. Espacamento tipico: 8 a 12 mm.
- Conferir: `off_plate` vazio, `object_list` sem `outside`, contagem por plate em `plate_list`.

**Troca de cor**
- Fatiar antes: `plate_set_custom_gcode` exige plate com slice atualizado (erro "no up-to-date slice"). Ordem: fatiar -> `plate_set_custom_gcode {clear: true, add: [{type: "change_filament", layer: N, filament: S}]}` -> fatiar de novo.
- `layer` e 1-based, como no slider do Preview. Slots de filamento tambem sao 1-based (`filament_list` mostra a cor de cada slot).
- Conferir `filament_list` antes de definir o slot.

**Fatiar e interpretar avisos**
- `plate_slice {plates: N}` retorna `outcome`, `time`, `filament_g` e `notifications`.
- "muito perto" entre objetos: aumentar o espacamento.
- "torre de purga muito perto" ou "conflitos de caminhos de G-code (WipeTower <-> X)": aumentar o espacamento (12 a 15 mm) e fatiar de novo. Aviso sério bloqueia a impressao.

## Armadilhas

- **Capacidade**: somar as areas (x * y de cada bbox) antes de montar. Pecas de 40 a 70 mm nao cabem em uma mesa de 220 mm com folga se a soma passar de cerca de 80% da area. Dividir em duas plates, nomeando as partes ("(parte 1)", "(parte 2)").
- **Acentos**: argumentos do MCP e caminhos com acento podem virar mojibake (`JÃ©ssica`). Copiar os arquivos para nomes ASCII antes de importar, e usar nomes sem acento nas plates.
- **Mudancas do usuario**: depois de qualquer alteracao manual, reler `plate_list` e `object_list` antes de agir.
- **Mesa modificada sem fatiar**: plates alteradas aparecem com `sliced: false`. Antes de salvar ou imprimir, fatiar as plates alteradas e avisar quais ficaram sem fatiar.

## Verificacao

- `plate_list`: numero de objetos por plate igual ao esperado.
- `object_list`: `outside` vazio e nenhum `off_plate`.
- `plate_slice`: `outcome: ok` e sem avisos sérios.
- Antes de salvar: relatar contagem, tempo e avisos restantes.
