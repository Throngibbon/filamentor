import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model_m as m, geo, render as R
from PIL import Image, ImageDraw, ImageFont
GREY, BLUE, WHITE, DARK, SIL = '#5c5c5c', '#0a93a0', '#e6fbfc', '#02080e', '#c8ccd2'
mul, top = m.mulde(); txt, logo = m.mulde_akzent(top)
bp, gh, arm, dist, rah = m.bodenplatte(), m.gehaeuse(), m.arm(), m.distanzstueck(), m.rahmen()
cell = geo.box(m.CX - 6.35, m.CELL_Y0, m.CX + 6.35, m.CELL_Y0 + 80, m.CELL_Z0, m.CELL_Z1)
lcd = m.onslope(geo.box(m.LCD_U[0] + 0.5, m.LCD_V[0] + 0.5, m.LCD_U[1] - 0.5, m.LCD_V[1] - 0.5, -4.5, -0.3))
pcb = m.onslope(geo.box(m.DISP_C[0] - 43, m.DISP_C[1] - 25, m.DISP_C[0] + 43, m.DISP_C[1] + 25, -6.6, -5.0))
adp = geo.box(m.AD_C[0] - m.AD_S[0] / 2, m.AD_C[1] - m.AD_S[1] / 2, m.AD_C[0] + m.AD_S[0] / 2, m.AD_C[1] + m.AD_S[1] / 2, m.BP + 6, m.BP + 7.6)
esp = geo.box(m.AD_C[0] - 12, m.AD_C[1] - 14, m.AD_C[0] + 39, m.AD_C[1] + 14, m.BP + 7.6, m.BP + 16)
hx = geo.box(m.HX_C[0] - 10.5, m.HX_C[1] - 17, m.HX_C[0] + 10.5, m.HX_C[1] + 17, m.BP + 4, m.BP + 5.6)
pn = geo.box(m.ARM_X1 - m.ARM_WALL_NFC - 3.2, m.CYS - 21.35, m.ARM_X1 - m.ARM_WALL_NFC - 1.6, m.CYS + 21.35, m.NFC_Z - 20.2, m.NFC_Z + 20.2)
def xt(y, z, ro, ri, x0, x1): return m.swap(geo.tube(z, y, ro, ri, x0, x1, 96), 'x')
SZ = m.LOW + 100; SX0 = m.X0 + m.RIB_T
spool = [(M2 := m.M(xt(m.CYS, SZ, 100, 28, SX0, SX0 + 3.5), xt(m.CYS, SZ, 100, 28, SX0 + 64.5, SX0 + 68)), '#26282c'),
         (xt(m.CYS, SZ, 93, 42, SX0 + 3.5, SX0 + 64.5), '#e53935'), (xt(m.CYS, SZ, 42, 28, SX0 + 3.5, SX0 + 64.5), '#2a2c30')]
inside = [(cell, '#b9bec6'), (lcd, DARK), (pcb, '#b0182c'), (adp, '#1d6b3a'), (esp, '#1f2a36'), (hx, '#1d6b3a'), (pn, '#b0182c')]
ass = [(bp, GREY), (gh, GREY), (arm, GREY), (mul, BLUE), (txt, GREY), (logo, GREY), (dist, BLUE), (rah, BLUE)] + inside
R.render(ass + spool, '/tmp/v1.png', 20, 40, None, size=(1500, 1250), ss=2)
R.render(ass, '/tmp/v2.png', 30, -50, None, size=(1500, 1250), ss=2)
# Explosion
E = [(bp, GREY), (cell, '#b9bec6'), (adp, '#1d6b3a'), (esp, '#1f2a36'), (hx, '#1d6b3a'),
     (gh.moved(0, 0, 60), GREY), (arm.moved(0, 0, 120), GREY), (pn.moved(0, 0, 120), '#b0182c'),
     (dist.moved(0, 0, 30), BLUE), (mul.moved(0, 0, 150), BLUE), (txt.moved(0, 0, 150), GREY), (logo.moved(0, 0, 150), GREY),
     (rah.moved(0, 0, 60).moved(0, m.SNY * 40, m.SNZ * 40), BLUE), (lcd.moved(0, 0, 60), DARK), (pcb.moved(0, 0, 60), '#b0182c')]
R.render(E, '/tmp/v3.png', 24, 40, None, size=(1500, 1500), ss=2)
flip = lambda me: me.rotated_x(m.BP + m.PED_H, m.BL)
R.render([(flip(bp), GREY)], '/tmp/v4.png', 45, -55, None, size=(1500, 1100), ss=2)
a, b, c, d = [Image.open(f'/tmp/v{i}.png') for i in (1, 2, 3, 4)]
out = Image.new('RGB', (3000, 2900), (13, 14, 16)); D = ImageDraw.Draw(out)
out.paste(a, (0, 100)); out.paste(b, (1500, 100)); out.paste(c.resize((1500, 1500)), (0, 1380)); out.paste(d, (1500, 1580))
f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 46); g = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 32)
D.text((60, 30), 'Filamentor-Waage M – Druckdateien', font=f, fill=(0, 140, 149))
D.text((60, 1330), 'zusammengebaut', font=g, fill=(200, 200, 200)); D.text((1560, 1330), 'ohne Spule', font=g, fill=(200, 200, 200))
D.text((60, 2840), 'Explosion', font=g, fill=(200, 200, 200)); D.text((1560, 2700), 'Bodenplatte von unten (versenkte Schrauben)', font=g, fill=(200, 200, 200))
out.save(os.path.join(m.PRE, 'uebersicht.png'))
for i, n in ((1, 'mit_spule'), (2, 'ohne_spule'), (3, 'explosion'), (4, 'bodenplatte_unten')):
    Image.open(f'/tmp/v{i}.png').save(os.path.join(m.PRE, n + '.png'))
print('ok')
