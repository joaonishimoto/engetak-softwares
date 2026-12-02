# Implementacao inicial XBP

Data: 23/10/2026. Estado: nucleo implementado, testes automatizados aprovados;
homologacao CATIA e distribuicao pendentes. Esta entrega inicia a implementacao
do plano, nao declara o produto pronto para uso em documentos produtivos.

## Decisoes aprovadas

- Primeira versao somente Parametros 3D e Formatos 2D; sem importar ou registrar
  BOM, Exportador Neutro e Balloon.
- F05 JSON: 21 pecas, 13 grupos e 10 rugosidades; F09 complementa catalogos e
  regras. F08 avulsa e historica, sem importar cores e tratamentos conflitantes.
- Parametros italianos: `-DESCRICAO ITALIANO` na peca e `-TIPO ITALIANO` no grupo.
- Superficial persistido como texto legivel; identificadores `comp-*` continuam
  reconhecidos na leitura e no autofill.
- Textos: `OP010 D-S T02`, `OP010 D-S GRIPPER02` e
  `COMPL/ASSEMBLY/CONJUNTO 033 D-S`. Plaqueta ZR usa `G20X`, nao
  `GRIPPER02`; o `X` fica para substituicao manual.
- SOLDADO recebe default apenas quando vazio/automatico. Escolha manual e
  valor nao vazio recarregado sao preservados. Estado automatico e da sessao,
  sem criar parametro CATIA adicional.
- Limpeza limitada a nomes de componentes gerenciados e campos mapeados;
  anotacoes do usuario nao devem ser removidas por conterem um nome parecido.

## Implementado

| Area          | Entrega                                                                                                      |
| ------------- | ------------------------------------------------------------------------------------------------------------ |
| Copia isolada | Codigo e dependencias seletivas em XBP; sem build/dist/chaves privadas/token Next                            |
| Launcher      | Somente 3D e Formatos 2D; verificacao do perfil antes da ativacao                                            |
| Perfil        | Suite EngetakXBP, schema de coordenadas e falha fechada para perfil ausente/adulterado/de outra suite        |
| Banco         | Dados F05 preservados e catalogos de 19 materiais, seis superficiais e tres termicos de F09                  |
| 3D            | Autofill italiano, formulario de grupo trilingue, restricoes dos nove materiais e default editavel SOLDADO   |
| Nomes         | Parser estrito XBP, AF/ZR, D+S/D/S/Z, nomes de peca/grupo/geral e operacao/plaquetas                         |
| Origem        | Campos de conjunto usam grupo, mesmo quando o nome da peca tambem e reconhecivel                             |
| Formatos      | Mapeamentos IT/EN/PT e tassello existentes, datas separadas e coordenadas revisadas                          |
| Simbolos      | Rugosidade, superficial, FIX/MOV e plaquetas atualizados sem duplicacao; pre-validacao de template e posicao |
| QA            | Verificacao dos superficiais e posicoes de rugosidade/superficial, alem das verificacoes herdadas            |
| Gerencia      | Janela Configuracoes e persistencia local em engetakxbp_settings.json                                        |
| Emissao       | Ferramenta exige --key externo; nao depende de shared/\_keys dentro do aplicativo                            |

Nomes suportados inicialmente: estrutura demonstrada nos slides, OS com oito
digitos, operacao com tres digitos, indice com um digito, conjunto com tres,
marcador final 5, tipo AF/ZR, item ASS ou tres digitos, revisao letra/dois digitos
e final F2U ou XBP. Outros nomes geram aviso; nao ha fallback silencioso para 281.
Os exemplos tambem aceitam extensao CATPart/CATProduct/CATDrawing.

Na insercao de simbolos, parametro ausente e diferente de string vazia:
ausente/invalido preserva o componente existente e gera aviso; vazio autoriza
remocao dos simbolos gerenciados. Antes de substituir, o template e a posicao
sao conferidos. Falha COM ainda exige revisao do log e homologacao real.

## Validacao realizada

Comando: `py -m pytest tests -q`, no diretorio XBP.

- 60 testes aprovados nesta etapa.
- Perfil e licenca: chaves efemeras somente nos testes; identidade, assinatura,
  adulteracao e falta de perfil rejeitados.
- Catalogos, restricoes, traducao italiana e politica de override SOLDADO.
- Exemplos de nomes AF/ZR com D+S, D, S e Z, zeros e entradas invalidas.
- Prioridade do grupo mesmo com nome de peca reconhecivel.
- Coordenadas A0-A3, ausencia de FIX/MOV A2/A3 e datas independentes.
- Sincronizacao repetida, duplicatas, limpeza e preservacao de anotacoes.
- Processamento de folha com objetos COM simulados.
- Construcao real das janelas Tkinter, sem conectar ao CATIA nos testes.

Os testes de construcao de janela exigem sessao Windows com Tkinter disponivel.
Testes simulados nao comprovam compatibilidade com o template CATIA real.

## Bloqueios restantes

1. Aprovar se a licenca XBP sera compartilhada com a Next ou independente.
   O armazenamento local ja e separado, mas isso nao significa separacao de
   autoridade criptografica. Para homologacao foi usada a autoridade existente
   e uma licenca temporaria de sete dias; a politica de producao segue pendente.
2. Disponibilizar o CATIA nesta estacao ou executar a homologacao em outra
   estacao com CATIA registrado e aberto. O perfil XBP ja foi emitido e validado
   com a chave publica configurada, sem copiar ou exibir a chave privada.
3. Conferir no CATIA os parametros italianos aprovados e os componentes/vistas
   do template, incluindo variantes tassello e criterios de idioma.
4. Validar exclusao/numero de folhas, escala, peso e CG com o CATIA. A base
   possui pendencia conhecida em CG; nenhuma precisao foi presumida pelo teste.
5. Definir FIX/MOV A2/A3. Sem posicao, a XBP registra aviso e preserva o simbolo,
   sem copiar coordenada da Next nem mover/inserir em posicao adivinhada.
6. Confirmar se 15.11.2026 e o default de producao desejado para data/revisao;
   sao valores editaveis, nunca substituidos automaticamente pela data atual.
7. Homologar execucao repetida, troca de lados, tratamento e FIX/MOV em copias
   de documentos reais antes de uso produtivo.
8. O usuario solicitou e autorizou o build de homologacao antes da definicao da
   politica de producao. O pacote seletivo foi gerado sem chaves privadas,
   emissores ou licencas de usuario. A distribuicao de producao segue pendente.

Foi gerado executavel de homologacao. Sem perfil assinado ou licenca valida,
o launcher continua bloqueado; as protecoes nao foram removidas.

## Preparacao executada em 23/10/2026

- Confirmadas as dependencias win32com.client, pythoncom, cryptography,
  tkinter e pytest; nao foi necessario instalar pacotes.
- Confirmado que a chave privada existente corresponde a chave publica XBP,
  por comparacao criptografica dentro do processo, sem exibir seu conteudo.
- Emitido shared/profile_data.py pelo emissor existente da XBP, com `--key`
  externo, e verificados assinatura, suite e configuracoes 3D/2D em novo processo.
- Emitida pelo emissor existente da Next uma licenca compartilhada temporaria
  para Engetak - Homologacao XBP, sem exibir o token. Validade ate
  30/10/2026 as 16:04:09 UTC. A assinatura e as regras de validade continuam
  verificadas pelo runtime real, sem alterar os verificadores.
- Licenca instalada no armazenamento local da XBP e relida/validada em novo
  processo; nao e necessario digitar o token nesta maquina durante a validade.
- Reexecutada a suite: 61 testes aprovados com o perfil assinado instalado,
  incluindo teste da janela do launcher com titulo ENGETAK XBP.
- Corrigido titulo residual ENGETAK NEXT no launcher, detectado ao abrir a
  janela real; o aplicativo foi reaberto com a marca correta.
- Iniciado o launcher com `py app.py`, sem selecionar acoes de escrita no CATIA.
- Nenhum documento CAD foi aberto, alterado ou salvo por esta preparacao.

Diagnostico CATIA: `GetActiveObject('CATIA.Application')` retornou classe
invalida (HRESULT -2147221005). Os ProgIDs CATIA.Application e
CATIA.Application.1 nao existem nas visoes 32 e 64 bits do registro. Nao havia
processo CNEXT e nao foram encontradas as pastas usuais Dassault Systemes em
Program Files/Program Files (x86). Isso impede o teste COM nesta estacao;
nao prova ausencia de arquivos em qualquer outro diretorio.

Proximo passo: usar uma estacao com CATIA instalado e registrado pelo mecanismo
oficial da instalacao. Abrir uma copia de CATProduct para o 3D e, depois,
CATDrawing com template DETAIL e os 3Ds vinculados para o 2D. Comecar por A1;
FIX/MOV A2/A3 e a conferencia de CG continuam pendentes.

## Build de homologacao

Gerado em 23/10/2026, por solicitacao do usuario:
[EngetakXBP.exe](../dist/EngetakXBP.exe), aproximadamente 18,4 MB, Windows x64.
Ferramentas: Python 3.14.5, PyInstaller 6.20.0 e hooks 2026.5.

Configuracao reproduzivel em [EngetakXBP.spec](../EngetakXBP.spec) e
[build.bat](../build.bat). Formato onefile/windowed, sem necessidade de Python
na estacao destino. CATIA nao foi incluido nem e instalado pelo aplicativo.

Auditoria do CArchive/PYZ do EXE:

- Perfil assinado, chave publica, verificadores e modulos 3D/2D presentes.
- Dependencias pythoncom, pywintypes e win32com.client presentes.
- Somente os dois JSON corporativos necessarios incluidos como dados do projeto.
- Confirmados 21 registros, 13 tipos de grupo e 10 rugosidades no pacote.
- Ausentes pasta \_keys, private.key, perfil-fonte JSON, emissores e arquivos
  de ativacao .lic/.state.
- A verificacao de perfil/licenca permanece ativa, sem bypass para o build.

Teste de inicializacao: copia do EXE executada em pasta temporaria limpa,
sem fontes ou configuracoes externas. Launcher ENGETAK XBP observado aberto
e respondendo; encerramento controlado com codigo de saida 0. Esse teste usa
a licenca ja instalada no perfil Windows local e nao comprova ativacao em
outro computador nem integracao CATIA, indisponivel nesta estacao.

Foi corrigida tambem a marca residual ENGETAK NEXT na tela de ativacao;
cinco testes de licenciamento passaram apos a alteracao e o pacote foi
recompilado. A suite completa anterior permanece com 61 testes aprovados.

Para testar em outra estacao, copiar apenas o EXE para uma pasta gravavel,
ativar com licenca valida e abrir copias de CATProduct/CATDrawing no CATIA.
A licenca temporaria local nao esta embutida nem e transferida pelo EXE.

## Alteracao de oxicorte

Por orientacao do usuario, uma folha e de oxicorte quando existe o componente
`comp-cut` em alguma de suas vistas. Instancias como `comp-cut.1` sao aceitas,
sem distinguir maiusculas/minusculas. Esse marcador tem prioridade mesmo se
coexistir com a legenda de peca ou de conjunto.

`OXICUT` nao identifica mais oxicorte. Folhas sem marcador reconhecido ficam
`NAO_IDENTIFICADO`, nao sao renomeadas e nao recebem preenchimento automatico.
O perfil-fonte e o marcador padrao do codigo foram atualizados.

A alteracao foi inicialmente mantida somente no codigo-fonte, conforme pedido
do usuario. Foi autorizada sua inclusao no novo build descrito ao final.

## Feedback de homologacao 01

Fonte: FEEDBACK MACRO XBP 01.docx, recebido em 23/10/2026. Foram lidos o texto
e as tres capturas: conjunto, folha normal e folha tassello.

### Causa confirmada no codigo

Os documentos reais terminam em `-A00-XBP`, mas o parser aceitava somente
`-A00-F2U`. A rejeicao do nome impedia resolver os campos derivados e tambem
impedia calcular os lados para inserir `comp-plate-d` e `comp-plate-s`.
As capturas mostram explicitamente avisos de nome XBP invalido nesses campos.

Exemplos reais usados nos testes de regressao:

```text
26903646_M-018S20045AF-018D20045AF-ASS-A00-XBP
26903646_M-018S20045AF-018D20045AF-002-A00-XBP
26903646_M-018S20045AF-018D20045AF-003-A00-XBP
```

### Correcoes no codigo-fonte

- Parser aceita finais F2U e XBP, mantendo as demais validacoes de tipo/lado.
- Campos derivados passam a ser resolvidos para os tres nomes do feedback.
- Plaquetas podem ser selecionadas/inseridas apos o reconhecimento do conjunto.
- Componentes com `skip_if_not_found` sao ignorados antes de resolver seus
  campos se estiverem ausentes. Isso evita avisos de variantes tassello numa
  folha normal e vice-versa, inclusive na verificacao QA.
- Falhas de campos em componentes existentes continuam sendo sinalizadas;
  nao foi removida a validacao dos valores nem de componentes obrigatorios.

| Campo / contexto         | Valor esperado do exemplo                     |
| ------------------------ | --------------------------------------------- |
| txt-operation            | OP018 D-S T02                                 |
| txt-ass                  | COMPL/ASSEMBLY/CONJUNTO 004 D-S               |
| txt-work-order           | 26903646                                      |
| txt-name-m-ass-d / s     | C018D20005AF / C018S20005AF                   |
| txt-name-ass-d / s       | C018D20045AF / C018S20045AF                   |
| Peca normal 002, D / S   | 26903646P018D20049002 / 26903646P018S20049002 |
| Tassello 003, D / S      | 26903646P018D20049003 / 26903646P018S20049003 |
| Plaqueta D, campos 1 a 4 | FDA, 018, T02, 004                            |
| Plaqueta S, campos 1 a 4 | FSA, 018, T02, 004                            |

Os testes exercitam os mapeamentos reais do perfil e o processamento de folha
com objetos COM simulados para IT/EN/PT. A causa do parser foi reproduzida e
corrigida; a insercao fisica no template CATIA ainda depende de reteste real.

Estas correcoes foram inicialmente mantidas sem recompilar. Posteriormente,
o usuario autorizou o novo build incluindo o feedback e a regra `comp-cut`.

## Novo build: feedback 01 e comp-cut

Gerado em 23/10/2026 por nova autorizacao do usuario, substituindo o arquivo
[dist/EngetakXBP.exe](../dist/EngetakXBP.exe).

Inclui:

- Deteccao de oxicorte pela presenca de `comp-cut` em qualquer vista.
- Preservacao de folhas sem tipo identificado, sem renomeacao ou preenchimento.
- Nomes de documentos terminados em F2U ou XBP, inclusive os tres exemplos reais
  do feedback; operacao, conjunto, nomes e plaquetas usam esses dados.
- Variantes opcionais ausentes ignoradas antes de resolver seus campos,
  tanto no preenchimento quanto no QA.

Validacao anterior ao empacotamento: 83 testes de logica aprovados e os tres
testes nativos de janela aprovados em processos separados, totalizando 86.
A execucao de todas as janelas no mesmo processo apresentou falha intermitente
de inicializacao Tcl/Tk nesta instalacao Python; nenhum teste foi removido,
ignorado ou alterado para aprovar o build.

O perfil assinado foi conferido contra o perfil-fonte, incluindo `comp-cut`.
A configuracao seletiva do pacote e as protecoes de licenciamento permanecem
as mesmas. Nenhuma nova licenca foi emitida: a licenca de homologacao existente
continua com a validade original. Homologacao real no CATIA continua pendente.

Auditoria do novo EXE aprovada: modulos de runtime/COM e os dois JSON presentes;
ausentes chaves privadas, emissores, perfil-fonte e licenca local. O codigo de
nomenclatura extraido do proprio EXE reconheceu o exemplo real terminado em
XBP, e a assinatura do perfil embutido foi validada com marcador `comp-cut`.
Uma copia isolada em pasta temporaria abriu o launcher ENGETAK XBP, respondendo,
sem depender dos fontes. Tamanho: aproximadamente 18,38 MB.

SHA-256 desta versao:
`37f0faa5c3817f1702bb93cafa3697c63e6071ed17d647fdb04381713bbe04c9`.

## Feedback QA: revisao B00 e sufixo FFF - 26/10/2026

A amostra `99999999_M-777S98885ZR-00000000000-005-B00-FFF` era rejeitada
porque o parser aceitava somente os finais F2U e XBP. A revisao `B00` ja era
aceita por `[A-Z]` + dois digitos; os codigos `777`, `888` e o indice `9`
tambem cabem na estrutura numerica existente, sem exigir zero inicial.

A regra agora aceita `FFF`. O item `005` continua sendo tratado como peca,
nao como grupo ASS; por isso, os campos de conjunto/plaquetas nao sao calculados
a partir deste CATPart. Para este exemplo, o nome de peca S esperado e
`99999999P777S98889005`; o lado D permanece vazio porque o nome tem somente S.

O teste de regressao tambem confirma que o caso numerico nao vira grupo por
engano. Validacao: 85 testes sem janelas aprovados e os tres testes nativos de
interface aprovados separadamente (88 no total). Nesta sessao, a falha Tcl/Tk
intermitente voltou ao executar janelas em sequencia no mesmo processo; a
execucao isolada dos tres testes passou.

Novo build de homologacao gerado em 26/10/2026:
[EngetakXBP.exe](../dist/EngetakXBP.exe), 19.272.585 bytes. Auditoria confirmou
o parser FFF/B00/777/888, o perfil com comp-cut, dependencias CATIA/COM e ausencia
de chaves privadas, emissores e licenca local. SHA-256:
`1874353625a19114f79c059593e489e307a4858fe0ce69cdcd31846610294a56`.

A assinatura do perfil e a licenca local foram validadas antes do build.
Durante o smoke test de console, o perfil/licenca passaram, o launcher foi
criado e o loop Tk encerrou normalmente; esta sessao nao confirmou uma janela
persistente para a copia temporaria. A homologacao no CATIA real continua
necessaria para confirmar preenchimento dos campos e execucao visual no ambiente
de teste. Nenhum documento CATIA foi alterado.

## Aplicar Materiais - 24/10/2026

**Historico superado:** a integracao abaixo foi removida por correcao de escopo.
Aplicar Materiais pertence ao aplicativo independente EngetakMateriais,
nao a XBP. Ver registro de separacao ao final.

Adicionado terceiro modulo ao launcher, sem alterar as regras dos modulos
3D/2D nem as verificacoes de perfil e licenca. A janela usa a paleta compartilhada,
Segoe UI e dropdowns somente leitura: materiais `steel`, `aluminium`, `bronze`
e `plastic`; versoes `22` e `19`. O caminho B19/B22 e exibido antes da aplicacao.

A integracao preserva a operacao da macro fornecida: CATProduct ativo,
CATParts selecionadas diretamente, aplicacao na referencia com vinculo ao
catalogo (modo 1), seguida de Update, sem salvar. A selecao e capturada antes
de abrir o catalogo, referencias repetidas sao deduplicadas e subconjuntos nao
sao percorridos. A busca por material cobre todas as familias e rejeita nomes
ausentes ou ambiguos. Ha confirmacao explicita da substituicao.

Falhas COM e de catalogo sao exibidas; falhas parciais informam a quantidade
concluida e a possibilidade de alteracao sem Update na peca com erro.
O catalogo aberto pelo modulo e fechado mesmo em falha; um catalogo previamente
aberto permanece aberto. Ao final, tenta reativar o CATProduct original.

Testes em `tests/test_materials.py` cobrem caminhos, materiais, selecao,
deduplicacao, falhas e construcao/acoes da janela sem conexao real ao CATIA.
Validacao: 28 testes aprovados com `py -m pytest tests\test_materials.py -q`;
checagem de sintaxe dos modulos novos, launcher e testes aprovada com py_compile.
Homologacao COM em B19/B22 permanece pendente nesta estacao.
O executavel anterior nao foi recompilado nesta alteracao.

## Build com Aplicar Materiais - 24/10/2026

Por solicitacao do usuario, executado `build.bat` com validacao previa do perfil
assinado. Gerado [EngetakXBP.exe](../dist/EngetakXBP.exe), substituindo o build
anterior: 19.282.146 bytes, aproximadamente 18,39 MiB.

Auditoria do proprio EXE confirmou os modulos de materiais, 3D, 2D, perfil,
licenciamento e COM, alem dos dois JSON corporativos. Nao foram incluidos
emissores, perfil-fonte, chaves privadas ou arquivos de licenca local.

Teste do executavel: launcher ENGETAK XBP abriu e respondeu; fechamento normal
com codigo de saida 0. Nenhuma operacao de escrita no CATIA foi executada.
Os 28 testes do modulo de materiais foram aprovados antes deste build.
Homologacao real de aplicacao dos materiais em CATIA B19/B22 continua pendente.

SHA-256:
`cfaad7be434d281f34fb1279c57ae45a224e812c5e35c749870d549019f42f9d`.

## Correcao de escopo: aplicativo de materiais separado - 24/10/2026

Por orientacao do usuario, removidos o card e import de materiais do launcher
XBP. Modulos e testes de materiais foram transferidos para
[EngetakMateriais](../../EngetakMateriais/README.md), com entrada e build proprios.
O launcher XBP volta a oferecer somente Parametros 3D e Formatos 2D;
perfil, licenciamento e comportamento desses modulos permanecem inalterados.

O aplicativo independente abre diretamente Aplicar Materiais, usa apenas a
paleta e helpers COM corporativos copiados localmente, e nao depende da XBP.
O botao Voltar foi substituido por Fechar; marca e titulo nao usam XBP.
Os dois executaveis foram reconstruidos para substituir o pacote incorreto.

Validacao: 28 testes do aplicativo independente e um teste do launcher XBP
aprovados. Auditoria dos EXEs confirmou materiais somente no pacote independente
e perfil/licenciamento/3D/2D preservados na XBP. Ausentes chaves privadas,
emissores e licencas locais nos dois pacotes.
Copias isoladas de ambos os EXEs abriram, responderam e encerraram normalmente
com codigo 0, sem os fontes. Nenhum documento CATIA foi alterado.

Artefatos:

- EngetakMateriais.exe: 15.402.724 bytes. SHA-256:
  `acd0491cb206c20245ad8c89ec0e7c32f41cde026431bf280b0e000811da402a`.
- EngetakXBP.exe corrigido: 19.272.412 bytes. SHA-256:
  `989463c6bbbda94b0d8c968fef65429adb02a07e61cb27afd93b8d9b00d1c687`.
