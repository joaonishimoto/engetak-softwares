# EngetakXBP

## Objetivo e estado

EngetakXBP e uma copia independente da EngetakNext para o projeto XBP.
A implementacao inclui somente Parametros 3D e Formatos 2D.
O nucleo esta implementado e coberto por testes. O executavel de homologacao
foi gerado, mas ainda nao foi homologado no CATIA. A EngetakNext nao foi alterada.

O aplicativo exige perfil XBP assinado e licenca valida. Em 23/10/2026, o perfil
XBP foi emitido e validado com a autoridade existente, e uma licenca temporaria
de homologacao foi instalada localmente, com vencimento em 30/10/2026 as
16:04:09 UTC. Nenhuma chave privada foi copiada ou incluida no executavel.
As dependencias estao instaladas; o CATIA nao esta registrado nesta maquina.
Sem perfil assinado, a inicializacao continua bloqueada antes da ativacao.

Base de referencia: [EngetakNext](../EngetakNext/README.md) e sua
[documentacao funcional](../EngetakNext/documentation/02-regras-negocio.md).
As regras especificas de XBP prevalecem sobre os exemplos da base.

## Fontes recebidas

| Fonte                    | Papel                                                                      |
| ------------------------ | -------------------------------------------------------------------------- |
| JSON-XBP rev3.pptx       | Nomenclatura de pecas, conjuntos, operacoes e plaquetas; inclui gripper ZR |
| JSON-XBP rev2.pptx       | Referencia anterior para comparacao; nao substitui a rev3                  |
| coordenadas xbp_rev2.txt | Posicoes atualizadas dos componentes, incluindo A3                         |
| coordenadas xbp.txt      | Posicoes anteriores, preservadas apenas como historico                     |
| parameters_3d_xbp.json   | Banco de 21 pecas, 10 rugosidades e 13 tipos de grupo                      |
| banco dados xbp.xlsx     | Materiais, tratamentos e regras de negocio                                 |
| settings-gerencia.txt    | Valores fornecidos pela gerencia                                           |
| json-formato-2d xbp.txt  | Mapeamento funcional dos componentes e textos 2D                           |

Os arquivos originais continuam nos locais fornecidos pelo usuario, em Downloads.
Os PPTX foram lidos pelo XML interno; nao foi necessario solicitar prints para
extrair seus textos. Os nove slides da rev3 tambem foram renderizados no
PowerPoint e conferidos visualmente, incluindo cores, setas e correspondencias.

## Documentacao consolidada

- [documentation/01-fontes-escopo-e-pendencias.md](documentation/01-fontes-escopo-e-pendencias.md): inventario, heranca, divergencias e decisoes em aberto.
- [documentation/02-parametros-3d-e-bancos.md](documentation/02-parametros-3d-e-bancos.md): banco JSON completo, duas variantes da planilha e regras de tratamento.
- [documentation/03-formatos-2d-e-nomenclatura.md](documentation/03-formatos-2d-e-nomenclatura.md): campos, nove slides, grippers, gerencia e coordenadas revisadas.
- [documentation/04-desenvolvimento.md](documentation/04-desenvolvimento.md): implementacao, testes, decisoes aprovadas e bloqueios restantes.

Atencao: existem duas planilhas chamadas `banco dados xbp.xlsx`, com conteudos
diferentes. A anexada diretamente em Downloads nao e a mesma do pacote
`arquivos macro xbp`. O usuario aprovou o JSON como banco principal, complementado
pelas regras/catalogos da planilha do pacote. A planilha avulsa fica como
referencia historica, sem importar seus dados conflitantes.

## Desenvolvimento

Executar no diretorio deste aplicativo:

```powershell
py -m pip install -r requirements.txt
py -m pip install -r requirements-dev.txt
py -m pytest tests -q
py -m compileall -q app.py shared windows
```

O launcher e [app.py](app.py). Executar `py app.py`; o perfil assinado e a
ativacao temporaria ja foram preparados nesta maquina. O codigo nao oferece
bypass de assinatura/licenca. A politica de licenciamento de producao ainda
precisa ser decidida. Para testar a integracao, usar uma estacao com CATIA
instalado, registrado e aberto, com copias dos documentos de homologacao.

Os defaults da gerencia estao em
[company_standard/format_2d_settings.json](company_standard/format_2d_settings.json).
A janela Configuracoes salva ajustes em
`%LOCALAPPDATA%\Engetak\EngetakXBP\engetakxbp_settings.json` (versoes antigas
gravavam ao lado do .exe; esse arquivo e lido uma vez para migrar). Data e
revisao sao independentes e aparecem na confirmacao antes de gravar o desenho.

Aplicar Materiais e um aplicativo separado, documentado em
[EngetakMateriais](../EngetakMateriais/README.md). Nao integra o launcher
nem o executavel da XBP.

## Criterio de consolidacao

- Usar a rev3 da apresentacao quando houver alteracao em relacao a rev2.
- Usar a rev2 das coordenadas quando houver alteracao em relacao ao arquivo anterior.
- Manter valores literais, exemplos e nomes de componentes rastreaveis as fontes.
- Separar requisitos expressos, comportamento herdado e interpretacoes pendentes.
- Nao tratar lacunas como regras aprovadas, especialmente tipos de dispositivo,
  restricoes por material e casos de nomenclatura nao exemplificados.

Data do levantamento: 23/10/2026.

## Executavel de homologacao

Arquivo: [dist/EngetakXBP.exe](dist/EngetakXBP.exe), Windows x64, aproximadamente
18,4 MiB (build corrigido de 24/10/2026, sem Aplicar Materiais).
Pode ser levado sozinho para uma pasta na estacao de teste; nao exige
Python instalado. O CATIA continua obrigatorio para os modulos 3D/2D.

O perfil XBP assinado e os defaults JSON estao incluidos. Configuracoes, licenca
e logs ficam em `%LOCALAPPDATA%\Engetak\EngetakXBP`.
Nao foram incluidos chaves privadas, emissores nem a licenca salva nesta maquina.
Em outra estacao sera solicitada uma licenca valida para ativacao.

Licencas: cada estacao precisa de uma licenca emitida para o codigo da
maquina. Veja [documentation/05-licencas.md](documentation/05-licencas.md).
Historico: [CHANGELOG.md](CHANGELOG.md).

O .exe oficial e gerado pelo GitHub Actions (workflow `build-engetakxbp.yml`).
Para recompilar localmente, executar [build.bat](build.bat). A configuracao esta em
[EngetakXBP.spec](EngetakXBP.spec), com lista explicita de recursos e validacao
previa do perfil assinado. Nao distribuir a pasta do projeto nem ferramentas
de assinatura; para homologacao, usar somente o EXE.
