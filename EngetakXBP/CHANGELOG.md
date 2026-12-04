# Historico de versoes

## 1.3.2 (04/12/2026)

Oxicorte
- Desenho so de oxicorte, sem folha de conjunto: a macro usa o conjunto aberto no CATIA (se houver um so conjunto XBP aberto) para preencher txt-name-cut-d e txt-name-cut-s.
- A checagem de nome da 1.3.1 olha o nome do conjunto na folha de oxicorte. Antes uma vista de peca com nome fora do padrao (ex.: chapa vinda do ZW) fazia a folha ser pulada, mesmo com o conjunto certo.

## 1.3.1 (04/12/2026)

Formatos 2D
- Folha ligada a um 3D com nome fora do padrao XBP (ou folha de conjunto ligada a peca, ou folha de peca ligada ao conjunto) agora so avisa e nao e preenchida. As outras folhas seguem normais e nenhum arquivo e fechado ou alterado no CATIA.
- A confirmacao do Puxar 3D lista essas folhas e o motivo antes de gravar; no fim aparece um aviso com a lista e o log mostra "nao preenchida (nome 3D fora do padrao)".

## 1.3.0 (04/12/2026)

Oxicorte
- Folha de oxicorte sem vista da peca (linhas da chapa desdobrada copiadas do ZW e coladas na Main View) agora e preenchida. Antes a folha parava com "Nenhuma vista generativa encontrada na folha". Os dados vem do conjunto e a escala vem da Main View. O log mostra "sem vista da peca".
- Sem vista da peca e sem folha de conjunto, a mensagem explica o que falta.
- Legendas de corte comp-oxicut, comp-laser-cut e comp-water-cut: identificam a folha como oxicorte e recebem txt-name-cut-d e txt-name-cut-s a partir do nome do conjunto (OS + P + operacao, lado, indice, grupo + 9). Lado Z vai no campo D; lado ausente fica vazio. O final da peca continua manual.
- As legendas de corte funcionam ja com o perfil assinado atual; profile_source.json tambem foi atualizado para a proxima emissao.

Padrao 3D
- PLACA (SAE 1020): rugosidade comp-roughness-6.

## 1.2.0 (02/12/2026)

Melhorias do relatorio de revisao.

CATIA
- Criar parametros ausentes: cria direto na referencia da peca, sem abrir janela, salvar ou fechar documentos. Antes podia salvar e fechar o proprio conjunto.
- 2D: quando o link da vista nao resolve, so aceita casamento parcial de nome se houver um unico 3D candidato.
- Renomeacao FIAT: numera so folhas reconhecidas e devolve o nome original se a troca falhar.
- Antes de gravar, Puxar 3D mostra as datas configuradas e as folhas que serao renomeadas e pede confirmacao.
- 3D: "Aplicar" no lugar de "Salvar" e aviso para salvar o conjunto; cabecalho PREFIXO mostra a OS correta.

Nomes XBP
- Mensagem unica e especifica quando o nome e invalido (qual parte falhou), em vez de 13 avisos iguais.
- OS sempre em maiusculas.

Licenca (ver documentation/05-licencas.md)
- Chave exclusiva da XBP, licenca por maquina e por produto, formato ENGETAK2, emissor em tools/license_issue.py.

Outros
- Configuracoes e logs em %LOCALAPPDATA%\Engetak\EngetakXBP (migra o arquivo antigo ao lado do .exe).
- Erro de JSON em Configuracoes nao e mais mostrado como "Perfil 2D invalido".
- Validacao do perfil confere todos os field_mappings (antes so o ultimo).
- Removidas ~220 linhas de codigo morto do 2D (regras antigas da 281).
- Versao no titulo das janelas e nas propriedades do .exe; dependencias com versao fixa.
- Testes: de 102 para 142.

## 1.1.0 (02/12/2026)

- OS de 1 a 9 letras ou numeros; qualquer par de letras no sufixo (so ZR e gripper).
- Novo tipo de grupo PROTECAO / PROTEZIONE / PROTECTION.
- "GRIPPER 02" com espaco.
