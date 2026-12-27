# Qualquer cliente stdio

Qualquer programa que fale MCP por **stdio** pode usar o AskrGarden. O comando e a forma para Windows estão explicados em [O comando para dar ao seu agente](./#command).

## TL;DR

1. Dê ao seu cliente o comando `askrgarden-cli mcp --root <pasta>`, com caminhos completos.
2. Escolha **stdio** como transporte.
3. Chame `workspace_info` primeiro: ele lista as pastas em que o servidor pode mexer.
4. Para testar sem um cliente, use o MCP Inspector.

## O que o cliente precisa fazer {#contract}

- Iniciar o `askrgarden-cli mcp` como processo filho, com os argumentos que você escolheu.
- Enviar mensagens JSON-RPC 2.0 na entrada padrão, uma por linha (UTF-8), e ler as respostas na saída padrão, uma por linha.
- Ler as linhas de log do servidor na saída de erro, se quiser: o servidor não escreve mais nada na saída padrão.
- Para encerrá-lo, feche a entrada padrão dele.

A maioria dos clientes aceita a mesma entrada JSON, chamada `mcpServers`:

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

## Versões do protocolo {#versions}

O servidor responde à revisão `2026-07-28` (com `server/discover`) e às revisões antigas de handshake `2025-11-25`, `2025-06-18`, `2025-03-26` e `2024-11-05` (`initialize`, depois `notifications/initialized`). Ele oferece ferramentas, recursos e prompts. Não implementados, de propósito: assinaturas, progresso, cancelamento e notificações de log.

## Teste à mão {#try}

O MCP Inspector inicia um servidor e deixa você chamar as ferramentas dele pelo navegador:

```sh
npx @modelcontextprotocol/inspector /Applications/AskrGarden.app/Contents/MacOS/askrgarden-cli mcp --root /Users/you/trees
```

Ele precisa do Node.js. Chame `workspace_info` primeiro: ela lista as pastas que o servidor pode tocar.

Fonte: [MCP specification: transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports).

## Solução de problemas

| O que você vê | Por quê | Solução |
| --- | --- | --- |
| O servidor não inicia | O caminho não é absoluto, ou uma `\` não foi dobrada no JSON | Use o caminho completo do `askrgarden-cli` de [O comando para dar ao seu agente](./#command) |
| O cliente não consegue ler uma resposta | Ele mistura a saída de erros com a saída padrão | Leia as mensagens só da saída padrão |
| Uma ferramenta recusa um caminho | Ele está fora das pastas permitidas | Mude o `--root`, ou adicione `--allow <pasta>`: veja [O que o agente pode tocar](./#security) |

## Relacionados

- [Servidor MCP para agentes de IA](index.md)
- [Referência das ferramentas](tools.md)
