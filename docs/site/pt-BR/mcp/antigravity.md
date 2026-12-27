# Antigravity

O Google Antigravity lê os servidores MCP do `mcp_config.json`. O comando e a forma para Windows estão explicados em [O comando para dar ao seu agente](./#command).

## TL;DR

1. Abra **MCP Servers**, **Manage MCP Servers**, **View raw config** no painel do agente.
2. Cole a entrada de [Adicionar o servidor](#add) com o caminho completo do `askrgarden-cli`.
3. Confira a situação no gerenciador de servidores.

## Abrir a configuração {#open}

| Onde | Como |
| --- | --- |
| a IDE | **…** no painel lateral do agente > **MCP Servers** > **Manage MCP Servers** > **View raw config** |
| o aplicativo | **Customizations** > **Installed** > **MCP Servers**; **Copy Config File Path** dá o caminho do arquivo |
| a CLI | `/mcp` abre o gerenciador de servidores, com status e recarregar |

Os arquivos são `~/.gemini/config/mcp_config.json` (todos os espaços de trabalho) e `<workspace>/.agents/mcp_config.json` (um espaço de trabalho).

## Adicionar o servidor {#add}

```json
{
  "mcpServers": {
    "askrgarden": {
      "command": "/Applications/AskrGarden.app/Contents/MacOS/askrgarden-cli",
      "args": ["mcp", "--root", "/Users/you/trees"]
    }
  }
}
```

No Windows:

```json
{
  "mcpServers": {
    "askrgarden": {
      "command": "C:\\Users\\you\\AppData\\Local\\Programs\\AskrGarden\\askrgarden-cli.exe",
      "args": ["mcp", "--root", "C:\\Users\\you\\Trees"]
    }
  }
}
```

Outras chaves: `cwd`, `disabled`, `timeoutSeconds`, `enabledTools` e `disabledTools` (para oferecer só algumas ferramentas).

## Conferir {#check}

O gerenciador de servidores (IDE, aplicativo, ou `/mcp` na CLI) mostra o status do servidor. O aplicativo tem **Restart** no menu de cada servidor.

Fonte: [Antigravity: MCP](https://antigravity.google/docs/mcp).

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O servidor não inicia | O caminho não é absoluto, ou uma `\` não foi dobrada no JSON | Use o caminho completo do `askrgarden-cli` de [O comando para dar ao seu agente](./#command) |
| O servidor aparece, mas não responde | Ele foi mudado enquanto rodava | Use **Restart** no menu do servidor |
| Uma ferramenta recusa um caminho | Ele está fora das pastas permitidas | Mude o `--root`, ou adicione `--allow <pasta>`: veja [O que o agente pode tocar](./#security) |

## Relacionados

- [Servidor MCP para agentes de IA](index.md)
- [Referência das ferramentas](tools.md)
