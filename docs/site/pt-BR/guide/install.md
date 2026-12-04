# Instalar e executar

O jeito mais fácil é o programa pronto: baixe o zip do seu sistema na
[página de releases](https://github.com/SimStm/TreeGenerator/releases), descompacte e abra o `askrgarden`. Não precisa
de Python nem de Node; veja [Programas para desktop](../desktop). O resto desta página roda o AskrGarden a partir da
pasta do código-fonte, onde tudo é instalado **dentro da pasta do repositório**: nada vai para o Python ou o Node do
seu sistema.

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

A primeira linha cria um ambiente Python privado em `.venv`. A última linha gera o editor em `web/dist`; repita-a
depois de atualizar o código-fonte.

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

O editor abre em `http://127.0.0.1:8770`. No macOS e no Linux use `./askrgarden-cli.sh` do mesmo jeito.
`.\askrgarden.cmd` (`./askrgarden.sh`) abre do jeito do programa pronto: na própria janela, encerrando quando a janela
fecha.

| Opção | O que faz |
| --- | --- |
| `--open` | abre o navegador padrão no editor |
| `--app` | abre o editor em uma janela própria, sem as barras do navegador (Edge ou Chrome; senão, o navegador) |
| `--port 8780` | outra porta, se a 8770 estiver ocupada |
| `--library D:\Trees` | usa esta pasta para suas árvores e exportações nesta execução |
| `--exit-when-closed` | encerra o servidor quando a janela do editor é fechada |

O servidor escuta só no seu próprio computador (`127.0.0.1`). Ele não tem contas e não foi feito para ser colocado
em uma rede.

## Experimente a linha de comando {#try-the-cli}

```powershell
.\askrgarden-cli.cmd new out\oak.treegen.json --preset broadleaf
.\askrgarden-cli.cmd export out\oak.treegen.json -f glb -o out\oak
```

O primeiro comando grava um projeto a partir de uma predefinição; o segundo o gera e grava `out\oak\oak.glb` com
suas texturas e `oak_export.json`. Todos os comandos estão na [referência da linha de comando](../reference/cli).

## Rodar os testes (opcional) {#tests}

```powershell
.venv\Scripts\python -m pytest -q tests
```

## Se algo der errado {#troubleshooting}

| Sintoma | O que verificar |
| --- | --- |
| O navegador mostra uma página em branco ou "not found" | o editor não foi gerado: rode `npm run build` em `web/` |
| `py` não é encontrado | instale o Python 3.12+ de python.org, ou use `python` no lugar de `py -3.13` |
| A porta 8770 está em uso | `serve --port 8780` |
| `--app` abre uma aba normal do navegador | Edge ou Chrome não foi encontrado; o editor continua funcionando na aba |
