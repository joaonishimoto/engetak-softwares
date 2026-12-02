# Parametros 3D e bancos XBP

## Origem e limites

IDs das fontes e pendencias: [inventario](01-fontes-escopo-e-pendencias.md).
Este documento preserva F05 (JSON), F08 (planilha avulsa) e F09 (planilha do
pacote) separadamente. O usuario aprovou F05 como banco principal e F09 como
complemento de catalogos/regras; F08 nao governa a implementacao.
Estado atual: [desenvolvimento](04-desenvolvimento.md).

## Estrutura do JSON F05

| Campo                  | Valor / finalidade                             |
| ---------------------- | ---------------------------------------------- |
| `version`              | `1`                                            |
| `database_key_field`   | `descricao_portugues`                          |
| `roughness_components` | 10 combinacoes, com `name`, `values` e `final` |
| `records`              | 21 registros de peca                           |
| `group_types`          | 14 tipos, com `it`, `en` e `pt`                |

Campos de cada registro: `descricao_italiano`, `descricao_ingles`,
`descricao_portugues`, `material`, `rugosidade`, `trat_superficial`,
`trat_termico`. Celula `vazio` nas tabelas significa string vazia no JSON,
nao valor literal a gravar. Nomes e traducoes sao preservados, sem correcao.

### Rugosidades

| name              | values (em ordem) | final           |
| ----------------- | ----------------- | --------------- |
| comp-roughness-1  | 0                 | 0               |
| comp-roughness-2  | 0, 6.3            | 0 (6.3)         |
| comp-roughness-3  | 0, 3.2            | 0 (3.2)         |
| comp-roughness-4  | 0, 6.3, 3.2       | 0 (6.3 3.2)     |
| comp-roughness-5  | 0, 3.2, 1.6       | 0 (3.2 1.6)     |
| comp-roughness-6  | 0, 6.3, 3.2, 1.6  | 0 (6.3 3.2 1.6) |
| comp-roughness-7  | 6.3, 3.2          | 6.3 (3.2)       |
| comp-roughness-8  | 6.3, 3.2, 1.6     | 6.3 (3.2 1.6)   |
| comp-roughness-9  | 3.2, 1.6          | 3.2 (1.6)       |
| comp-roughness-10 | 3.2, 1.6, 0.8     | 3.2 (1.6 0.8)   |

Heranca da base: o picker exibe/grava `final` no parametro de rugosidade e
aceita o identificador legado na leitura. O 2D identifica o componente por
essa correspondencia. F05 mantem nomes `comp-roughness-N` nos registros;
na futura adaptacao, essa conversao precisa ser preservada explicitamente.

### Registros de pecas (21)

| Portugues         | Italiano        | Ingles          | Material              | Rugosidade        | Superficial       | Termico  |
| ----------------- | --------------- | --------------- | --------------------- | ----------------- | ----------------- | -------- |
| APOIO             | TASSELLO        | REST MYLAR      | SAE 1045              | comp-roughness-6  | comp-chemi-black  | TEMPERAR |
| PISADOR           | TASSELLO        | CLAMP MYLAR     | SAE 1045              | comp-roughness-6  | comp-chemi-black  | TEMPERAR |
| ESQUADRO          | SQUADRETTA      | L-SQUARE        | SAE 1020              | comp-roughness-6  | comp-chemi-black  | vazio    |
| PINO              | PERNO           | PIN             | SAE 8620              | comp-roughness-10 | comp-chemi-black  | CEMENTAR |
| PLACA             | PIATTO          | PLATE           | SAE 1020              | comp-roughness-4  | comp-chemi-black  | vazio    |
| SOLDADO           | SALDATO         | WELDED          | VEDI TAB/SEE TABLE    | comp-roughness-6  | vazio             | vazio    |
| LEITO             | LETTO           | BED             | UHMW VERDE/GREEN      | comp-roughness-8  | vazio             | vazio    |
| CHAPA DOBRADA     | LAMIERA PIEGATA | FOLDED PLATE    | SAE 1020              | comp-roughness-2  | comp-chemi-black  | vazio    |
| SUPORTE           | SUPPORTO        | SUPPORT         | SAE 1020              | comp-roughness-6  | comp-chemi-black  | vazio    |
| PORTA PINO        | SUPPORTO PERNO  | PIN HOLDER      | SAE 1020              | comp-roughness-5  | comp-chemi-black  | vazio    |
| BUCHA             | BOCCOLA         | BUSHING         | BRONZO/BRONZE         | comp-roughness-9  | vazio             | vazio    |
| BATENTE           | ARRESTO         | STOP BLOCK      | SAE 1045              | comp-roughness-8  | comp-chemi-black  | TEMPERAR |
| CALCO             | SPESSORE        | SHIM            | SAE 1020              | comp-roughness-7  | comp-chemi-black  | vazio    |
| EIXO              | ASSE            | AXLE            | SAE 1045              | comp-roughness-9  | comp-chemi-black  | vazio    |
| ENGRENAGEM        | INGRANAGGIO     | GEAR            | SAE 4320              | comp-roughness-9  | comp-chemi-black  | CEMENTAR |
| PROTECAO          | PROTEZIONE      | GUARD           | SAE 1020              | comp-roughness-2  | comp-yellow-black | vazio    |
| CHAPA PISO XADREZ | LAMIERA BUGNATA | CHECKERED PLATE | SAE 1020              | comp-roughness-2  | comp-chemi-black  | vazio    |
| LEVA              | LEVA            | LEVER           | VEDI TAB/SEE TABLE    | comp-roughness-3  | LARANJA RAL 2004  | vazio    |
| TUBO              | TUBO            | TUBE            | SAE 1020              | comp-roughness-1  | comp-chemi-black  | vazio    |
| MANOPLA           | MANOPLA         | HANDLE          | GOMMA/RUBBER/BORRACHA | vazio             | vazio             | vazio    |
| MASCARA           | MASCHERA        | DRILL JIG       | SAE 1020              | comp-roughness-5  | comp-chemi-black  | vazio    |

### Tipos de grupo (14)

| pt             | it               | en               |
| -------------- | ---------------- | ---------------- |
| BLOCAGEM       | BLOCCAGGIO       | CLAMPING         |
| APOIO          | APPOGGIO         | LOCATOR          |
| PINO           | PERNO            | PIN              |
| BLOCAGEM-PINO  | BLOCCAGGIO-PERNO | CLAMPING-PIN     |
| MESA           | TAVOLO           | TABLE            |
| APOIO-PINO     | APPOGGIO-PERNO   | LOCATOR-PIN      |
| SENSORIZACAO   | SENSORIZZAZIONE  | SENSORIZATION    |
| CONJUNTO GERAL | GRUPPO GENERALE  | GENERAL ASSEMBLY |
| SUPORTE        | SUPPORTO         | SUPPORT          |
| FIXACAO        | FISSAGGIO        | MOUNTING         |
| GUARDA-CORPO   | PARAPETTO        | GUARDRAIL        |
| ESTRUTURA      | STRUTTURA        | STRUCTURE        |
| MANIPULADOR    | MANIPOLATORE     | MANIPULATOR      |
| PROTECAO       | PROTEZIONE       | PROTECTION       |

## Planilha do pacote F09

### Materiais (19)

SAE 1020; SAE 1045; SAE 4140; SAE 8620; SAE 4320; SAE 4340; ASTM-A36;
VEDI TAB/SEE TABLE; AL 7075-T6; UHMW VERDE/GREEN; NYLON; PU 75 SHORE A;
BRONZO/BRONZE; SINTERED BRONZE; GOMMA/RUBBER/BORRACHA;
ALLUMINIO/ALUMINIUM; AISI 304 (INOX); AISI 01 (VND); AISI D2.

### Tratamentos superficiais (6)

| Texto                  | Componente        |
| ---------------------- | ----------------- |
| OXIDADO PRETO          | comp-chemi-black  |
| BRANCO RAL 9010        | comp-white-ral    |
| LARANJA RAL 2004       | comp-orange-ral   |
| PRETO RAL 9011         | comp-black-ral    |
| AMARELO RAL 1021       | comp-yellow-ral   |
| LISTRADO AMARELO PRETO | comp-yellow-black |

Tratamentos termicos: TEMPERAR; CEMENTAR; NITRETAR.

### Regra 1: materiais sem tratamentos

Texto da fonte: nao permitir tratamento superficial e tratamento termico.
O vinculo aos materiais e dado pelo preenchimento amarelo: estilos 9 nas
celulas A10:A18 e estilo 6 em G7/H7, ambos com `fillId=2`, cor indexada 5.

Materiais associados:

- AL 7075-T6
- UHMW VERDE/GREEN
- NYLON
- PU 75 SHORE A
- BRONZO/BRONZE
- SINTERED BRONZE
- GOMMA/RUBBER/BORRACHA
- ALLUMINIO/ALUMINIUM
- AISI 304 (INOX)

Na base, uma restricao de material limpa e desabilita os campos bloqueados,
tanto no carregamento quanto no autofill/mudanca de material. Isso e referencia
herdada de comportamento; o escopo XBP usa os nomes acima, nao comparacoes
literais com os nomes antigos da EngetakNext.

### Regra 2: superficial de SOLDADO / WELDED

| Estado do grupo | Default superficial | Componente correspondente em F09 |
| --------------- | ------------------- | -------------------------------- |
| FIX / fixo      | BRANCO RAL 9010     | comp-white-ral                   |
| MOV / movel     | LARANJA RAL 2004    | comp-orange-ral                  |

O usuario pode alterar o tratamento depois. O default nao e bloqueio permanente.
F05 deixa o superficial de SOLDADO vazio; a regra dinamica de F09 complementa
esse caso, caso seja adotada. Momento de recalculo e preservacao de override
manual ainda pendentes (P17).

## Planilha avulsa F08

Esta e a planilha anexada diretamente. Nao tem os destaques nem as duas regras
de negocio de F09. Tem dados tabulares adicionais e conflitantes.

### Grupos (7)

| Portugues       | Ingles         |
| --------------- | -------------- |
| BLOCAGEM        | CLAMPING       |
| APOIO           | LOCATOR        |
| PINO            | PIN            |
| BLOCAGEM / PINO | CLAMPING / PIN |
| MESA            | TABLE          |
| GUARDA-CORPO    | GUARDRAIL      |
| MANIPULADOR     | MANIPULATOR    |

### Pecas (18)

Rugosidades abaixo sao as listas literais da planilha, nao valores `final`
do JSON. Ausencia de texto e representada por `vazio`.

| Portugues         | Ingles          | Material   | Rugosidade    | Superficial      | Termico             |
| ----------------- | --------------- | ---------- | ------------- | ---------------- | ------------------- |
| APOIO             | LOCATOR         | SAE 1045   | 0,6.3,3.2,1.6 | OXIDADO PRETO    | TEMPERAR/REVENIR    |
| PISADOR           | CLAMP           | SAE 1045   | 0,6.3,3.2,1.6 | OXIDADO PRETO    | TEMPERAR/REVENIR    |
| ESQUADRO          | SQUARE          | SAE 1020   | 0,6.3,3.2,1.6 | OXIDADO PRETO    | vazio               |
| PINO              | PIN             | SAE 8620   | 3.2,1.6,0.8   | OXIDADO PRETO    | CEMENTAR/TEMP./REV. |
| CHAPA             | PLATE           | SAE 1020   | 0,6.3         | OXIDADO PRETO    | vazio               |
| SOLDADO           | WELDED          | VER TABELA | 0,6.3,3.2,1.6 | BRANCO RAL 9010  | vazio               |
| LEITO             | BED             | UHMW VERDE | 6.3,3.2,1.6   | vazio            | vazio               |
| CHAPA DOBRADA     | FOLDED PLATE    | SAE 1020   | 0,6.3         | OXIDADO PRETO    | vazio               |
| SUPORTE           | SUPPORT         | SAE 1020   | 0,6.3,3.2,1.6 | OXIDADO PRETO    | vazio               |
| PORTA PINO        | PIN HOLDER      | SAE 1020   | 0,3.2,1.6,0.8 | OXIDADO PRETO    | vazio               |
| BUCHA             | BUSHING         | BRONZE     | 6.3,3.2,1.6   | vazio            | vazio               |
| BATENTE           | STOP BLOCK      | SAE 1045   | 0,6.3,3.2,1.6 | OXIDADO PRETO    | TEMPERAR/REVENIR    |
| CALCO             | SHIM            | SAE 1020   | 6.3,3.2       | OXIDADO PRETO    | vazio               |
| PROTECAO          | PROTECTION      | SAE 1020   | 0,6.3,3.2     | OXIDADO PRETO    | vazio               |
| CHAPA PISO XADREZ | CHECKERED PLATE | SAE 1020   | 0,6.3,3.2,1.6 | OXIDADO PRETO    | vazio               |
| LEVA              | ARM             | VER TABELA | 0,6.3,3.2,1.6 | LARANJA RAL 2004 | vazio               |
| TUBO              | TUBE            | SAE 1020   | 0             | OXIDADO PRETO    | vazio               |
| PEGA              | GRIP            | BORRACHA   | vazio         | vazio            | vazio               |

### Listas independentes de F08

Materiais (18): SAE 1020; SAE 1045; SAE 4140; SAE 8620; SAE 4320; SAE 4340;
AL 7075-T6; UHMW VERDE; NYLON; PU 75 SHORE A; VER TABELA; BRONZE;
BRONZE SINTERIZADO; AISI 01 (VND); AISI D2; BORRACHA; ASTM-A36;
AISI 304 (INOX). A lista possui 18 nomes de materiais preenchidos em K3:K20;
o marcador `_` em K2 e placeholder, nao um decimo nono material funcional.

Superficiais (8): OXIDADO PRETO; BRANCO RAL 9010; LARANJA RAL 2004;
PRETO RAL 9011; AMARELO RAL 1021; CINZA RAL 7035; AZUL RAL 5007;
AL CLARO RAL 9006. O marcador `_` em M2 nao e tratamento funcional.

Termicos (3): TEMPERAR/REVENIR; CEMENTAR/TEMP./REV.; CNC APENAS.
O marcador `_` em O2 nao e tratamento funcional.

## Diferencas que nao devem ser apagadas

- F05 acrescenta EIXO, ENGRENAGEM e MASCARA em relacao a F08; PLACA/CHAPA
  e MANOPLA/PEGA tem nomes diferentes e nao podem ser fundidos sem decisao.
- PORTA PINO em F08 inclui 0.8 numa combinacao sem equivalente exato nas
  dez rugosidades de F05; nao converter silenciosamente para comp-roughness-5.
- BUCHA, BATENTE, PROTECAO, CHAPA PISO XADREZ, LEVA e PLACA/CHAPA tambem
  apresentam rugosidade diferente entre as fontes.
- F05 usa comp-yellow-black para PROTECAO, enquanto F08 usa OXIDADO PRETO.
- F08 nao fornece italiano, mas F05 e os formatos 2D exigem tres idiomas.
- Restricoes e defaults adicionais da EngetakNext nao sao novas regras XBP
  expressas nas planilhas; sua manutencao exige confirmacao.

## Contrato funcional de referencia

Ao selecionar a descricao portuguesa, a copia deve manter a capacidade da
base de preencher campos associados e permitir edicao conforme o perfil.
Os tres idiomas precisam permanecer associados ao mesmo registro; a origem
autoritaria do registro depende de P01. FIX/MOV pertence ao grupo e alimenta
o indicador 2D e a regra SOLDADO. Na base, esse valor tambem e replicado nas
pecas visiveis ao aplicar. Os nomes exatos dos parametros italianos ainda
nao estao definidos nos anexos e nao foram inventados aqui.
