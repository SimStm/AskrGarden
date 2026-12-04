# Claude Code e Claude Desktop

O comando e a forma para Windows estão explicados em [O comando para dar ao seu agente](./#command).

## Claude Code {#claude-code}

Adicione o servidor por um terminal. Tudo depois de `--` é a linha de comando do próprio servidor:

```sh
claude mcp add --transport stdio --scope user treegen -- /path/to/TreeGenerator/treegen.sh mcp --root /home/you/trees
```

No Windows, com a forma Python:

```sh
claude mcp add --transport stdio --scope user --env PYTHONPATH=C:\path\to\TreeGenerator treegen -- C:\path\to\TreeGenerator\.venv\Scripts\python.exe -m treegen mcp --root C:\Users\you\Trees
```

O `--scope` decide onde a entrada é guardada:

| Escopo | Onde | Para |
| --- | --- | --- |
| `local` (padrão) | suas configurações de usuário, só para o projeto atual | você, neste projeto |
| `project` | `.mcp.json` na raiz do projeto | todos que clonarem o projeto |
| `user` | suas configurações de usuário | você, em todos os projetos |

Ponha o `--env` antes do nome do servidor e deixe outra opção entre eles, como acima: a CLI lê um nome que vem logo
depois de `--env` como mais uma variável.

O `.mcp.json` de um projeto fica assim:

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

**Confira:** `claude mcp list` mostra `Connected` ou `Failed to connect`; dentro de uma sessão, `/mcp` mostra o
servidor e as ferramentas dele. Um servidor do `.mcp.json` espera a sua aprovação na primeira vez que você inicia o
`claude` nessa pasta.

Fonte: [Claude Code: MCP](https://code.claude.com/docs/en/mcp).

## Claude Desktop {#claude-desktop}

1. Abra **Settings** pelo menu Claude da barra de menus do sistema (não pelas configurações dentro da janela), vá à
   aba **Developer** e clique em **Edit Config**. Ele abre o `claude_desktop_config.json`, criando-o se for preciso:

   | Sistema | Arquivo |
   | --- | --- |
   | macOS | `~/Library/Application Support/Claude/claude_desktop_config.json` |
   | Windows | `%APPDATA%\Claude\claude_desktop_config.json` |

2. Adicione o servidor:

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

   No macOS, `"command": "/path/to/TreeGenerator/treegen.sh"` e `"args": ["mcp", "--root", "/Users/you/trees"]`.
   No JSON, cada `\` de um caminho do Windows se escreve `\\`.
3. Feche o Claude Desktop por completo e inicie de novo.

**Confira:** numa conversa, abra o menu no canto inferior esquerdo da caixa de mensagem (**Add files, connectors, and
more**), depois **Connectors**: o `treegen` aparece na lista com as ferramentas dele.

Fonte: [MCP: Connect to local MCP servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers).
