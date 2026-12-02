# Licencas da EngetakXBP

A partir da versao 1.2.0 cada licenca vale para **um produto (EngetakXBP) e uma maquina**.

## Decisoes

| Decisao | Motivo |
| --- | --- |
| Par de chaves Ed25519 exclusivo da XBP | A XBP usava a mesma chave da EngetakNext; uma licenca da Next abria a XBP e quem tivesse a chave da Next emitia licencas para as duas |
| Licenca atrelada ao codigo da maquina | Antes o arquivo `.lic` podia ser copiado para qualquer PC |
| Campo `app` obrigatorio e igual a `EngetakXBP` | Licenca de outro produto e recusada mesmo com assinatura valida |
| Assinatura cobre `ENGETAK2.` + payload | Separa licenca de perfil assinado e de tokens antigos |
| Tokens antigos `ENGETAK1` recusados com mensagem clara | Eram do formato compartilhado com a Next |
| Validade padrao de 365 dias, renovavel | Permite retirar uma estacao sem depender de internet; `--days 0` emite licenca sem vencimento |
| Perfil assinado continua com a autoridade antiga (`profile_pubkey.py`) | O perfil so carrega configuracao; trocar exigiria re-assinar com a chave da Next. Fica como proximo passo |

Limite conhecido: toda licenca offline em Python pode ser contornada por quem extrair e alterar o executavel.
O objetivo aqui e impedir copia casual e uso fora das maquinas autorizadas, nao resistir a engenharia reversa.

## Codigo da maquina

Derivado do `MachineGuid` do Windows (criado na instalacao do sistema) com SHA-256.
Aparece na tela de ativacao, com botao Copiar, no formato `XXXXX-XXXXX-XXXXX-XXXXX`.
Reinstalar o Windows gera um codigo novo e exige nova licenca.

## Como emitir uma licenca

1. O usuario abre a XBP, copia o codigo da maquina e envia para a Engetak.
2. No computador onde esta a chave privada:

   ```
   pip install cryptography
   python3 tools/license_issue.py --key /caminho/engetakxbp_license_private.key \
       --machine ABCDE-12345-FGHIJ-67890 --holder "Engetak - Estacao 03"
   ```

   Opcoes: `--days 365` (padrao), `--days 0` (sem vencimento), `--out arquivo.txt`.
3. Envie o texto `ENGETAK2....` para o usuario colar na tela de ativacao.

## Chave privada

- Arquivo `engetakxbp_license_private.key` (base64 de 32 bytes).
- Nunca vai para o repositorio nem para o `.exe` (`.gitignore` bloqueia `*.key`).
- Guarde em local protegido (cofre de senhas ou pen drive cifrado) e mantenha uma copia de seguranca.
  Sem ela nao e possivel emitir licencas; com ela qualquer pessoa emite.
- Se vazar: gerar um par novo, trocar `shared/license_pubkey.py`, gerar um `.exe` novo e reemitir as licencas.

## Onde ficam os arquivos na estacao

`%LOCALAPPDATA%\Engetak\EngetakXBP\`: `EngetakXBP.lic` (licenca), `EngetakXBP.state` (controle de relogio),
`engetakxbp_settings.json` (Configuracoes) e `logs\engetak_xbp.log`.
