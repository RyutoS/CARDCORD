# CardCord — guia rápido

**Criado por Ryuto | Alpha 0.6**

## Se você já utilizava o CardCord

1. Encerre o servidor antigo (Ctrl+C).
2. Extraia esta versão em **uma nova pasta**. Não substitua nem apague a antiga.
3. Para preservar seus acessos, copie somente a pasta privada `state` da instalação anterior para a nova, no **mesmo computador**. Não copie o perfil para o GitHub nem para outro host.
4. Execute `SETUP.bat`, depois `DEMO.bat` para conferir a conexão. A chave e o firmware 0.4/0.5 continuam compatíveis.

## Primeira instalação

1. Instale Python 3.11 ou superior, se necessário, e execute **SETUP.bat**.
2. Copie `state/CARDCORD.KEY` para a raiz do microSD.
3. Abra **DEMO.bat**. No Cardputer, configure Wi-Fi 2.4 GHz, IP local do PC e modo DEMO. Para usar a web: http://127.0.0.1:8770; PIN em `state/pairing-pin.txt`.
4. Se ainda não tiver firmware, execute **BUILD.bat** e instale somente o arquivo `dist/CARDCORD_ADV.bin` pelo menu SD do M5Launcher. Faça backup antes.

## Discord experimental, sem janela

O Discord proíbe automação de contas pessoais fora das APIs autorizadas. Este relay experimental pode violar as regras e colocar sua conta em risco. Não é uma integração oficial; leia o [aviso do Discord](https://support.discord.com/hc/pt-br/articles/115002192352-Contas-de-Usu%C3%A1rio-Automatizadas-Self-Bots).

1. Pare a demo. Execute **LOGIN.bat**.
2. Entre no Discord normalmente e pressione Enter no terminal depois que a lista de conversas aparecer. A janela fecha.
3. Execute **START.bat** e confirme. O navegador funciona sem janela, e o terminal fica minimizado.
4. No Cardputer, Fn+6 → Modo DISCORD → Enter. Fn+5 atualiza.

Nos próximos usos, experimente diretamente START.bat enquanto a sessão continuar válida. Para parar, restaure o terminal minimizado e pressione Ctrl+C. Se o login expirar, feche o serviço e repita LOGIN.bat. DEBUG.bat mantém a janela aberta para diagnóstico.

## Postar no GitHub

Use **somente esta versão limpa** em uma pasta nova. Não envie a instalação antiga nem qualquer ZIP com state, chaves, perfis de navegador, banco de sessões ou .venv. Crie um repositório vazio com o nome `CardCord`. O GitHub Desktop facilita o primeiro commit; confira a lista de arquivos antes de publicar. Escolha a licença do projeto antes de oferecer permissão de reutilização.

A pasta `state` e os arquivos gerados são ignorados pelo Git. Se configurar dados em outra pasta, coloque-a **fora** do repositório. Não publique screenshots de conversas privadas. Em caso de compartilhamento prévio de chaves, pare o serviço, revogue a sessão do Discord pelos controles oficiais, gere novas chaves com `python -m cardcord reset-access` seguido de `python -m cardcord key` (no ambiente virtual), e troque o arquivo no SD.

[Servidores Linux e acesso remoto](docs/REMOTE.md)

**Atenção:** este pacote contém código-fonte atualizado, não um firmware 0.6 compilado. A build é feita no seu PC ou no GitHub Actions.
