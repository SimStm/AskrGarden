# Claude Code e Claude Desktop

O comando e a forma para Windows estão explicados em [O comando para dar ao seu agente](./#command).

## TL;DR

1. No Claude Code, rode `claude mcp add` com o caminho completo do `askrgarden-cli` depois do `--`.
2. No Claude Desktop, abra **Settings**, **Developer**, **Edit Config** e adicione o servidor ao JSON.
3. Feche o Claude Desktop por completo e abra de novo.
4. Confira com `claude mcp list`, ou em **Connectors** no Claude Desktop.

## Claude Code {#claude-code}

Adicione o servidor por um terminal. Tudo depois de `--` é a linha de comando do próprio servidor:

```sh
claude mcp add --transport stdio --scope user askrgarden -- /Applications/AskrGarden.app/Contents/MacOS/askrgarden-cli mcp --root /Users/you/trees
```

No Windows, com o programa instalado:

```sh
claude mcp add --transport stdio --scope user askrgarden -- C:\Users\you\AppData\Local\Programs\AskrGarden\askrgarden-cli.exe mcp --root C:\Users\you\Trees
```

O `--scope` decide onde a entrada é guardada:

| Escopo | Onde | Para |
| --- | --- | --- |
| `local` (padrão) | suas configurações de usuário, só para o projeto atual | você, neste projeto |
| `project` | `.mcp.json` na raiz do projeto | todos que clonarem o projeto |
| `user` | suas configurações de usuário | você, em todos os projetos |

O `.mcp.json` de um projeto fica assim:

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

**Confira:** `claude mcp list` mostra `Connected` ou `Failed to connect`; dentro de uma sessão, `/mcp` mostra o servidor e as ferramentas dele. Um servidor do `.mcp.json` espera a sua aprovação na primeira vez que você inicia o `claude` nessa pasta.

Fonte: [Claude Code: MCP](https://code.claude.com/docs/en/mcp).

## Claude Desktop {#claude-desktop}

1. Abra **Settings** pelo menu Claude da barra de menus do sistema (não pelas configurações dentro da janela), vá à aba **Developer** e clique em **Edit Config**. Ele abre o `claude_desktop_config.json`, criando-o se for preciso:

   | Sistema | Arquivo |
   | --- | --- |
   | macOS | `~/Library/Application Support/Claude/claude_desktop_config.json` |
   | Windows | `%APPDATA%\Claude\claude_desktop_config.json` |

2. Adicione o servidor:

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

   No macOS, `"command": "/Applications/AskrGarden.app/Contents/MacOS/askrgarden-cli"` e `"args": ["mcp", "--root", "/Users/you/trees"]`. No JSON, cada `\` de um caminho do Windows se escreve `\\`.
3. Feche o Claude Desktop por completo e inicie de novo.

**Confira:** numa conversa, abra o menu no canto inferior esquerdo da caixa de mensagem (**Add files, connectors, and more**), depois **Connectors**: o `askrgarden` aparece na lista com as ferramentas dele.

Fonte: [MCP: Connect to local MCP servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers).

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O servidor não inicia | O caminho não é absoluto, ou uma `\` não foi dobrada no JSON | Use o caminho completo do `askrgarden-cli` de [O comando para dar ao seu agente](./#command) |
| O servidor do `.mcp.json` não faz nada | O Claude Code pede a sua aprovação antes | Abra o `claude` nessa pasta e aprove |
| Uma ferramenta recusa um caminho | Ele está fora das pastas permitidas | Mude o `--root`, ou adicione `--allow <pasta>`: veja [O que o agente pode tocar](./#security) |

## Relacionados

- [Servidor MCP para agentes de IA](index.md)
- [Referência das ferramentas](tools.md)
