"""Vorschau der TFT-Anzeige (320x240) – nachgebaut mit Pillow, 3-fach vergrößert."""
import math
from PIL import Image, ImageDraw, ImageFont
S=3
BG,INK,MUTE,ACC,OK,TRACK,LINE=(13,14,16),(237,233,225),(167,171,179),(255,77,26),(61,220,132),(36,38,43),(38,41,46)
B='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'; R='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
f=lambda p,s: ImageFont.truetype(p,s*S)
def ring(d,cx,cy,ro,ri,pct,col):
    for a in range(0,360,3):
        c=col if a<pct*3.6 else TRACK
        a0,a1=math.radians(a-90),math.radians(a+3-90)
        pts=[(cx+ro*math.cos(a0),cy+ro*math.sin(a0)),(cx+ro*math.cos(a1),cy+ro*math.sin(a1)),(cx+ri*math.cos(a1),cy+ri*math.sin(a1)),(cx+ri*math.cos(a0),cy+ri*math.sin(a0))]
        d.polygon([(x*S,y*S) for x,y in pts],fill=c)
im=Image.new('RGB',(320*S,240*S),BG); d=ImageDraw.Draw(im)
d.text((10*S,7*S),'FILAMENTOR',font=f(B,16),fill=INK)
d.ellipse(((248-4)*S,(16-4)*S,(248+4)*S,(16+4)*S),fill=OK); d.text((258*S,8*S),'online',font=f(R,12),fill=MUTE)
d.line((0,32*S,320*S,32*S),fill=LINE,width=S)
d.ellipse(((16-6)*S,(70-6)*S,(16+6)*S,(70+6)*S),fill=OK)
w='812,4'; fw=f(B,44); bw=d.textlength(w,font=fw); d.text(((270)*S-bw,40*S),w,font=fw,fill=INK); d.text((280*S,52*S),'g',font=f(B,26),fill=MUTE)
d.line((10*S,106*S,310*S,106*S),fill=LINE,width=S)
ring(d,58,160,42,28,56,(242,242,236)); d.ellipse(((58-6)*S,(160-6)*S,(58+6)*S,(160+6)*S),fill=ACC)
d.text((116*S,118*S),'Bambu Lab',font=f(R,12),fill=MUTE); d.text((116*S,138*S),'PLA Jade White',font=f(B,16),fill=INK)
d.text((116*S,172*S),'562 g',font=f(B,24),fill=ACC); d.text((222*S,182*S),'gebucht',font=f(R,12),fill=ACC)
d.text((10*S,220*S),'Bambu Lab Jade White: 562 g gebucht (-12 g)',font=f(R,11),fill=ACC)
frame=Image.new('RGB',(im.width+60,im.height+60),(24,26,30)); frame.paste(im,(30,30)); frame.save('vorschau/display.png'); print('ok')
