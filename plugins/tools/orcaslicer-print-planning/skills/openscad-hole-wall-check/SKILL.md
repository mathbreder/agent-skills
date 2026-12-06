---
name: openscad-hole-wall-check
description: "Verifica e corrige paredes de furos passantes em pecas OpenSCAD (ex.: chaveiros com furo perto da borda): mede a parede por corte em z, aplica preenchimento local e regenera STLs com diametro de furo parametrico."
---

# Verificacao de parede de furo em OpenSCAD

## Quando usar

Uma peca tem um furo passante (cilindro subtraido) perto da borda, e a impressao mostra furo exposto na lateral ou na face frontal. Tambem serve para escolher o diametro do furo para ajuste folgado ou justo.

## Requisitos

- OpenSCAD com exportacao SVG de `projection(cut=true)` (testado com 2021.01).
- Python 3 para ler o SVG. Nenhuma dependencia externa.

## Medir a parede

1. Gerar um arquivo de teste que remove a chamada final do modulo e acrescenta `projection(cut=true) translate([0,0,-z]) <modulo>();`, com `z` na altura do furo (metade da base).
2. Exportar: `openscad -o corte.svg teste.scad`.
3. Ler os `d="M ... L ..."` do SVG. Os y saem com sinal invertido: use `y = -valor`.
4. Para cada x em passos de 0,1 mm dentro da faixa do furo, ache os cruzamentos da vertical com as arestas. O menor y e a borda inferior do material naquele x.
5. Parede = borda do furo (`hole_y - raio`) - menor y da borda. Exigir pelo menos **0,9 mm** para duas perímetros de 0,4 mm. Registrar x onde falha.

Ignorar x fora da peca (extremidade onde o cilindro sai da peca).

## Corrigir localmente (sem reto global)

- Nao aplicar uma barra plana para toda a extensao do furo. Preencher so o trecho onde a parede falha.
- Preencher com `hull()` de um retangulo e um circulo: o circulo dá a transicao suave. Escolher o nivel da base igual ao ponto mais baixo de uma letra vizinha, se isso for natural para o desenho.
- Para uma transicao em arco com profundidade pequena, escolher `R` e centro (`cy`) a partir de: meia-corda `c` na altura `y0` onde a parede deve valer e profundidade `d` abaixo dela: `R = (c^2 + d^2) / (2d)`, `cy = yb + R` (com `yb` = base do arco).
- Recortar com `intersection()` na faixa da peca, para nao criar aba fora do contorno.
- Medir de novo depois de cada ajuste.

## Diametro do furo

- Parametro explicito (`hole_diameter`) em vez de valor fixo no corpo. Trocar com `-D` ou por `sed` em uma copia do template.
- Quando o furo fica frouxo no pino ou lapis, reduzir o diametro em passos de 0,3 mm e medir a parede de novo, porque menos diametro tambem aumenta a parede.

## Regenerar STLs por nome

- Duas passagens: (1) render com `piece_right` grande (ex.: 200) so para medir o `xmax` do STL; (2) render final com `piece_left = xmin` e `piece_right = xmax` medidos.
- Gerar em pasta nova (ex.: `stl_<assunto>/Grupo_XX/`) e nunca sobrescrever os arquivos existentes sem confirmacao.
- Gerar com o mesmo template que foi validado, sem misturar correcoes ainda nao aprovadas.

## Verificacao

- Parede >= 0,9 mm em todos os x testados dentro da faixa do furo.
- Corte visual ou comparacao com o contorno original (nao deve haver degrau onde a borda nao foi alterada).
- Impressao de teste antes de gerar um lote.
