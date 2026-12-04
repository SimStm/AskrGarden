# Aplicativo desktop (planejado)

::: warning Planejado, não construído
Ainda não existe um AskrGarden instalável. Esta página descreve o plano (roadmap `desktop-app`), que pode mudar. Hoje
você executa o AskrGarden a partir da pasta do código-fonte: [Instalar e executar](./guide/install).
:::

## O que existe hoje {#today}

O editor já se comporta como um programa desktop dentro do navegador: menus, painéis, atalhos, janelas de diálogo, a
sua própria pasta em `Documents/AskrGarden`. `treegen serve --app` o abre na própria janela (Microsoft Edge ou Chrome
em modo app), sem as barras do navegador.

![O editor rodando como uma janela de aplicativo](/images/editor-layout.png)

## O plano {#plan}

Quem não tem Python nem Node instala o AskrGarden no **Windows, macOS ou Linux** e recebe dois programas num só
pacote:

| Programa | Tipo | Faz |
| --- | --- | --- |
| `AskrGarden` | uma janela, sem console | inicia o servidor local numa porta livre e abre o editor; encerra o servidor quando a janela fecha |
| `treegen` | a linha de comando | os mesmos comandos de hoje |

Os dois compartilham uma cópia do Python e do numpy, empacotada com o PyInstaller (modo pasta, para que nada seja
extraído numa pasta temporária a cada início).

| Sistema | Entrega planejada |
| --- | --- |
| Windows | um instalador com entrada no menu Iniciar, associação de arquivos `.treegen.json` / `.treegenz` e uma opção para pôr o `treegen` no PATH; também um zip simples |
| macOS | `AskrGarden.app` num `.dmg`; um link de uma linha, documentado, para pôr o `treegen` no PATH |
| Linux | um `.tar.gz` (talvez um AppImage), um arquivo `.desktop` e um link em `~/.local/bin` |

A primeira versão só avisa quando existe uma versão mais nova; ela não se atualiza sozinha. Suas árvores ficam em
`Documents/AskrGarden`, fora do programa.
