# Gera o ícone do programa (.ico) com o símbolo da logo, sobre fundo azul-escuro
import re
from PIL import Image, ImageDraw
s = open('logo/logo-simbolo.svg', encoding='utf-8').read()
def polys(t): return [[tuple(float(v) for v in p.split()) for p in re.findall(r'[ML]\s*([\d.]+ [\d.]+)', m)] for m in re.findall(r' d="([^"]+)"', t)]
gold = polys(s.split('</g>')[0]); white = polys(s.split('</g>')[1])
N = 1024; img = Image.new('RGBA', (N, N), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
d.rounded_rectangle((0, 0, N-1, N-1), radius=200, fill=(14, 21, 34, 255), outline=(150, 115, 50, 255), width=18)
# símbolo: viewBox 0 8 400 318 -> cabe em 820 px
k = 800/400; ox = (N-400*k)/2; oy = (N-318*k)/2 - 8*k
# degradê dourado: desenha máscara e pinta com faixa vertical
mask = Image.new('L', (N, N), 0); dm = ImageDraw.Draw(mask)
for p in gold: dm.polygon([(ox+x*k, oy+y*k) for x, y in p], fill=255)
grad = Image.new('RGBA', (N, N))
for y in range(N):
    t = y/N; c = (int(0xD2+(0xAE-0xD2)*t), int(0xA4+(0x80-0xA4)*t), int(0x44+(0x28-0x44)*t), 255)
    ImageDraw.Draw(grad).line([(0, y), (N, y)], fill=c)
img.paste(grad, (0, 0), mask)
for p in white: d.polygon([(ox+x*k, oy+y*k) for x, y in p], fill=(255, 255, 255, 255))
img.save('programa/icone.png')
img.save('programa/icone.ico', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
print('ok')
