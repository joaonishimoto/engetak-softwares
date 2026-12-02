# Historico de versoes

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
