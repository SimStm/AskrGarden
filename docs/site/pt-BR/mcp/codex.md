# Codex

O Codex CLI da OpenAI, a extensão de IDE e o aplicativo desktop dividem um arquivo de configuração: `~/.codex/config.toml` (ou `.codex/config.toml` dentro de um projeto confiável). O comando e a forma para Windows estão explicados em [O comando para dar ao seu agente](./#command).

## TL;DR

1. Rode `codex mcp add askrgarden --` seguido do caminho completo do `askrgarden-cli` e de `mcp --root <pasta>`.
2. Ou escreva a entrada em `~/.codex/config.toml`.
3. Confira com `codex mcp list`, ou `/mcp` dentro de uma sessão.

## Adicionar o servidor {#add}

Por um terminal:

```sh
codex mcp add askrgarden -- /Applications/AskrGarden.app/Contents/MacOS/askrgarden-cli mcp --root /Users/you/trees
```

Ou escreva você mesmo a entrada no `config.toml`:

```toml
[mcp_servers.askrgarden]
command = "/Applications/AskrGarden.app/Contents/MacOS/askrgarden-cli"
args = ["mcp", "--root", "/Users/you/trees"]
```

No Windows (aspas simples mantêm as barras invertidas como estão):

```toml
[mcp_servers.askrgarden]
command = 'C:\Users\you\AppData\Local\Programs\AskrGarden\askrgarden-cli.exe'
args = ["mcp", "--root", 'C:\Users\you\Trees']
```

Outras chaves que você pode precisar: `cwd`, `startup_timeout_sec` (padrão 10) e `tool_timeout_sec` (padrão 60). Uma exportação com impostor pode levar mais de 60 s: aumente `tool_timeout_sec` para 300 se as exportações estourarem o tempo.

Na extensão de IDE: menu de engrenagem > **MCP servers** > **Add server** > **STDIO**. A extensão e o aplicativo desktop oferecem um botão **Restart** depois que você salva.

## Conferir {#check}

`codex mcp list` lista o servidor; `/mcp` dentro de uma sessão do Codex mostra o servidor com as ferramentas dele.

Fonte: [Codex: MCP](https://developers.openai.com/codex/mcp).

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O servidor não inicia no Windows | As barras invertidas foram lidas como escape | Ponha o caminho entre aspas simples |
| Uma exportação estoura o tempo | Uma ferramenta pode rodar por 60 s | Aumente `tool_timeout_sec` para 300 |
| Uma ferramenta recusa um caminho | Ele está fora das pastas permitidas | Mude o `--root`, ou adicione `--allow <pasta>`: veja [O que o agente pode tocar](./#security) |

## Relacionados

- [Servidor MCP para agentes de IA](index.md)
- [Referência das ferramentas](tools.md)
