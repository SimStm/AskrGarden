# Programas para desktop

O AskrGarden vem como dois programas numa pasta, para **Windows, Linux e macOS**. Você não precisa de Python, Node
nem instalador: baixe, descompacte e dê dois cliques.

## Baixar {#download}

Abra a [página de releases](https://github.com/SimStm/TreeGenerator/releases) e escolha o zip do seu sistema:

| Arquivo | Sistema |
| --- | --- |
| `askrgarden-<versão>-windows-x64.zip` | Windows 10 ou 11, 64 bits |
| `askrgarden-<versão>-linux-x64.zip` | Linux, 64 bits |
| `askrgarden-<versão>-macos-arm64.zip` | macOS com Apple Silicon (M1 ou mais novo) |

O `SHA256SUMS.txt` ao lado serve para conferir se o download veio inteiro. Descompacte a pasta onde quiser, por
exemplo `D:\Programas\AskrGarden`.

## Os dois programas {#programs}

| Programa | O que faz |
| --- | --- |
| `askrgarden` (`askrgarden.exe` no Windows) | o editor na própria janela (Edge ou Chrome em modo app, senão o seu navegador). Fechar a janela encerra o programa. Abrir de novo com ele aberto só abre outra janela no mesmo editor. |
| `askrgarden-cli` (`askrgarden-cli.exe`) | a linha de comando: todos os comandos da [referência da linha de comando](./reference/cli), com `askrgarden-cli` no lugar de `treegen` |

```powershell
.\askrgarden-cli.exe --version
.\askrgarden-cli.exe new D:\Arvores\carvalho.treegen.json --preset broadleaf
.\askrgarden-cli.exe export D:\Arvores\carvalho.treegen.json -f glb,fbx -o D:\Arvores\carvalho
```

Os exemplos, o editor e os pacotes de engine vão dentro da pasta (`_internal`). Suas árvores, exportações e
configurações ficam fora dela (`Documentos/AskrGarden` e a pasta de configurações do sistema), então uma versão nova
pode simplesmente substituir a pasta antiga.

### Primeira vez no Windows e no macOS {#first-start}

Os programas ainda não são assinados, então o sistema pergunta uma vez:

- **Windows:** o SmartScreen mostra "O Windows protegeu o computador": clique em **Mais informações** e depois em
  **Executar assim mesmo**.
- **macOS:** clique com o botão direito em `askrgarden` > **Abrir**, e **Abrir** de novo. Se o macOS ainda recusar,
  tire a marca de download uma vez no Terminal: `xattr -dr com.apple.quarantine <a pasta descompactada>`.

## Rodando pelo código-fonte {#from-source}

Numa cópia do código-fonte ([Instalar e executar](./guide/install)) os mesmos dois programas abrem com
`askrgarden.cmd` e `askrgarden-cli.cmd` (`askrgarden.sh` e `askrgarden-cli.sh` no macOS e no Linux). `treegen.cmd` e
`python -m treegen` continuam funcionando como antes.

## Como sai uma release {#releases}

Uma release é feita por um workflow do GitHub Actions disparado à mão (**Actions > Release > Run workflow**,
escolhendo `patch`, `minor` ou `major`). Ele decide a versão, monta o editor, roda os testes, gera e testa os três
sistemas e, só quando todos passam, marca a versão e publica os zips com as notas do CHANGELOG.

## O que ainda falta {#not-yet}

Sem instalador (atalho no menu Iniciar, associação de arquivos, PATH), sem assinatura de código, sem aviso de
atualização, e o macOS recebe uma pasta comum em vez de um `.app`. Os builds de Linux e macOS são testados pelo
workflow de release, mas ainda não foram abertos numa área de trabalho.
