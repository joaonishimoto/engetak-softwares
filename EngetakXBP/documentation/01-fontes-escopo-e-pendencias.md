# Fontes, escopo e pendencias

## Estado do levantamento

Data: 23/10/2026. Solicitacao: documentar a EngetakXBP como copia adaptada da
EngetakNext, usando os anexos, antes de elaborar o plano de desenvolvimento.
Este documento registra o levantamento inicial. A implementacao foi iniciada
posteriormente; consultar [estado de desenvolvimento](04-desenvolvimento.md).
As pendencias abaixo preservam a rastreabilidade original; as decisoes aprovadas
e bloqueios ainda vigentes estao discriminados no documento 04.

Classificacao usada nos documentos:

- Expresso: regra ou exemplo presente nos arquivos recebidos.
- Herdado: comportamento documentado ou superficie existente na EngetakNext;
  referencia para a copia, nao nova regra especifica aprovada para XBP.
- Interpretacao: generalizacao plausivel dos exemplos, ainda nao homologada.
- Pendente: informacao ausente ou conflito que exige decisao.

## Inventario e rastreabilidade

Diretorio do pacote: `C:/Users/João Nishimoto/Downloads/arquivos macro xbp/`.
Diretorio dos anexos avulsos: `C:/Users/João Nishimoto/Downloads/`.
Os nomes abaixo sao literais. Os originais nao foram alterados nem duplicados
para a pasta do aplicativo. As tabelas funcionais estao transcritas nos demais
documentos para que o planejamento nao dependa apenas de Downloads.

| ID  | Arquivo                  | Local   | Conteudo e uso                                                        |
| --- | ------------------------ | ------- | --------------------------------------------------------------------- |
| F01 | JSON-XBP rev3.pptx       | Avulsos | 9 slides; referencia de nomenclatura mais recente enviada             |
| F02 | JSON-XBP rev2.pptx       | Pacote  | 7 slides; comparacao historica com F01                                |
| F03 | coordenadas xbp_rev2.txt | Avulsos | Coordenadas revisadas; inclui A3                                      |
| F04 | coordenadas xbp.txt      | Pacote  | Coordenadas anteriores; somente historico onde substituidas           |
| F05 | parameters_3d_xbp.json   | Pacote  | Schema v1; 21 pecas, 13 grupos, 10 rugosidades                        |
| F06 | settings-gerencia.txt    | Pacote  | Datas e textos fixos da gerencia                                      |
| F07 | json-formato-2d xbp.txt  | Pacote  | Especificacao textual dos componentes; nao e JSON valido              |
| F08 | banco dados xbp.xlsx     | Avulsos | Planilha1: 18 pecas, 7 grupos, listas de materiais e tratamentos      |
| F09 | banco dados xbp.xlsx     | Pacote  | Planilha1: materiais, componentes de tratamento e 2 regras de negocio |

Identificacao das planilhas por SHA-256:

| Fonte | SHA-256                                                            |
| ----- | ------------------------------------------------------------------ |
| F08   | `C79F896A760F8257B1F6F03E53E66748434A0FA4A2BFBCC78C166A140A522C05` |
| F09   | `FB1A91E63754BAD4783E0280A6305DBF6719F71133AC47D38D3CD53C80E4E3D7` |

F01 e F02 foram lidos por XML. Os nove slides de F01 foram renderizados em PNG
temporario via PowerPoint e inspecionados visualmente. Nao ha necessidade de
prints adicionais para ler essas apresentacoes. As planilhas foram lidas por
XML, incluindo os estilos de F09 para associar os destaques a regra 1.

## Precedencia

1. F01 substitui os exemplos alterados de F02: prefixo trilingue em `txt-ass`
   e regras novas de gripper ZR nos slides 8 e 9.
2. F03 substitui as posicoes antigas de F04 e acrescenta o formato A3.
3. F06 fornece os valores de gerencia recebidos, nao a data atual do computador.
4. Decisao posterior do usuario: F05 governa os registros, complementado pelos
   catalogos/regras F09; F08 permanece historica. Nao fundir conflitos de F08.
5. Dados XBP expressos prevalecem sobre exemplos da EngetakNext. Lacunas e
   conflitos permanecem identificados, sem preencher por suposicao.

## Base que sera copiada

Referencia funcional: [regras da EngetakNext](../../EngetakNext/documentation/02-regras-negocio.md).
Referencia dos modulos efetivamente registrados: [launcher atual](../../EngetakNext/app.py).

| Superficie atual  | Estado observado na base                            | Informacao especifica nos anexos XBP                    |
| ----------------- | --------------------------------------------------- | ------------------------------------------------------- |
| Parametros 3D     | Registrado no launcher                              | Bancos, descricoes trilingues, rugosidade e tratamentos |
| Formatos 2D       | Registrado no launcher                              | Componentes, nomenclatura, gerencia e coordenadas       |
| Exportador Neutro | Registrado; PDF, DWG e IGS no texto do launcher     | Sem alteracao especificada                              |
| BOM               | Registrado e habilitado                             | Sem layout ou regra BOM especifica enviada              |
| Balloon           | Registrado, mas desabilitado e indicado como futuro | Sem nova regra enviada                                  |

A documentacao de visao da base menciona apenas 3D e Formatos 2D como
implementados; o launcher atual inclui as superficies adicionais acima.
Presenca no launcher nao comprova homologacao funcional de cada modulo.

Heranca de referencia: Python/Windows, integracao CATIA por COM, interface da
suite, logs, licenca offline, perfil assinado e padrao corporativo editavel.
Nenhum anexo autoriza remover controles de licenca, reutilizar identidade de
suite sem ajuste ou distribuir chaves privadas. Identidade da nova suite e
compatibilidade de licencas sao decisoes pendentes.

Fluxos herdados relevantes: 3D exige `.CATProduct`, trabalha com itens unicos
do primeiro nivel, filtra conjuntos virtuais configurados e oferece criacao e
gravacao de parametros; 2D exige `.CATDrawing`, resolve peca/grupo por folha,
usa contexto do grupo e evita duplicacao de componentes. As diferencas XBP
estao nos documentos 02 e 03, nao devem ser confundidas com implementacao feita.

## Divergencias e decisoes em aberto

| ID  | Tema                              | Evidencia / decisao necessaria                                                                                                                                   |
| --- | --------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P01 | Banco autoritativo                | F05 tem 21 pecas/13 grupos; F08 tem 18 pecas/7 grupos. Confirmar qual governa o autofill e quais dados devem ser incorporados                                    |
| P02 | Tratamento termico                | F05/F09: TEMPERAR, CEMENTAR, NITRETAR. F08: TEMPERAR/REVENIR, CEMENTAR/TEMP./REV., CNC APENAS                                                                    |
| P03 | Tratamentos adicionais            | F08 inclui CINZA RAL 7035, AZUL RAL 5007 e AL CLARO RAL 9006, sem componentes ou posicoes especificos correspondentes                                            |
| P04 | Aliases de materiais              | BRONZE vs BRONZO/BRONZE; BORRACHA vs GOMMA/RUBBER/BORRACHA; VER TABELA vs VEDI TAB/SEE TABLE; confirmar normalizacao                                             |
| P05 | Traducoes e registros             | APOIO: LOCATOR em F08, REST MYLAR em F05; PISADOR: CLAMP vs CLAMP MYLAR; PEGA/GRIP vs MANOPLA/HANDLE; demais diferencas no documento 02                          |
| P06 | Tratamento em texto ou componente | F05 usa identificadores `comp-*`, mas LEVA usa LARANJA RAL 2004 literal. Definir representacao persistida e conversao para o 2D                                  |
| P07 | Descricoes italianas no CATIA     | Banco fornece italiano e o 2D exige IT/EN/PT; confirmar os nomes exatos dos parametros CATIA e do formulario de grupo, sem inventar nomes                        |
| P08 | Datas                             | F06 define 15.11.2026 para data e revisao, posterior ao levantamento. Confirmar se sao valores de producao ou exemplo; nao trocar por data atual automaticamente |
| P09 | Gerencia do lado Z                | Slides usam OSS em `txt-plate-d-1` para Z, mas F06 so fornece FDA/FSA; confirmar configuracao separada para Z                                                    |
| P10 | Espacamento dos textos            | XML dos slides concatena trechos que aparecem separados visualmente. Aprovar texto final de operacao, GRIPPER e `txt-ass` antes de congelar testes literais      |
| P11 | Tipos de dispositivo              | Rev3 resolve o exemplo AF/T02 e ZR/GRIPPER02/G20X, mas nao lista outros tipos nem valida regra geral para qualquer indice                                        |
| P12 | Parser de nomes                   | Todos os exemplos usam operacao 010, indice 2, conjunto 033 e final 5AF/5ZR; confirmar tamanhos variaveis, nomes invalidos, lados divergentes e outros sufixos   |
| P13 | Campos de lado ausente            | Fontes indicam preencher somente os lados presentes e Z no destino D; confirmar limpeza de valores antigos e retirada de plaquetas do lado ausente               |
| P14 | Coordenadas incompletas           | Nao ha posicoes de FIX/MOV para A2/A3; nao inventar fallback. Unidade/origem CATIA devem ser confirmadas no template real                                        |
| P15 | Componentes de idioma             | Confirmar selecao/insercao de variantes IT/EN/PT e tassello, se todas coexistem ou se o template escolhe uma                                                     |
| P16 | Folhas e escala                   | Confirmar exclusao de DETAIL, numeracao e total, prioridade de vistas e comportamento sem vista 3D; referencias herdadas nao resolvem todos os casos XBP         |
| P17 | Tratamento dinamico SOLDADO       | Regra permite edicao posterior. Confirmar quando recalcular default apos mudar FIX/MOV sem apagar escolha manual                                                 |
| P18 | Restricoes herdadas extras        | F09 define bloqueio de ambos os tratamentos para seus materiais amarelos; nao explicita bloqueio termico de SAE 1020/ASTM-A36 ou defaults por aco da base        |
| P19 | Massa e CG                        | Unidade e precisao estao expressas; confirmar formato decimal, texto da unidade e referencia de coordenadas do centro de gravidade                               |
| P20 | Distribuicao da suite             | Confirmar identidade de perfil/licenca, executavel, isolamento dos settings e alcance da copia de BOM/Exportador/Balloon                                         |

Estas pendencias nao impedem registrar os requisitos ja expressos. Elas nao
estao aprovadas nem resolvidas por esta documentacao.

## Verificacao desta entrega

- Extracao dos 7 slides de F02 e dos 9 de F01; conferencia visual dos 9 de F01.
- Leitura das duas planilhas e comparacao de suas identidades.
- Transcricao das listas e mapeamentos nos documentos 02 e 03.
- Validacao local dos links Markdown e cobertura dos valores do JSON e campos
  do mapeamento 2D por verificacao automatizada de texto.
- Nenhuma execucao ou homologacao CATIA realizada; nenhum comportamento novo
  foi testado, pois esta entrega e documental.

## Pendencias resolvidas em 02/12/2026

| Codigo | Decisao |
| ------ | ------- |
| P08 | A data continua fixa e configuravel (nao vira data atual automatica). Antes de gravar, o app mostra data e revisao e pede confirmacao |
| P10 | Texto de operacao gripper aprovado com espaco: `OP070 D-S GRIPPER 02` |
| P11 | Somente ZR usa o preenchimento de gripper; qualquer outro par de letras usa o padrao (T01, T02...) |
| P12 | OS de 1 a 9 letras ou numeros; sufixo com quaisquer duas letras, igual nos lados D e S |
| P20 | Licenca propria da XBP, por maquina e por produto (documentation/05-licencas.md) |
