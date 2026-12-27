# Programas para desktop

O AskrGarden vem como dois programas numa pasta, para **Windows, Linux e macOS**. Você não precisa de Python nem de Node: rode o instalador (Windows, macOS) ou descompacte a pasta onde quiser.

## TL;DR

1. Abra a [página de releases](https://github.com/SimStm/AskrGarden/releases) e baixe o arquivo do seu sistema.
2. Rode o instalador (Windows), arraste o app para **Aplicativos** (macOS) ou descompacte a pasta (Linux).
3. Abra o **AskrGarden**. O sistema pergunta uma vez, porque os programas não são assinados: [onde clicar](#first-start).
4. Para scripts, use o `askrgarden-cli`, que o instalador do Windows pode colocar [no PATH](#path).
5. Suas árvores ficam em `Documents/AskrGarden`, então uma versão nova nunca mexe nelas.

## Baixar {#download}

Abra a [página de releases](https://github.com/SimStm/AskrGarden/releases) e escolha o arquivo do seu sistema:

| Arquivo | Sistema |
| --- | --- |
| `askrgarden-<versão>-windows-x64-setup.exe` | Windows 10 ou 11, 64 bits: instalador |
| `askrgarden-<versão>-macos-arm64.dmg` | macOS com Apple Silicon (M1 ou mais novo): imagem de disco com o `AskrGarden.app` |
| `askrgarden-<versão>-windows-x64.zip` | Windows, o mesmo programa sem instalar |
| `askrgarden-<versão>-linux-x64.zip` | Linux, 64 bits |
| `askrgarden-<versão>-macos-arm64.zip` | macOS, a pasta do programa sem o `.app` |

O `SHA256SUMS.txt` ao lado serve para conferir se o download veio inteiro.

- **Instalador do Windows:** instala para o seu usuário, sem precisar de administrador (a primeira tela também oferece "todos os usuários"), põe o AskrGarden no menu Iniciar (e na área de trabalho, se você marcar) e em **Configurações > Aplicativos**, de onde ele é desinstalado. Ele também pode colocar o `askrgarden-cli` no PATH ([abaixo](#path)). Um instalador mais novo instala por cima da versão antiga.
- **Imagem de disco do macOS:** abra o `.dmg` e arraste o **AskrGarden** para **Aplicativos**. O AskrGarden não aparece no Dock: a janela dele é a do navegador. A linha de comando fica dentro do app: `/Applications/AskrGarden.app/Contents/MacOS/askrgarden-cli`.
- **Zip:** descompacte a pasta onde quiser, por exemplo `D:\Programas\AskrGarden`. O `README.md` dela é um guia curto de uso.

## Os dois programas {#programs}

| Programa | O que faz |
| --- | --- |
| `askrgarden` (`askrgarden.exe` no Windows) | o editor na própria janela (Edge ou Chrome em modo app, senão o seu navegador). Fechar a janela encerra o programa. Abrir de novo com ele aberto só abre outra janela no mesmo editor. |
| `askrgarden-cli` (`askrgarden-cli.exe`) | a linha de comando: todos os comandos da [referência da linha de comando](./reference/cli) |

```powershell
.\askrgarden-cli.exe --version
.\askrgarden-cli.exe new D:\Arvores\carvalho.askrgarden --preset broadleaf
.\askrgarden-cli.exe export D:\Arvores\carvalho.askrgarden -f glb,fbx -o D:\Arvores\carvalho
```

Os exemplos, o editor e os pacotes de engine vão dentro da pasta (`_internal`). Suas árvores, exportações e configurações ficam fora dela (`Documentos/AskrGarden` e a pasta de configurações do sistema), então uma versão nova pode simplesmente substituir a pasta antiga.

### Primeira vez no Windows e no macOS {#first-start}

Os programas ainda não são assinados, então o sistema pergunta uma vez:

- **Windows:** o SmartScreen mostra "O Windows protegeu o computador": clique em **Mais informações** e depois em **Executar assim mesmo**.
- **macOS:** clique com o botão direito em **AskrGarden** (ou em `askrgarden`, no zip) > **Abrir**, e **Abrir** de novo. Se o macOS ainda recusar, tire a marca de download uma vez no Terminal: `xattr -dr com.apple.quarantine /Applications/AskrGarden.app` (ou a pasta descompactada).

## A linha de comando no PATH {#path}

Com o `askrgarden-cli` no PATH, qualquer terminal (e qualquer cliente MCP) roda ele pelo nome: `askrgarden-cli --version`.

| Como você instalou | Como fazer |
| --- | --- |
| Instalador do Windows | a opção **Colocar o askrgarden-cli no PATH**, já marcada. Ela muda o PATH do seu usuário (o do sistema numa instalação "para todos os usuários"); a desinstalação tira a entrada de novo. |
| Zip do Windows | dois cliques em `add-to-path.cmd` na pasta; `add-to-path.cmd /remove` desfaz. Só o PATH do seu usuário muda. |
| Imagem de disco do macOS | depois de arrastar o AskrGarden para Aplicativos, dois cliques em **Add askrgarden-cli to PATH.command** na imagem (na primeira vez: botão direito > **Abrir**). |
| Zip do macOS ou do Linux | rode `./add-to-path.sh` na pasta; `./add-to-path.sh --remove` desfaz. |

O script do macOS e do Linux acrescenta uma linha marcada no arquivo de início do seu shell (macOS: `~/.zprofile`, e `~/.bash_profile` se você tiver; Linux: `~/.profile`, e `~/.bashrc` / `~/.zshrc` se você tiver). Nada fora da sua pasta pessoal muda e nenhuma senha é pedida. Abra um terminal novo depois. Se mudar a pasta de lugar, rode o script de novo.

## Rodando pelo código-fonte {#from-source}

Numa cópia do código-fonte ([Instalar e executar](./guide/install)) os mesmos dois programas abrem com `askrgarden.cmd` e `askrgarden-cli.cmd` (`askrgarden.sh` e `askrgarden-cli.sh` no macOS e no Linux). `treegen.cmd` / `treegen.sh` (nomes antigos do `askrgarden-cli`) e `python -m treegen` continuam funcionando.

## Como sai uma release {#releases}

Uma release é feita por um workflow do GitHub Actions disparado à mão (**Actions > Release > Run workflow**, escolhendo `patch`, `minor` ou `major`). Ele decide a versão, monta o editor, roda os testes, gera e testa os três sistemas, faz o instalador do Windows e a imagem de disco do macOS e instala cada um uma vez para conferir, e só quando todos passam marca a versão e publica os instaladores e os zips com as notas do CHANGELOG.

## O que ainda falta {#not-yet}

Sem assinatura de código, sem aviso de atualização, sem associação de arquivos no macOS e no Linux, e sem pacote para Linux (`.deb`, AppImage). Os builds de Linux e macOS são testados pelo workflow de release, mas ainda não foram abertos numa área de trabalho.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O Windows protegeu o computador | O programa não é assinado | **Mais informações** e depois **Executar assim mesmo** |
| O macOS se recusa a abrir | A marca de download continua no app | Rode uma vez o comando `xattr` de [Primeira vez](#first-start) |
| `askrgarden-cli` não é encontrado | Ele não está no PATH, ou o terminal já estava aberto | Siga [a tabela do PATH](#path) e abra um terminal novo |
| O comando parou de funcionar no macOS ou no Linux | A pasta descompactada foi movida | Rode `./add-to-path.sh` de novo |

## Relacionados

- [Sua primeira árvore](guide/first-tree.md)
- [Salvar e arquivos](guide/files.md)
- [Rodar pelo código-fonte](guide/install.md)
- [Linha de comando](reference/cli.md)
