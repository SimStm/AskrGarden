# Rodar pelo código-fonte

Para usar o aplicativo pronto, veja [Programas para desktop](../desktop). Para modificar o projeto, gere-o a partir do repositório.

## TL;DR

1. Instale o Python 3.12 ou mais novo e o Node.js 22 ou mais novo, e clone o repositório.
2. Crie o ambiente Python e gere o editor uma vez com os comandos do [Windows](#windows) ou do [macOS e Linux](#macos-linux).
3. Rode `askrgarden-cli serve --open`. O editor abre em `http://127.0.0.1:8770`.
4. Rode `npm run build` em `web/` de novo depois de atualizar o código-fonte.

## Obter o código-fonte {#get}

Clone o repositório e entre na pasta.

~~~sh
git clone https://github.com/SimStm/AskrGarden.git
cd AskrGarden
~~~

## O que você precisa {#requirements}

| Ferramenta | Versão | Para que serve |
| --- | --- | --- |
| Python | 3.12 ou mais novo (desenvolvido na 3.13) | o núcleo, a linha de comando, o servidor local |
| Node.js | 22 ou mais novo | gerar o editor uma vez (`web/dist`) |
| Um navegador | Edge, Chrome ou Firefox | o editor; Edge ou Chrome para a janela de aplicativo (`--app`) |

O núcleo precisa de um único pacote Python, o **numpy**.

## Instalar no Windows {#windows}

Abra o PowerShell na pasta do repositório:

```powershell
py -3.13 -m venv .venv
$env:PIP_CACHE_DIR = "$PWD\.cache\pip"
.venv\Scripts\python -m pip install -r requirements.txt
cd web; npm install; npm run build; cd ..
```

A primeira linha cria um ambiente Python privado em `.venv`. A última linha gera o editor em `web/dist`; repita-a depois de atualizar o código-fonte.

## Instalar no macOS ou Linux {#macos-linux}

```sh
python3 -m venv .venv
PIP_CACHE_DIR="$PWD/.cache/pip" .venv/bin/python -m pip install -r requirements.txt
(cd web && npm install && npm run build)
```

## Abrir o editor {#open-the-editor}

```powershell
.\askrgarden-cli.cmd serve --open
```

O editor abre em `http://127.0.0.1:8770`. No macOS e no Linux use `./askrgarden-cli.sh` do mesmo jeito. `.\askrgarden.cmd` (`./askrgarden.sh`) abre do jeito do programa pronto: na própria janela, encerrando quando a janela fecha.

| Opção | O que faz |
| --- | --- |
| `--open` | abre o navegador padrão no editor |
| `--app` | abre o editor em uma janela própria, sem as barras do navegador (Edge ou Chrome; senão, o navegador) |
| `--port 8780` | outra porta, se a 8770 estiver ocupada |
| `--library D:\Trees` | usa esta pasta para suas árvores e exportações nesta execução |
| `--exit-when-closed` | encerra o servidor quando a janela do editor é fechada |

O servidor escuta só no seu próprio computador (`127.0.0.1`). Ele não tem contas e não foi feito para ser colocado em uma rede.

## Experimente a linha de comando {#try-the-cli}

```powershell
.\askrgarden-cli.cmd new out\oak.askrgarden --preset broadleaf
.\askrgarden-cli.cmd export out\oak.askrgarden -f glb -o out\oak
```

O primeiro comando grava um projeto a partir de uma predefinição; o segundo o gera e grava `out\oak\oak.glb` com suas texturas e `oak_export.json`. Todos os comandos estão na [referência da linha de comando](../reference/cli).

## Rodar os testes (opcional) {#tests}

```powershell
.venv\Scripts\python -m pytest -q tests
```

## Solução de problemas {#troubleshooting}

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O navegador mostra uma página em branco ou "not found" | O editor não foi gerado | Rode `npm run build` em `web/` |
| `py` não é encontrado | O Python não está instalado, ou veio sem o atalho | Instale o Python 3.12+ de python.org, ou use `python` no lugar de `py -3.13` |
| A porta 8770 está em uso | Outro programa, ou outro AskrGarden, está usando | `serve --port 8780` |
| `--app` abre uma aba comum do navegador | O Edge ou o Chrome não foi encontrado | Use a aba: o editor funciona igual |

## Relacionados

- [Programas para desktop](../desktop.md)
- [Sua primeira árvore](first-tree.md)
- [Linha de comando](../reference/cli.md)
