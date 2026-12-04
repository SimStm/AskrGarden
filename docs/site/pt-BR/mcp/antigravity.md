# Antigravity

O Google Antigravity lê os servidores MCP do `mcp_config.json`. O comando e a forma para Windows estão explicados em
[O comando para dar ao seu agente](./#command).

## Abrir a configuração {#open}

| Onde | Como |
| --- | --- |
| a IDE | **…** no painel lateral do agente > **MCP Servers** > **Manage MCP Servers** > **View raw config** |
| o aplicativo | **Customizations** > **Installed** > **MCP Servers**; **Copy Config File Path** dá o caminho do arquivo |
| a CLI | `/mcp` abre o gerenciador de servidores, com status e recarregar |

Os arquivos são `~/.gemini/config/mcp_config.json` (todos os espaços de trabalho) e
`<workspace>/.agents/mcp_config.json` (um espaço de trabalho).

## Adicionar o servidor {#add}

```json
{
  "mcpServers": {
    "treegen": {
      "command": "/path/to/TreeGenerator/treegen.sh",
      "args": ["mcp", "--root", "/home/you/trees"]
    }
  }
}
```

No Windows:

```json
{
  "mcpServers": {
    "treegen": {
      "command": "C:\\path\\to\\TreeGenerator\\.venv\\Scripts\\python.exe",
      "args": ["-m", "treegen", "mcp", "--root", "C:\\Users\\you\\Trees"],
      "env": { "PYTHONPATH": "C:\\path\\to\\TreeGenerator" }
    }
  }
}
```

Outras chaves: `cwd`, `disabled`, `timeoutSeconds`, `enabledTools` e `disabledTools` (para oferecer só algumas
ferramentas).

## Conferir {#check}

O gerenciador de servidores (IDE, aplicativo, ou `/mcp` na CLI) mostra o status do servidor. O aplicativo tem
**Restart** no menu de cada servidor.

Fonte: [Antigravity: MCP](https://antigravity.google/docs/mcp).
