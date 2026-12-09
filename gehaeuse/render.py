"""Vorschaubilder der Waage – kleiner Z-Puffer-Renderer (numpy + Pillow)."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import geo, model as M

def hexrgb(h): return np.array([int(h[i:i+2],16) for i in (1,3,5)],float)/255

def assembled(explode=0.0):
    lid, inl = M.deckel_parts()
    lid = lid.rotated_x(M.LID, M.D).moved(0,0,M.H+explode); inl = inl.rotated_x(M.LID, M.D).moved(0,0,M.H+explode+0.04)
    disc, mark = M.teller_parts()
    disc = disc.rotated_x(M.DISC_T).moved(M.PC[0],M.PC[1],M.DISC_BOTTOM+2.4*explode)
    mark = mark.rotated_x(M.DISC_T).moved(M.PC[0],M.PC[1],M.DISC_BOTTOM+2.4*explode+0.04)
    col,_ = M.saeule(); col = col.moved(M.CC[0],M.CC[1],M.CELL_TOP+1.5*explode)
    cell = geo.box(M.CELL_FIXED_END,M.PC[1]-M.CELL_W/2,M.CELL_FREE_END,M.PC[1]+M.CELL_W/2,M.CELL_BOTTOM,M.CELL_TOP)
    gx0=M.DISP_C[0]+M.VIEW_DX-M.VIEW_W/2; gy0=M.DISP_C[1]-M.VIEW_H/2
    glass = geo.box(gx0,gy0,gx0+M.VIEW_W,gy0+M.VIEW_H,M.H+explode-0.2,M.H+explode+0.6)
    # Bildschirminhalt angedeutet: große Zahl als Balken
    ui = [geo.box(gx0+5,gy0+M.VIEW_H-16,gx0+40,gy0+M.VIEW_H-6,M.H+explode+0.62,M.H+explode+0.66),
          geo.box(gx0+5,gy0+6,gx0+14,gy0+15,M.H+explode+0.62,M.H+explode+0.66)]
    bx,by=M.PN532[0]/2,M.PN532[1]/2; ex,ey=M.NFC_C
    pn=geo.box(ex-bx,ey-by,ex+bx,ey+by,M.H-1.6+0.55*explode,M.H+0.55*explode)
    extra=[(pn,'#b0182c')] if explode else []
    return extra+[(M.unterteil(),'#2b2d32'),(lid,'#1f2125'),(inl,'#ff4d1a'),(disc,'#e9e5dc'),(mark,'#ff4d1a'),
            (col,'#3a3d44'),(cell,'#b9bec6'),(glass,'#101c2c')]+[(u,'#ede9e1') for u in ui[:1]]+[(ui[1],'#ff4d1a')]

def render(parts, path, elev=30, azim=-60, title=None, size=(1600,1100), ss=2):
    Wp,Hp = size[0]*ss, size[1]*ss
    a,e = np.radians(azim), np.radians(elev)
    Rz = np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]])
    Rx = np.array([[1,0,0],[0,np.cos(e-np.pi/2),-np.sin(e-np.pi/2)],[0,np.sin(e-np.pi/2),np.cos(e-np.pi/2)]])
    Rm = Rx@Rz
    light = np.array([-0.35,-0.5,0.85]); light/=np.linalg.norm(light)
    allV = np.vstack([np.array(m.v) for m,_ in parts]); c = (allV.min(0)+allV.max(0))/2
    P = (allV-c)@Rm.T; span = max(np.ptp(P[:,0])/Wp, np.ptp(P[:,1])/Hp)*1.18
    img = np.zeros((Hp,Wp,3)); img[:] = hexrgb('#0d0e10'); zb = np.full((Hp,Wp), -1e9)
    for mesh,col in parts:
        V=np.array(mesh.v,float); T=np.array(mesh.t)
        tri=V[T]; n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]); ln=np.linalg.norm(n,axis=1); ok=ln>1e-9
        T,n=T[ok],n[ok]/ln[ok,None]
        shade=0.35+0.65*np.clip(n@light,0,1)+0.12*np.clip(n[:,2],0,1)
        base=hexrgb(col)
        S=(V-c)@Rm.T; sx=S[:,0]/span+Wp/2; sy=Hp/2-S[:,1]/span; sz=S[:,2]
        for k,(i0,i1,i2) in enumerate(T):
            x=np.array([sx[i0],sx[i1],sx[i2]]); y=np.array([sy[i0],sy[i1],sy[i2]]); z=np.array([sz[i0],sz[i1],sz[i2]])
            x0,x1=int(max(0,np.floor(x.min()))),int(min(Wp-1,np.ceil(x.max()))); y0,y1=int(max(0,np.floor(y.min()))),int(min(Hp-1,np.ceil(y.max())))
            if x1<x0 or y1<y0: continue
            den=(y[1]-y[2])*(x[0]-x[2])+(x[2]-x[1])*(y[0]-y[2])
            if abs(den)<1e-12: continue
            gx,gy=np.meshgrid(np.arange(x0,x1+1)+0.5,np.arange(y0,y1+1)+0.5)
            w0=((y[1]-y[2])*(gx-x[2])+(x[2]-x[1])*(gy-y[2]))/den; w1=((y[2]-y[0])*(gx-x[2])+(x[0]-x[2])*(gy-y[2]))/den; w2=1-w0-w1
            inside=(w0>=-1e-6)&(w1>=-1e-6)&(w2>=-1e-6)
            if not inside.any(): continue
            zz=w0*z[0]+w1*z[1]+w2*z[2]
            sub=zb[y0:y1+1,x0:x1+1]; upd=inside&(zz>sub)
            sub[upd]=zz[upd]; img[y0:y1+1,x0:x1+1][upd]=np.clip(base*shade[k],0,1)
    im=Image.fromarray((img*255).astype(np.uint8)).resize(size,Image.LANCZOS)
    if title:
        d=ImageDraw.Draw(im)
        try: f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',38)
        except OSError: f=ImageFont.load_default()
        d.text((48,36),title,fill=(237,233,225),font=f)
    im.save(path)

if __name__=='__main__':
    os.makedirs('vorschau',exist_ok=True)
    render(assembled(),'vorschau/waage.png',32,-58,'FILAMENTOR · Waage')
    render(assembled(55),'vorschau/explosion.png',24,-52,'Aufbau')
    z=M.DISC_BOTTOM+M.DISC_T
    spool=[(geo.tube(M.PC[0],M.PC[1],100,27,z,z+4,120),'#3c9be0'),(geo.tube(M.PC[0],M.PC[1],100,27,z+66,z+70,120),'#3c9be0'),
           (geo.tube(M.PC[0],M.PC[1],88,50,z+4,z+66,120),'#2f7fc0'),(geo.tube(M.PC[0],M.PC[1],50,27,z+4,z+66,64),'#1d5f99')]
    render(assembled()+spool,'vorschau/mit_spule.png',30,-62,'Mit 1-kg-Spule')
print('ok')
