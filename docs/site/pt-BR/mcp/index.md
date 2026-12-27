# Servidor MCP para agentes de IA

O **Model Context Protocol** (MCP) permite que um agente de IA chame ferramentas que um programa oferece. O `askrgarden-cli mcp` é o servidor MCP do AskrGarden: um agente como Claude Code, Claude Desktop, Codex, OpenCode, Cursor ou Antigravity pode criar uma árvore a partir de uma predefinição, mudar o grafo de nodes, olhar uma imagem de preview, ler os números e exportar, pelo mesmo núcleo do editor e da linha de comando. O mesmo projeto gera os mesmos bytes que o `askrgarden-cli export`.

::: info Em validação
O servidor está escrito e testado no repositório (roteiro `mcp-server`, em validação). As páginas de cada cliente abaixo seguem a documentação oficial de cada um, lida em dezembro de 2026; nem todas foram testadas com o AskrGarden.
:::

## TL;DR

1. Encontre o caminho completo do `askrgarden-cli` na [tabela](#command).
2. Adicione-o ao seu agente com os argumentos `mcp --root <pasta de trabalho>`: escolha o seu [agente](#setup).
3. Peça uma árvore com as suas palavras, por exemplo "faça uma bétula pequena e me mostre uma prévia".
4. Adicione `--allow <pasta>` quando o agente precisar de outra pasta.

## Iniciar o servidor {#start}

```sh
askrgarden-cli mcp --root <workspace folder> [--library <folder>] [--allow <folder>]
```

| Opção | Significado |
| --- | --- |
| `--root` | a pasta de trabalho: os caminhos relativos nos argumentos das ferramentas começam aqui (padrão: a pasta atual) |
| `--library` | sua pasta da biblioteca (padrão: a configuração salva do editor, senão `Documents/AskrGarden`) |
| `--allow` | mais uma pasta que as ferramentas podem ler e gravar; repita para várias |

O servidor conversa por **stdio**: o programa do agente o inicia e troca mensagens JSON pela entrada e pela saída dele. Você não o roda à mão; você o adiciona à configuração do seu agente. O processo termina quando o agente o fecha.

## O comando para dar ao seu agente {#command}

Todo cliente precisa de um comando e dos argumentos dele. Use caminhos absolutos.

| Como você instalou o AskrGarden | Comando |
| --- | --- |
| Instalador do Windows | `C:\Users\you\AppData\Local\Programs\AskrGarden\askrgarden-cli.exe` (instalado para todos os usuários: `C:\Program Files\AskrGarden\askrgarden-cli.exe`) |
| Imagem de disco do macOS | `/Applications/AskrGarden.app/Contents/MacOS/askrgarden-cli` |
| zip (qualquer sistema) | `askrgarden-cli` (`askrgarden-cli.exe`) dentro da pasta descompactada |
| código-fonte | `/path/to/TreeGenerator/askrgarden-cli.sh`; no Windows `C:\path\to\TreeGenerator\.venv\Scripts\python.exe` com `-m treegen` antes dos argumentos e `PYTHONPATH=C:\path\to\TreeGenerator` |

Os argumentos são `mcp --root <pasta de trabalho>`, por exemplo `mcp --root C:\Users\you\Trees`. Se você colocou o `askrgarden-cli` no PATH ([Programas desktop](../desktop#path)), o comando pode ser só `askrgarden-cli`, mas o caminho completo funciona até nos clientes que não leem o PATH do seu shell.

O `askrgarden-cli.exe` é um programa de verdade, então todo cliente consegue iniciá-lo. No código-fonte, os lançadores `.cmd` são arquivos em lote que alguns clientes não rodam sem shell: por isso lá vai a forma com Python.

## O que o agente pode tocar {#security}

- As ferramentas leem e gravam **só** dentro das pastas permitidas: a raiz do espaço de trabalho, sua pasta da biblioteca e cada pasta de `--allow`. Qualquer outro caminho é recusado, com uma mensagem que lista as pastas permitidas.
- As árvores de exemplo que vêm com o AskrGarden são só de leitura. Um agente copia uma com `save_project` antes de mudá-la.
- Um projeto cujas texturas ou malhas apontam para fora das pastas permitidas é recusado.
- Sem acesso à rede, sem shell. O único outro programa que ele pode iniciar é o PBrokkR (PBRGenerator), para `make_textures`, quando você o configurou.
- As exportações sobrescrevem arquivos de mesmo nome na pasta de saída (padrão `<root>/out/exports/<project name>`).
- Como o `askrgarden-cli serve`, o servidor é local e de um só usuário e não tem login. Inicie-o só a partir de um cliente em que você confia, e mantenha o `--allow` estreito.

## Uma sessão típica {#session}

1. `list_presets`, depois `new_project` a partir da predefinição mais próxima do que você pediu.
2. `describe_node` para conhecer os parâmetros de um node, depois `set_params` para mudá-los.
3. `validate_project` e `build_project` para conferir o resultado e ler os números (altura, copa, triângulos por LOD).
4. `render_preview` para olhar uma imagem; repita de 2 a 4.
5. `export_project` para gravar GLB, glTF, FBX, OBJ ou USD com texturas e, se quiser, o impostor.

Dois prompts prontos ajudam: `build_tree_from_description` e `tune_tree`. Veja a [Referência das ferramentas](./tools).

## Configure no seu agente {#setup}

| Agente | Página |
| --- | --- |
| Claude Code, Claude Desktop | [Claude Code e Claude Desktop](./claude) |
| Codex | [Codex](./codex) |
| OpenCode | [OpenCode](./opencode) |
| Cursor | [Cursor](./cursor) |
| Antigravity | [Antigravity](./antigravity) |
| qualquer outro que fale MCP por stdio | [Qualquer cliente stdio](./generic) |

## Sem cliente MCP: `manifest` e `call` {#forge-contract}

Toda ferramenta também roda direto pela linha de comando, com JSON na entrada e na saída. Os outros apps do SIMSDEV Forge usam o AskrGarden assim (o *contrato dos apps do Forge*), e os seus scripts também podem:

```powershell
askrgarden-cli manifest                                    # nome, versão e cada ferramenta com seus argumentos
askrgarden-cli call list_presets                           # roda uma ferramenta e mostra o resultado em JSON
askrgarden-cli call new_project --args "{\"path\": \"C:/arvores/carvalho.askrgarden\", \"preset\": \"broadleaf\"}"
askrgarden-cli call export_project --args @export.json     # os argumentos num arquivo
```

Os nomes e argumentos são os da [Referência das ferramentas](./tools). Uma ferramenta que falha mostra `{"error": "...", "status": 400}` e sai com código 1. Diferente do servidor MCP, o `call` não fica preso às pastas de trabalho: alcança qualquer caminho, como os outros comandos. Cada execução também deixa `%APPDATA%\SIMSDEV Forge\apps\askrgarden.json`, para os outros apps do Forge acharem o AskrGarden, instalado ou pelo código.

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O agente não lista o servidor | O comando não é um caminho completo, ou é um arquivo `.cmd` | Use `askrgarden-cli.exe`, ou a forma com Python da [tabela](#command) |
| Um caminho é recusado | Ele está fora da pasta de trabalho, da biblioteca e das pastas de `--allow` | Adicione a pasta com `--allow` |
| Um exemplo não pode ser mudado | Os exemplos são somente leitura | Copie primeiro com `save_project` |
| Uma exportação demora demais para o cliente | O impostor pode levar mais de um minuto | Aumente o tempo limite de ferramentas do cliente |

## Relacionados

- [Referência das ferramentas](tools.md)
- [Linha de comando](../reference/cli.md)
- [Programas para desktop](../desktop.md)
