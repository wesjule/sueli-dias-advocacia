# Programa "Sueli Dias Advocacia" — abre o painel numa janela própria do Windows (sem navegador).
# A tela em si é o index.html que fica na mesma pasta do .exe; mexer nele não exige refazer o programa.
import os, sys
import webview
from motor import Motor
from whatsapp import WhatsApp, PASTA_LOGIN

def pasta_do_programa():
    if getattr(sys, 'frozen', False):          # rodando como .exe
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # rodando como .py (pasta acima de programa/)

FOLGA = (15, 38)   # o pywebview sem moldura encolhe a janela nisso (medido em tela com zoom de 125%)

def area_util():
    """Tela inteira MENOS a barra de tarefas, nas mesmas medidas do pywebview."""
    import ctypes
    from ctypes import wintypes
    t = webview.screens[0]
    try:
        r = wintypes.RECT(); ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)
        fis = ctypes.windll.user32.GetSystemMetrics(0) or t.width      # largura em pixels de verdade
        k = t.width / fis if fis else 1
        return int(r.left*k), int(r.top*k), int((r.right-r.left)*k), int((r.bottom-r.top)*k)
    except Exception:
        return t.x, t.y, t.width, t.height - 48

class Janela(Motor, WhatsApp):
    """Botões da barra de título feita no próprio visual do programa."""
    def __init__(self): Motor.__init__(self); WhatsApp.__init__(self); self._cheia = True
    def minimizar(self): self._w.minimize()
    def maximizar(self):
        t = webview.screens[0]; a = area_util()
        if self._cheia:                      # volta para uma janela menor, no meio da tela
            w, h = int(t.width*.8), int(t.height*.85)
            self._w.resize(w, h); self._w.move(t.x + (t.width-w)//2, t.y + (t.height-h)//2)
        else:                                # ocupa a tela inteira de novo
            self._w.move(a[0], a[1]); self._w.resize(a[2]+FOLGA[0], a[3]+FOLGA[1])
        self._cheia = not self._cheia
        return self._cheia
    def fechar(self): self._wa_sair(); self._w.destroy()

if __name__ == '__main__':
    base = pasta_do_programa()
    pagina = os.path.join(base, 'index.html')
    if not os.path.exists(pagina):
        webview.create_window('Sueli Dias Advocacia', html='<body style="background:#0B111C;color:#eee;font:16px Segoe UI;padding:40px">Não achei o arquivo <b>index.html</b> ao lado do programa.<br>Deixe o programa dentro da pasta Dra-Sueli-sistema.</body>')
        webview.start(); sys.exit()
    api = Janela()
    tela = webview.screens[0]; area = area_util()          # abre ocupando a tela inteira (o 'maximized' do pywebview desloca a página em tela com zoom de 125%)
    api._w = webview.create_window('Sueli Dias Advocacia', url=pagina, js_api=api,
                                  width=area[2]+FOLGA[0], height=area[3]+FOLGA[1], min_size=(1000, 650),
                                  frameless=True, easy_drag=False, x=area[0], y=area[1], background_color='#070C15')
    api._w.events.closed += api._wa_sair
    # private_mode=False guarda o login do WhatsApp. Aí o pywebview usaria sempre a porta 42001, que outro programa
    # do notebook (Remédios) já ocupa -> a janela abria a tela DELE. Por isso a porta livre é escolhida aqui.
    import socket
    with socket.socket() as k: k.bind(('127.0.0.1', 0)); porta = k.getsockname()[1]
    os.makedirs(PASTA_LOGIN, exist_ok=True)
    webview.start(globals().get('AO_ABRIR'), http_server=True, http_port=porta, private_mode=False, storage_path=PASTA_LOGIN)
