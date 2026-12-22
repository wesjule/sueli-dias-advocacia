# WhatsApp Web dentro do programa (janela WebView2 própria, login próprio por QR Code).
# - Só LÊ: procura uma conversa e baixa os arquivos dela, sempre porque alguém clicou no botão. Nunca envia nada.
# - O login fica em PASTA_LOGIN, fora da pasta do projeto (que o servidor 8472 mostra na rede).
import base64, io, json, os, sys, threading, time
import webview
from motor import TRAVA_PDFIUM

PASTA_LOGIN = os.path.join(os.path.expanduser('~'), '.sueli-whatsapp')
ESTADO_JS = "document.querySelector('#pane-side')?'pronto':document.querySelector('canvas,[data-ref]')?'qr':'carregando'"

def _roteiro():
    with open(os.path.join(getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__))), 'whatsapp.js'), encoding='utf-8') as a: return a.read()

ERROS = {'venceu': 'O WhatsApp já apagou este arquivo do servidor. Abra-o no celular e peça de novo.', 'incompleto': 'Um arquivo veio incompleto. Tente de novo.', 'sumiu': 'A mensagem com este arquivo não existe mais.'}

PAGINAS = 40   # quantas páginas de um PDF viram imagem para ver na tela; o arquivo guardado vai sempre completo

class WhatsApp:
    def __init__(self):
        self._wa = None; self._wa_trava = threading.Lock(); self._saindo = False
        from motor import FOLHAS
        self._folhas = FOLHAS

    def _wa_janela(self, escondida=False):
        with self._wa_trava:
            if not self._wa:
                self._wa = webview.create_window('WhatsApp do escritório', 'https://web.whatsapp.com/', width=1120, height=800, hidden=escondida, background_color='#111B21')
                self._wa.events.closing += self._wa_fechando
        return self._wa

    def _wa_fechando(self):
        if self._saindo: return True
        threading.Thread(target=self._wa.hide, daemon=True).start()   # o X só esconde: continua conectado
        return False

    def _wa_js(self, js):
        """run_js e não evaluate_js: este usa eval(), que a página do WhatsApp pode bloquear."""
        return self._wa.run_js(js)

    def wa_conectar(self):
        w = self._wa_janela(); w.show(); return True

    def wa_estado(self):
        if not self._wa: return 'ligado-antes' if os.path.exists(os.path.join(PASTA_LOGIN, 'conectado')) else 'fechado'
        try: e = self._wa_js(ESTADO_JS) or 'carregando'
        except Exception: return 'carregando'
        if e == 'pronto': open(os.path.join(PASTA_LOGIN, 'conectado'), 'w').close()
        return e

    def _wa_pronto(self):
        """Deixa a página pronta para usar. Devolve None se deu certo ou o aviso para a tela."""
        if not self._wa:
            if self.wa_estado() == 'fechado': return 'qr'
            self._wa_janela(escondida=True)
        for _ in range(90):
            e = self.wa_estado()
            if e == 'pronto': return None
            if e == 'qr': return 'qr'
            time.sleep(.5)
        return 'O WhatsApp não abriu. Confira a internet e tente de novo.'

    def _wa_pede(self, acao, *args, limite=60):
        if self._wa_js('typeof SUELI') != 'object': self._wa_js(_roteiro() + ';0')
        k = 'k%d' % time.time_ns()
        self._wa_js('SUELI.%s(%s);0' % (acao, ','.join(json.dumps(x) for x in (k,) + args)))
        fim = time.time() + limite
        while time.time() < fim:
            r = self._wa_js('JSON.stringify(SUELI.pega(%s))' % json.dumps(k))
            r = json.loads(r) if isinstance(r, str) else r
            if r:
                if 'erro' in r: raise RuntimeError(r['erro'])
                return r['ok']
            time.sleep(.25)
        raise RuntimeError('demorou')

    def wa_preparar(self):
        """Ao abrir o programa: se o WhatsApp já foi conectado antes, abre a página escondida e deixa carregando,
        para a lista já estar pronta quando a atendente clicar (a primeira carga leva de 15 s a 1 min)."""
        if self.wa_estado() == 'ligado-antes': threading.Thread(target=self._wa_pronto, daemon=True).start()
        return True

    def wa_esconder(self):
        if self._wa: self._wa.hide()
        return True

    def wa_procurar(self, nome, vistos=None):
        e = self._wa_pronto()
        if e: return {'erro': e}
        try: return {'lista': self._wa_pede('procurar', str(nome)[:60], vistos or [])}
        except Exception: return {'erro': 'Não consegui procurar no WhatsApp. Tente de novo.'}

    def wa_baixar(self, mensagem, senha=''):
        """Baixa UM arquivo recebido e guarda como folhas (uma imagem por página), igual ao scanner.
        Do PDF guarda também o original inteiro (folhas/<base>.pdf), que é o que vai para a pasta do cliente."""
        from PIL import Image, ImageOps
        e = self._wa_pronto()
        if e: return {'erro': e}
        try:
            r = self._wa_pede('baixar', str(mensagem), limite=120); dados = base64.b64decode(r['dados']); ims = []; base = format(time.time_ns(), 'x'); total = 1
            if dados[:5] == b'%PDF-':
                import pypdfium2
                with TRAVA_PDFIUM:
                    try: pdf = pypdfium2.PdfDocument(dados, password=str(senha) or None)
                    except pypdfium2.PdfiumError as x:
                        if getattr(x, 'err_code', None) == 4 or 'password' in str(x).lower(): return {'senha': True, 'nome': r.get('nome') or 'PDF'}
                        raise
                    total = len(pdf)
                    for n in range(min(total, PAGINAS)): ims.append(pdf[n].render(scale=150/72).to_pil().convert('RGB'))
                    pdf.save(os.path.join(self._folhas, base + '.pdf'), flags=3)   # 3 = sem a senha, para o escritório abrir sempre
                    pdf.close()
            else: ims = [ImageOps.exif_transpose(Image.open(io.BytesIO(dados))).convert('RGB')]
            ids = []
            for im in ims:
                im.thumbnail((2000, 2000)); i = base + 'w%02d' % len(ids)
                im.save(os.path.join(self._folhas, i + '.jpg'), quality=88, dpi=(150, 150)); ids.append(i)
            return {'ids': ids, 'pdf': dados[:5] == b'%PDF-', 'total': total}
        except Exception as x: return {'erro': ERROS.get(str(x), 'Não consegui baixar um dos arquivos. Tente de novo.')}

    def _wa_sair(self):
        self._saindo = True
        if self._wa:
            try: self._wa.destroy()
            except Exception: pass
