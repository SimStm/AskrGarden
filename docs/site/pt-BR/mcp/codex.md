# Codex

O Codex CLI da OpenAI, a extensão de IDE e o aplicativo desktop dividem um arquivo de configuração:
`~/.codex/config.toml` (ou `.codex/config.toml` dentro de um projeto confiável). O comando e a forma para Windows
estão explicados em [O comando para dar ao seu agente](./#command).

## Adicionar o servidor {#add}

Por um terminal:

```sh
codex mcp add treegen -- /path/to/TreeGenerator/treegen.sh mcp --root /home/you/trees
```

Ou escreva você mesmo a entrada no `config.toml`:

```toml
[mcp_servers.treegen]
command = "/path/to/TreeGenerator/treegen.sh"
args = ["mcp", "--root", "/home/you/trees"]
```

No Windows (aspas simples mantêm as barras invertidas como estão):

```toml
[mcp_servers.treegen]
command = 'C:\path\to\TreeGenerator\.venv\Scripts\python.exe'
args = ["-m", "treegen", "mcp", "--root", 'C:\Users\you\Trees']
env = { PYTHONPATH = 'C:\path\to\TreeGenerator' }
```

Outras chaves que você pode precisar: `cwd`, `startup_timeout_sec` (padrão 10) e `tool_timeout_sec` (padrão 60). Uma
exportação com impostor pode levar mais de 60 s: aumente `tool_timeout_sec` para 300 se as exportações estourarem o
tempo.

Na extensão de IDE: menu de engrenagem > **MCP servers** > **Add server** > **STDIO**. A extensão e o aplicativo
desktop oferecem um botão **Restart** depois que você salva.

## Conferir {#check}

`codex mcp list` lista o servidor; `/mcp` dentro de uma sessão do Codex mostra o servidor com as ferramentas dele.

Fonte: [Codex: MCP](https://developers.openai.com/codex/mcp).
