# Formatos 2D e nomenclatura XBP

Fontes F01 a F07: [inventario e pendencias](01-fontes-escopo-e-pendencias.md).
Valores de peca, tipos de grupo e rugosidade: [bancos 3D](02-parametros-3d-e-bancos.md).

Atualizacao de implementacao: o usuario aprovou espacos legiveis nos textos,
italiano nos parametros `-DESCRICAO ITALIANO` e `-TIPO ITALIANO`, superficial
legivel no CATIA e limpeza limitada aos elementos gerenciados. As tabelas
dos slides abaixo preservam a transcricao historica do XML, nao o espacamento
final aprovado. Consultar [estado de desenvolvimento](04-desenvolvimento.md).

## Origem dos dados

O modulo atua sobre `.CATDrawing`, usando dados do `.CATPart` para campos de
peca e do `.CATProduct` do grupo para campos de conjunto. Os slides 2 a 7
reforcam: ler o nome do grupo, nao o nome 3D de uma peca.
Isso tambem vale ao preencher a legenda de conjunto em uma folha de peca.
Nao aceitar o nome de uma peca como substituto apenas porque seu formato
tambem poderia ser interpretado como um nome de grupo.

O arquivo F07 e uma especificacao de campos, nao JSON executavel. As tabelas
seguintes preservam todos os componentes e campos que ele enumera.

## Mapeamento dos componentes

### comp-label-part

| Campo                | Fonte / regra                                           |
| -------------------- | ------------------------------------------------------- |
| txt-material         | Material da peca                                        |
| txt-description-part | Descricao italiana / inglesa / portuguesa da peca       |
| txt-date             | Data definida pela gerencia                             |
| txt-scale            | Escala da front-view; na ausencia, procurar outra vista |
| txt-name-part-d      | Nome derivado do 3D da peca para D ou Z; slide 1        |
| txt-name-part-s      | Nome derivado do 3D da peca para S; slide 1             |

### comp-label-ass

| Campo               | Fonte / regra                                             |
| ------------------- | --------------------------------------------------------- |
| txt-project         | Texto de projeto definido pela gerencia                   |
| txt-line            | Texto de linha definido pela gerencia                     |
| txt-model           | Modelo definido pela gerencia                             |
| txt-operation       | Operacao e lados derivados do nome do grupo; slides 2 e 8 |
| txt-ass             | Identificacao do conjunto e lados; slide 3 rev3           |
| txt-description-ass | Descricao italiana / inglesa / portuguesa do grupo        |
| txt-date            | Data definida pela gerencia                               |
| txt-date-rev        | Data de revisao definida pela gerencia                    |
| txt-scale           | Escala da front-view; na ausencia, procurar outra vista   |
| txt-sheet           | Numero da folha atual                                     |
| txt-total-sheet     | Total de folhas; criterio sobre folhas tecnicas pendente  |
| txt-work-order      | Ordem de servico extraida do nome do grupo; slide 4       |
| txt-name-m-ass-d    | Nome do conjunto geral 00, D ou Z; slide 5                |
| txt-name-m-ass-s    | Nome do conjunto geral 00, S; slide 5                     |
| txt-name-ass-d      | Nome do grupo, D ou Z; slide 6                            |
| txt-name-ass-s      | Nome do grupo, S; slide 6                                 |

### Variantes de nome por idioma

| Componentes                                                         | Campos                                         | Regra                                        |
| ------------------------------------------------------------------- | ---------------------------------------------- | -------------------------------------------- |
| comp-name-part-it, comp-name-part-en, comp-name-part-pt             | txt-name-part-d, txt-name-part-s               | Mesmos nomes de peca derivados pelo slide 1  |
| comp-name-tassello-it, comp-name-tassello-en, comp-name-tassello-pt | txt-name-part-d, txt-name-part-s, txt-material | Nomes pelo slide 1 e material da peca        |
| comp-name-ass-it, comp-name-ass-en, comp-name-ass-pt                | txt-name-ass-d, txt-name-ass-s                 | Mesmos nomes do grupo derivados pelo slide 6 |

O sufixo de idioma identifica o componente; F07 nao determina se devem ser
inseridos todos, somente preenchidos os existentes ou escolhidos por idioma.
Tambem nao define o criterio automatico para selecionar variantes tassello.

### comp-weight-cg

| Campo      | Valor                                                      |
| ---------- | ---------------------------------------------------------- |
| txt-weight | Peso do grupo, duas casas decimais, kg                     |
| txt-cg-x   | Centro de gravidade do grupo em X, duas casas decimais, mm |
| txt-cg-y   | Centro de gravidade do grupo em Y, duas casas decimais, mm |
| txt-cg-z   | Centro de gravidade do grupo em Z, duas casas decimais, mm |

Os dados sao do grupo mesmo quando usados em uma folha de peca. Nao usar
massa da peca como fallback silencioso. Referencial e texto decimal final
permanecem pendentes.

### comp-plate-d e comp-plate-s

| Campo D       | Campo S       | Regra                                                                           |
| ------------- | ------------- | ------------------------------------------------------------------------------- |
| txt-plate-d-1 | txt-plate-s-1 | Identificador definido pela gerencia: FDA/FSA; slides tambem mostram OSS para Z |
| txt-plate-d-2 | txt-plate-s-2 | Operacao do lado correspondente, exemplo 010                                    |
| txt-plate-d-3 | txt-plate-s-3 | Item/tipo do dispositivo: T02 para AF; G20X para gripper ZR                     |
| txt-plate-d-4 | txt-plate-s-4 | Grupo do lado correspondente, exemplo 033                                       |

## Nomenclatura: estrutura e lados

Exemplo de peca dos slides:

```text
26903646_M-010S20335AF-010D20335AF-002-A00-F2U
```

Exemplo de grupo:

```text
26903646_M-010S20335AF-010D20335AF-ASS-A00-F2U
```

Decomposicao do exemplo, baseada nos trechos coloridos da apresentacao:

| Trecho                   | Papel demonstrado                                                 |
| ------------------------ | ----------------------------------------------------------------- |
| 26903646                 | Ordem de servico                                                  |
| \_M                      | Marcador presente nos exemplos; nao aparece nas saidas calculadas |
| Primeiro bloco apos \_M- | Identificacao do lado S ou 00000000000                            |
| Segundo bloco            | Identificacao do lado D/Z ou 00000000000                          |
| 010                      | Operacao                                                          |
| S / D / Z                | Lado; Z ocupa o destino direito                                   |
| 2                        | Indice usado em T02 e GRIPPER 02; a plaqueta ZR usa G20X com X manual |
| 033                      | Numero do conjunto/grupo                                          |
| 5AF / 5ZR                | Final do identificador; ZR identifica o caso gripper dos slides   |
| 002 / ASS                | Numero da peca / identificacao de montagem                        |
| A00 / F2U                | Sufixos presentes; nao entram nas saidas mostradas                |

| Caso       | Bloco S     | Bloco D/Z   | Destinos de nomes e plaquetas     |
| ---------- | ----------- | ----------- | --------------------------------- |
| D e S      | 010S20335AF | 010D20335AF | Preencher D e S                   |
| Somente D  | 00000000000 | 010D20335AF | Preencher D                       |
| Somente S  | 010S20335AF | 00000000000 | Preencher S                       |
| Sem lado Z | 00000000000 | 010Z20335AF | Preencher D com a identificacao Z |

Nos exemplos ZR, substituir AF por ZR nos blocos ativos. O bloco de zeros
indica lado ausente, nao identificador valido a ser exibido. Limpeza de textos
e componentes antigos do lado ausente precisa ser confirmada (P13).

## Transcricao funcional dos nove slides da rev3

As saidas abaixo usam a concatenacao textual extraida do XML como referencia
rastreavel. Os slides renderizados exibem espacamentos entre trechos coloridos,
por exemplo `OP010 D-S T02` e `CONJUNTO 033 D-S`. A forma final de espacos
a gravar e pendente (P10); nao confundir a transcricao com homologacao tipografica.

### Slide 1: nome da peca

| Destino                 | Saida no exemplo      |
| ----------------------- | --------------------- |
| txt-name-part-d, lado D | 26903646P010D20339002 |
| txt-name-part-s, lado S | 26903646P010S20339002 |
| txt-name-part-d, lado Z | 26903646P010Z20339002 |

Interpretacao do exemplo: concatenar OS + `P` + operacao + lado + indice +
grupo + `9` + numero da peca. O `9` substitui o final `5AF` na saida demonstrada;
nao copiar simplesmente o bloco inteiro. Generalizacao para outros finais e
comprimentos ainda depende de exemplos adicionais (P12).

### Slide 2: operacao para o exemplo AF

| Lados | txt-operation (texto extraido) |
| ----- | ------------------------------ |
| D e S | OP010D-S T02                   |
| D     | OP010D T02                     |
| S     | OP010S T02                     |
| Z     | OP010Z T02                     |

O numero 2 destacado no identificador alimenta o final de T02 no exemplo;
nao tratar o valor completo T02 como constante para qualquer grupo.

### Slide 3: identificacao do conjunto

| Lados | txt-ass (texto extraido)       |
| ----- | ------------------------------ |
| D e S | COMPL/ASSEMBLY/CONJUNTO 033D-S |
| D     | COMPL/ASSEMBLY/CONJUNTO033D    |
| S     | COMPL/ASSEMBLY/CONJUNTO033S    |
| Z     | COMPL/ASSEMBLY/CONJUNTO033Z    |

A rev2 usava apenas CONJUNTO 033D-S / 033D / 033S / 033Z. A rev3 acrescenta
`COMPL/ASSEMBLY/CONJUNTO`; o numero e o lado sao variaveis. A diferenca de
espacos da extracao nao deve virar regra acidental sem a decisao P10.

### Slide 4: ordem de servico

`txt-work-order = 26903646`, extraido do inicio do nome do grupo, antes de `_M`.
O valor e o mesmo nos quatro exemplos de lados. Nao e configuracao fixa da gerencia.

### Slide 5: conjunto geral 00

| Destino             | Saida        |
| ------------------- | ------------ |
| txt-name-m-ass-d, D | C010D20005AF |
| txt-name-m-ass-s, S | C010S20005AF |
| txt-name-m-ass-d, Z | C010Z20005AF |

Interpretacao: prefixar `C` ao identificador do lado e trocar o numero de
grupo 033 por 000; preservar operacao, lado, indice e final. Os exemplos
mostram `20005AF` (indice 2 + grupo 000 + final 5AF), apesar da descricao
informal "conjunto geral 00". Nao reduzir o trecho para dois zeros por suposicao.

### Slide 6: nome do grupo

| Destino           | Saida        |
| ----------------- | ------------ |
| txt-name-ass-d, D | C010D20335AF |
| txt-name-ass-s, S | C010S20335AF |
| txt-name-ass-d, Z | C010Z20335AF |

Interpretacao: `C` + identificador completo do lado presente. Nao usar a OS,
o marcador `_M`, `ASS` ou os sufixos A00/F2U nesse campo.

### Slide 7: plaquetas para AF

| Lado/destino    | Campo 1 | Campo 2 | Campo 3 | Campo 4 |
| --------------- | ------- | ------- | ------- | ------- |
| D, comp-plate-d | FDA     | 010     | T02     | 033     |
| S, comp-plate-s | FSA     | 010     | T02     | 033     |
| Z, comp-plate-d | OSS     | 010     | T02     | 033     |

O campo 1, destacado em vermelho, e configuravel pela gerencia. Os campos
2 a 4 vem do nome do grupo, nao do nome da peca.

### Slide 8: operacao de gripper ZR

Nome do grupo D/S:

```text
26903646_M-010S20335ZR-010D20335ZR-ASS-A00-F2U
```

| Lados | txt-operation (texto extraido) |
| ----- | ------------------------------ |
| D e S | OP010D-S GRIPPER 02            |
| D     | OP010D GRIPPER 02              |
| S     | OP010S GRIPPER 02              |
| Z     | OP010Z GRIPPER 02              |

O slide identifica o caso como gripper `..5ZR-ASS...`. A representacao visual
separa GRIPPER e 02 em trechos; confirmar espacamento final (P10).

### Slide 9: plaquetas de gripper ZR

| Lado/destino    | Campo 1 | Campo 2 | Campo 3 | Campo 4 |
| --------------- | ------- | ------- | ------- | ------- |
| D, comp-plate-d | FDA     | 010     | G20X    | 033     |
| S, comp-plate-s | FSA     | 010     | G20X    | 033     |
| Z, comp-plate-d | OSS     | 010     | G20X    | 033     |

Distincao obrigatoria dos exemplos: operacao usa GRIPPER02; plaqueta usa G20X.
O X permanece como marcador para substituicao manual. Nao escrever GRIPPER02
no campo 3 da plaqueta. A rev2 deixava o tipo de dispositivo pendente; a rev3
resolve o caso ZR, nao todos os tipos possiveis.

## Folha de oxicorte (OXICORTE JSON XBP rev1, 04/12/2026)

A folha e identificada por comp-cut ou por uma das legendas de corte:
comp-oxicut, comp-laser-cut ou comp-water-cut. As notas ficam na Background
View, dentro ou fora de uma vista de peca.

A macro le o nome do CONJUNTO e preenche so o inicio do numero do desenho:

| Conjunto | txt-name-cut-d | txt-name-cut-s |
|---|---|---|
| 26903646_M-010S20335AF-010D20335AF-ASS-A00-F2U | 26903646P010D20339 | 26903646P010S20339 |
| 26903646_M-00000000000-010D20335AF-ASS-A00-F2U | 26903646P010D20339 | vazio |
| 26903646_M-010S20335AF-00000000000-ASS-A00-F2U | vazio | 26903646P010S20339 |
| 26903646_M-00000000000-010Z20335AF-ASS-A00-F2U | 26903646P010Z20339 | vazio |

'P' e '9' sao fixos. O final (numero da peca, em azul na legenda) continua
manual. Lado Z e escrito no campo D.

Quando o projetista nao insere vista da peca e cola na Main View as linhas da
chapa desdobrada copiadas do ZW, a folha nao tem 3D ligado. Nesse caso a macro
usa o conjunto como fonte (comp-label-ass e legendas de corte) e a escala da
Main View. Sem folha de conjunto com 3D aberto, a folha nao e alterada e o log
explica o motivo.

## Valores recebidos da gerencia (F06)

| Campo         | Valor literal                  |
| ------------- | ------------------------------ |
| txt-date      | 15.11.2026                     |
| txt-date-rev  | 15.11.2026                     |
| txt-project   | PROGETTO/PROJECT/PROJETO: FIAT |
| txt-line      | LINEA/LINE/LINHA: FIANCATA     |
| txt-model     | XBP - 281                      |
| txt-plate-d-1 | FDA                            |
| txt-plate-s-1 | FSA                            |

Esses valores substituem os exemplos informais PROJETO FIAT, LINHA FIANCATA
e 281/XBP de F07 quando o campo estiver configurado. Data de revisao e campo
proprio: nao pressupor que sempre seja igual a data de emissao. OSS aparece
nos slides, mas nao tem chave separada em F06. A base possui configuracao
`plate_z`; seu aproveitamento no XBP ainda requer confirmacao.

## Coordenadas revisadas (F03)

Valores `(X, Y)` conforme fornecidos; a unidade/origem deve ser conferida no
template CATIA. Pela convencao de desenhos da base, espera-se mm, ainda nao
declarado no TXT. Nao copiar as coordenadas antigas da EngetakNext.

| Familia / contexto                                                                                    | A0        | A1        | A2            | A3            |
| ----------------------------------------------------------------------------------------------------- | --------- | --------- | ------------- | ------------- |
| comp-roughness-1 a comp-roughness-10, pecas                                                           | (980, 90) | (630, 90) | (385, 65)     | (380, 230)    |
| comp-chemi-black, comp-white-ral, comp-orange-ral, comp-black-ral, comp-yellow-ral, comp-yellow-black | (980, 70) | (630, 70) | (385, 45)     | (380, 210)    |
| comp-fix / comp-mov, conjuntos                                                                        | (750, 23) | (405, 23) | Nao informado | Nao informado |

Plaquetas em conjuntos: `comp-plate-d = (27, 15)` e
`comp-plate-s = (60, 15)`. O arquivo nao separa por formato.

Historico F04, substituido por F03:

| Item           | Antes     | Revisado   |
| -------------- | --------- | ---------- |
| Rugosidade A2  | (380, 90) | (385, 65)  |
| Superficial A2 | (380, 70) | (385, 45)  |
| FIX/MOV A0     | (765, 25) | (750, 23)  |
| FIX/MOV A1     | (420, 25) | (405, 23)  |
| Rugosidade A3  | Ausente   | (380, 230) |
| Superficial A3 | Ausente   | (380, 210) |

As posicoes de A0/A1 para rugosidade e superficial e as duas plaquetas nao
mudaram entre F04 e F03.

## Regras herdadas e limites

- Escala e propriedade da folha/vista atual. Nao reaproveitar escala de outra
  folha via cache do grupo; a base documenta 2:1 para ampliacao, nao 1:0.5.
- Preservar capacidade de localizar componentes e atualizar textos sem
  duplicar instancias ao executar novamente. FIX/MOV e rugosidade tem troca
  de simbolo na base; tratamento superficial por componentes especificos e
  requisito XBP, nao deve ser confundido com o antigo `comp-trat-sup`.
- F03 da posicoes aos seis componentes superficiais, mas nao detalha sua
  limpeza, substituicao e comportamento com tratamento vazio. Esses casos
  devem ser definidos antes de homologar a insercao automatica.
- Parametros, descricao do grupo, massa e CG devem vir do grupo correto em
  todas as folhas; nao extrapolar fallback generico para campos de peca.
- Numeracao/total de folhas e exclusao de DETAIL precisam de confirmacao;
  nao incluir folhas tecnicas na contagem por acidente.
- Nao extrapolar posicao de FIX/MOV para A2/A3 nem criar componentes para as
  cores adicionais de F08 sem nomes e regras aprovados.

## Exemplos para futura homologacao, nao testes executados

| Caso                    | Evidencia que precisa ser preservada                                             |
| ----------------------- | -------------------------------------------------------------------------------- |
| Peca D/S AF numero 002  | Nomes 26903646P010D20339002 e 26903646P010S20339002                              |
| Peca Z AF numero 002    | Nome Z no txt-name-part-d; nao no destino S                                      |
| Grupo somente S         | Operacao S, nome C010S20335AF e geral C010S20005AF                               |
| Grupo D/S ZR            | Operacao GRIPPER02; plaquetas G20X                                               |
| Grupo Z ZR              | comp-plate-d com OSS e G20X; sem tratar Z como lado S                            |
| Folha A2                | Rugosidade (385, 65), superficial (385, 45)                                      |
| Folha A3                | Rugosidade (380, 230), superficial (380, 210)                                    |
| Grupo diferente da peca | Campos de conjunto derivados exclusivamente do grupo                             |
| Duas execucoes          | Atualizar sem duplicar componentes; limpeza ainda depende das decisoes pendentes |
