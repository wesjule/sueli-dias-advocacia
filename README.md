# Sueli Dias Advocacia: programa da recepção

Programa de Windows para o balcão do escritório: escaneia documentos, organiza por cliente com a ajuda do Claude e puxa arquivos que os clientes mandaram pelo WhatsApp.

> Demonstração em funcionamento. Todos os clientes, CPFs e processos que aparecem na tela são inventados. Não coloque dado real, senha ou token neste repositório.

## Como abrir

1. Baixe pelo botão verde **Code → Download ZIP** e extraia a pasta.
2. Abra `Sueli Dias Advocacia.exe`. Ele precisa ficar ao lado do `index.html`, das pastas `imagens`, `fontes` e `logo`.
3. Se o Windows avisar que não conhece o programa, é porque o arquivo não é assinado. Quem preferir pode gerar o próprio `.exe` (abaixo).

Para ver só a tela, sem scanner, Claude ou WhatsApp, abra o `index.html` no navegador: ele entra em modo de exemplo.

## O que cada arquivo faz

| Arquivo | Função |
|---|---|
| `index.html` | A tela inteira (HTML, CSS e JavaScript puros, sem framework) e os textos que instruem o Claude |
| `programa/sueli_dias.py` | Abre a janela do Windows (pywebview) e expõe as funções do Python para a tela |
| `programa/motor.py` | Scanner (WIA), PDFs, pastas dos clientes e chamadas ao Claude |
| `programa/whatsapp.py` e `whatsapp.js` | Lista e baixa fotos e PDFs recebidos pelo WhatsApp Web. Só recebe, nunca envia |
| `programa/REFAZER-PROGRAMA.bat` | Gera o `.exe` de novo (precisa do Python instalado) |

## O que precisa em cada computador

- Windows com WebView2 (já vem no Windows 11).
- **Scanner:** instalado no Windows com driver WIA.
- **Claude:** Claude Code instalado. O login é feito pelo botão "Conectar o Claude" e fica em `~/.claude-sueli`.
- **WhatsApp:** leitura do QR code na primeira vez. O login fica em `~/.sueli-whatsapp` e ocupa uma vaga de aparelho conectado.

Os documentos ficam em `Documentos\Sueli Dias - Clientes`, no próprio computador.

## Para integrar ao site

- O `index.html` conversa com o Python por `window.pywebview.api` (no código, `API()`). Num site essa ponte não existe: cada função usada precisa virar uma rota no servidor do site.
- **Scanner e pasta local só funcionam no computador.** O navegador não acessa o scanner sozinho. O caminho mais simples é manter este programa no balcão e fazê-lo enviar o PDF pronto para o site.
- **WhatsApp:** aqui é usado o WhatsApp Web. Como o escritório já tem Z-API, no site convém trocar esta parte por ela.
- **Claude:** aqui usa o login pessoal do Claude Code. Para um site com várias pessoas, use a API da Anthropic, com a chave guardada só no servidor.
- **ADVBOX:** este programa ainda não fala com o ADVBOX. A ligação existente no site pode ser usada para criar a tarefa quando um documento é entregue.

## Ainda não existe aqui

- Criação de tarefas no ADVBOX pelo chat.
- Resposta assistida no WhatsApp.
- Usuários e permissões por funcionária.
