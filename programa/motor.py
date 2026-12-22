# Motor do programa: scanner, pastas dos clientes e conversa com o Claude.
# - Os arquivos ficam FORA da pasta do projeto (em Documentos\Sueli Dias - Clientes), porque a pasta
#   do projeto é mostrada na rede pelo servidor 8472 e documento escaneado não pode aparecer lá.
# - O Claude roda com um login SÓ deste programa (pasta PASTA_CONTA), sempre pelo plano mensal.
#   Se a conta for chave de API, o programa se recusa a usar (decisão do dono, 16/12/2026).
import base64, datetime, io, json, os, re, shutil, subprocess, threading, time

PASTA = os.environ.get('SUELI_PASTA') or os.path.join(os.path.expanduser('~'), 'Documents', 'Sueli Dias - Clientes')
SIS = os.path.join(PASTA, '_sistema')
FOLHAS = os.path.join(SIS, 'folhas')
ESTADO = os.path.join(SIS, 'estado.json')
PASTA_CONTA = os.path.join(os.path.expanduser('~'), '.claude-sueli')
MODELO = 'claude-sonnet-5-5'
DPI = 150
SEM_JANELA = 0x08000000
NOVA_JANELA = 0x00000010
TRAVA_PDFIUM = threading.Lock()   # o leitor de PDF não aceita dois pedidos ao mesmo tempo

def _limpo(t, padrao='Documento'):
    t = re.sub(r'[<>:"/\\|?*\x00-\x1f]', ' ', str(t)); t = re.sub(r'\s+', ' ', t).strip(' .')
    return t[:110] or padrao

def _id_ok(i): return bool(re.fullmatch(r'[0-9a-z]{6,40}', str(i)))

def achar_claude():
    if os.environ.get('SUELI_CLAUDE'): return json.loads(os.environ['SUELI_CLAUDE'])   # só para teste
    for c in (os.path.join(os.environ.get('APPDATA', ''), 'npm', 'node_modules', '@anthropic-ai', 'claude-code', 'bin', 'claude.exe'),
              os.path.join(os.path.expanduser('~'), '.local', 'bin', 'claude.exe'), shutil.which('claude.exe')):
        if c and os.path.exists(c): return [c]
    return None

def ambiente():
    e = {k: v for k, v in os.environ.items() if not k.upper().startswith(('ANTHROPIC', 'CLAUDE'))}
    e['CLAUDE_CONFIG_DIR'] = PASTA_CONTA
    return e

ERROS_WIA = {0x80210003: 'Acabou o papel do alimentador.', 0x80210005: 'O scanner está desligado ou sem cabo.', 0x80210006: 'O scanner está ocupado. Espere um pouco e tente de novo.',
             0x80210007: 'O scanner está esquentando. Tente de novo em alguns segundos.', 0x8021000A: 'Perdi a conexão com o scanner. Confira o cabo.', 0x80210015: 'Não achei nenhum scanner ligado.'}

class Motor:
    def __init__(self):
        self._w = None; self._trava_scan = threading.Lock(); self._vagas = threading.Semaphore(3); self._trava_disco = threading.Lock(); self._trava_pdf = threading.Lock()
        for p in (FOLHAS, PASTA_CONTA): os.makedirs(p, exist_ok=True)
        os.makedirs(os.path.join(SIS, 'vazio'), exist_ok=True)

    # ---------- começo ----------
    def comecar(self):
        est = None
        for f in (ESTADO, ESTADO + '.bak'):
            try:
                with open(f, encoding='utf-8') as a: est = json.load(a)
                break
            except Exception: pass
        return {'estado': est, 'scanner': self.scanner(), 'conta': self.conta(), 'pasta': PASTA}

    def guardar(self, texto):
        json.loads(texto)                                   # nunca grava coisa quebrada por cima
        with self._trava_disco:
            tmp = ESTADO + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as a: a.write(texto)
            if os.path.exists(ESTADO): shutil.copyfile(ESTADO, ESTADO + '.bak')
            os.replace(tmp, ESTADO)
        return True

    def recomecar(self):
        """Volta a demonstração ao início. Não apaga nada: guarda tudo numa pasta com a data."""
        with self._trava_disco:
            dest = os.path.join(PASTA, '_guardado', datetime.datetime.now().strftime('%Y-%m-%d %Hh%Mm%S')); os.makedirs(dest)
            for n in os.listdir(PASTA):
                if n not in ('_sistema', '_guardado'): shutil.move(os.path.join(PASTA, n), os.path.join(dest, n))
            shutil.move(FOLHAS, os.path.join(dest, '_folhas')); os.makedirs(FOLHAS)
            for f in (ESTADO, ESTADO + '.bak'):
                if os.path.exists(f): shutil.move(f, os.path.join(dest, os.path.basename(f)))
        return True

    # ---------- scanner ----------
    def _wia(self):
        import win32com.client
        for x in win32com.client.Dispatch('WIA.DeviceManager').DeviceInfos:
            if x.Type == 1: return x
        return None

    def scanner(self):
        import pythoncom
        pythoncom.CoInitialize()
        try:
            x = self._wia(); nome = str(x.Properties('Name').Value) if x else None; x = None; return nome
        except Exception: return None
        finally: x = None; pythoncom.CoUninitialize()

    def escanear(self):
        if not self._trava_scan.acquire(blocking=False): return {'erro': 'O scanner já está trabalhando em outra folha.'}
        import pythoncom
        from PIL import Image, ImageStat
        pythoncom.CoInitialize(); x = it = None
        bruto = os.path.join(SIS, 'scan_%d.img' % time.time_ns())
        try:
            if os.environ.get('SUELI_SCAN'):                # só para teste: usa uma imagem no lugar do scanner
                time.sleep(1); im = Image.open(os.environ['SUELI_SCAN']).convert('RGB')
            else:
                x = self._wia()
                if not x: return {'erro': 'Não achei nenhum scanner ligado.'}
                it = x.Connect().Items(1)
                for k, v in ((6146, 1), (6147, DPI), (6148, DPI), (6149, 0), (6150, 0), (6151, int(8.27*DPI)), (6152, int(11.69*DPI))):
                    it.Properties(str(k)).Value = v
                it.Transfer('{B96B3CAB-0728-11D3-9D7B-0000F81EF32E}').SaveFile(bruto)
                with Image.open(bruto) as a: im = a.convert('RGB')
                if ImageStat.Stat(im.convert('L')).stddev[0] < 3.2: return {'erro': 'O vidro parece vazio. Ponha a folha virada para baixo e tente de novo.'}
            i = format(time.time_ns(), 'x'); im.save(os.path.join(FOLHAS, i + '.jpg'), quality=88, dpi=(DPI, DPI))
            return {'id': i, 'img': self.folha_img(i)}
        except Exception as e:
            cod = None
            try: cod = (e.excepinfo[5] if getattr(e, 'excepinfo', None) and e.excepinfo[5] else e.args[0]) & 0xFFFFFFFF
            except Exception: pass
            return {'erro': ERROS_WIA.get(cod, 'O scanner não respondeu. Confira se está ligado e tente de novo.')}
        finally:
            try: os.remove(bruto)
            except OSError: pass
            x = it = None; pythoncom.CoUninitialize(); self._trava_scan.release()

    def folha_img(self, i):
        if not _id_ok(i): return None
        try:
            with open(os.path.join(FOLHAS, i + '.jpg'), 'rb') as a: return 'data:image/jpeg;base64,' + base64.b64encode(a.read()).decode()
        except OSError: return None

    # ---------- pastas de verdade ----------
    def _destino(self, cliente, pasta, nome):
        d = os.path.join(PASTA, _limpo(cliente, 'Cliente'), _limpo(pasta, '01 - Documentos pessoais')); os.makedirs(d, exist_ok=True)
        base = _limpo(nome); f = os.path.join(d, base + '.pdf'); n = 2
        while os.path.exists(f): f = os.path.join(d, '%s (%d).pdf' % (base, n)); n += 1
        return f

    def salvar_pdf(self, ids, cliente, pasta, nome):
        """Folha escaneada ou foto entra como imagem; PDF recebido entra inteiro, como veio (todas as páginas, com o texto)."""
        from PIL import Image
        import pypdfium2
        partes = []
        for i in ids:
            if not _id_ok(i): continue
            orig = os.path.join(FOLHAS, i.split('w')[0] + '.pdf') if 'w' in i else ''
            if orig and os.path.exists(orig):
                if orig not in partes: partes.append(orig)
                continue
            m = io.BytesIO(); Image.open(os.path.join(FOLHAS, i + '.jpg')).convert('RGB').save(m, 'PDF', resolution=DPI); partes.append(m.getvalue())
        if not partes: return None
        with self._trava_pdf, TRAVA_PDFIUM:       # dois arquivos com o mesmo nome ao mesmo tempo: um não pode apagar o outro
            f = self._destino(cliente, pasta, nome)
            if len(partes) == 1 and isinstance(partes[0], str): shutil.copyfile(partes[0], f)
            elif len(partes) == 1:
                with open(f, 'wb') as a: a.write(partes[0])
            else:
                novo = pypdfium2.PdfDocument.new()
                for p in partes:
                    o = pypdfium2.PdfDocument(p); novo.import_pages(o); o.close()
                novo.save(f); novo.close()
        return os.path.relpath(f, PASTA)

    def mover_pdf(self, atual, cliente, pasta, nome):
        a = os.path.abspath(os.path.join(PASTA, atual))
        if not a.startswith(os.path.abspath(PASTA) + os.sep) or not os.path.exists(a): return atual
        with self._trava_pdf: f = self._destino(cliente, pasta, nome); shutil.move(a, f)
        return os.path.relpath(f, PASTA)

    def abrir_pasta(self, cliente):
        d = os.path.join(PASTA, _limpo(cliente, 'Cliente'))
        if not os.path.isdir(d): return False
        os.startfile(d); return True

    # ---------- Claude ----------
    def conta(self):
        c = achar_claude()
        if not c: return {'ok': False, 'motivo': 'sem-claude'}
        try:
            r = subprocess.run(c + ['auth', 'status', '--json'], capture_output=True, text=True, encoding='utf-8', env=ambiente(), creationflags=SEM_JANELA, timeout=25)
            j = json.loads(r.stdout)
        except Exception: return {'ok': False, 'motivo': 'sem-resposta'}
        if not j.get('loggedIn'): return {'ok': False, 'motivo': 'sem-login'}
        if j.get('apiKeySource') or 'api' in str(j.get('authMethod', '')).lower(): return {'ok': False, 'motivo': 'api'}
        return {'ok': True, 'plano': j.get('subscriptionType')}

    def conectar(self):
        c = achar_claude()
        if not c: return False
        subprocess.Popen(c + ['auth', 'login', '--claudeai'], env=ambiente(), creationflags=NOVA_JANELA); return True

    def _avisar(self, **d):
        try: self._w.evaluate_js('window.doClaude&&doClaude(%s)' % json.dumps(d))
        except Exception: pass

    def claude(self, pedido, sistema, texto, imagens=None):
        threading.Thread(target=self._claude, args=(pedido, sistema, texto, imagens or []), daemon=True).start(); return True

    def _claude(self, pedido, sistema, texto, imagens):
        with self._vagas:
            try: self._avisar(id=pedido, fim=True, **self._chamar(pedido, sistema, texto, imagens))
            except Exception: self._avisar(id=pedido, fim=True, erro='O Claude não respondeu. Tente de novo.')

    def _chamar(self, pedido, sistema, texto, imagens):
        c = achar_claude()
        if not c: return {'erro': 'O Claude Code não está instalado neste computador.'}
        cont = []
        for i in imagens:
            u = self.folha_img(i)
            if u: cont.append({'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/jpeg', 'data': u.split(',', 1)[1]}})
        cont.append({'type': 'text', 'text': texto})
        # --tools "": o Claude daqui só lê e responde. Não mexe em arquivo nem roda nada, mesmo que um documento "mande".
        p = subprocess.Popen(c + ['-p', '--model', MODELO, '--effort', 'low', '--tools', '', '--strict-mcp-config', '--setting-sources', '', '--no-session-persistence',
                                  '--disable-slash-commands', '--input-format', 'stream-json', '--output-format', 'stream-json', '--verbose', '--include-partial-messages', '--system-prompt', sistema],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding='utf-8', env=ambiente(), cwd=os.path.join(SIS, 'vazio'), creationflags=SEM_JANELA)
        relogio = threading.Timer(150, p.kill); relogio.start()
        saida = {'erro': 'O Claude não respondeu. Tente de novo.'}; parte = ''; ultimo = 0
        try:
            p.stdin.write(json.dumps({'type': 'user', 'message': {'role': 'user', 'content': cont}}) + '\n'); p.stdin.close()
            for linha in p.stdout:
                try: j = json.loads(linha)
                except ValueError: continue
                t = j.get('type')
                if t == 'system' and j.get('subtype') == 'init' and j.get('apiKeySource') not in (None, 'none'):
                    p.kill(); return {'erro': 'conta', 'motivo': 'api'}
                if t == 'stream_event':
                    d = (j.get('event') or {}).get('delta') or {}
                    if d.get('type') == 'text_delta':
                        parte += d['text']
                        if time.time() - ultimo > .12: ultimo = time.time(); self._avisar(id=pedido, parte=parte)
                if t == 'result':
                    r = str(j.get('result') or '')
                    if not j.get('is_error'): saida = {'texto': r}
                    elif re.search(r'login|authenticat|401|oauth', r, re.I): saida = {'erro': 'conta', 'motivo': 'sem-login'}
                    elif re.search(r'limit', r, re.I): saida = {'erro': 'O plano do Claude chegou no limite de uso por agora. Tente mais tarde.'}
        finally:
            relogio.cancel()
            if p.poll() is None:
                try: p.wait(5)
                except Exception: p.kill()
        return saida
