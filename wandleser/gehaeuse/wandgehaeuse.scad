// NFC-Filamentstation – Wandgehäuse (parametrisch)
// Display: Waveshare 4.3inch DSI LCD (106 x 68 mm, 800 x 480), quer eingebaut
// Rechner: Raspberry Pi 5 (oder 4B), Lochbild 58 x 49 mm, M2.5; mit Active Cooler
// NFC:     PN532-Modul (Elechouse V3, ca. 42,7 x 40,4 mm) unter dem Display
//
// Teile:   part = "shell"  Frontschale (mit der Front nach unten drucken)
//          part = "inlay"  Einleger Akzentfarbe: Displayrahmen mit Schriftzug + NFC-Symbol,
//                          bündig 1 mm in der Front (im Slicer Teal zuweisen)
//          part = "back"   Rückwand / Wandplatte (flach drucken)
//          part = "all"    Explosionsansicht
// Vor dem Druck MESSEN: disp_t (Displaydicke), nfc_w/nfc_h, Displayfenster-Versatz.

part = "all";

/* ---------- Maße der Bauteile ---------- */
disp_w = 106.0;   disp_h = 68.0;    disp_t = 14.05;  // Display außen (Berrybase), Dicke laut Waveshare-FAQ
act_w  = 95;      act_h  = 54;                        // sichtbare Fläche (angenommen, nachmessen!)
win_dx = 0;       win_dy = 4;                         // Bildfläche sitzt 4 mm über der Displaymitte (gemessen am Wandleser)
nfc_w  = 42.7;    nfc_h  = 40.4;    nfc_t = 1.6;      // PN532-Platine
pi_l   = 85;      pi_w   = 56;                        // Pi 5 / Pi 4B
pi_quer = true;   // Pi quer einbauen (für Display im Querformat)

/* ---------- Gehäuse ---------- */
wall  = 2.4;      // Seitenwand
front = 2.0;      // Frontplatte (max. 2-3 mm vor der NFC-Antenne!)
back  = 3.0;      // Rückwand
D     = 44;       // Gesamttiefe (Display 14 mm + Pi 5 mit Buchsen)
clr   = 0.3;      // Spiel für Passungen
corner_r = 4;     // Eckenradius (von vorn gesehen)
front_r  = 0;     // Rundung der vorderen Kante (0 = scharfkantig)
inlay_t  = 1.0;   // Tiefe der farbigen Einleger in der Front (wie Waagen-Deckel)
logo     = "FILAMENTOR";        // Schriftzug unter dem Display ("" = ohne)
logo_font= "Orbitron:style=Bold";
logo_w   = 50;    // Breite des Schriftzugs in mm
logo_h   = 12;    // zusätzlicher Steg unter dem Display für den Schriftzug
top_m = 12;  gap_m = 8;  bot_m = 6;   // Abstände innen

pocket_w = disp_w + 2*clr;  pocket_h = disp_h + 2*clr;
iW = pocket_w + 10;                               // Innenbreite
nfc_zone = nfc_h + 2*clr + 4;
iH = bot_m + nfc_zone + gap_m + pocket_h + top_m;  // Innenhöhe
W = iW + 2*wall;  H = iH + 2*wall;
cx = iW/2;
d_y0 = bot_m + nfc_zone + gap_m;                   // Unterkante Display (innen)
d_cy = d_y0 + pocket_h/2;
n_cy = bot_m + nfc_zone/2;
boss_r = 4;  boss_off = 4.5;                       // Schraubdome Ecken (M3)
$fn = 48;

module rrect(w,h,r){ offset(r) offset(-r) square([w,h]); }

/* ---------- NFC-Symbol (Gravur) ---------- */
module nfc_symbol(s=1){ translate([-5*s,0]) nfc_symbol0(s); }
module nfc_symbol0(s=1){
  scale(s) for(i=[0:2]) difference(){
    circle(r=5+i*4.5); circle(r=3.4+i*4.5);
    translate([-30,-30]) square([30,60]);
    rotate(40)  translate([0,0]) square([30,30]);
    rotate(-130) square([30,30]);
  }
  scale(s) translate([-2.2,0]) circle(r=2.2);
}

/* ---------- Außenkörper mit optional gerundeter Frontkante ---------- */
module body(){
  if(front_r<=0) linear_extrude(D - back) rrect(W,H,corner_r);
  else hull(){
    for(a=[0:15:90]) translate([0,0,front_r*(1-sin(a))]) linear_extrude(0.01)
      translate([front_r*(1-cos(a)),front_r*(1-cos(a))]) rrect(W-2*front_r*(1-cos(a)),H-2*front_r*(1-cos(a)),max(0.5,corner_r-front_r*(1-cos(a))));
    translate([0,0,front_r]) linear_extrude(D-back-front_r) rrect(W,H,corner_r);
  }
}
/* ---------- Einleger Akzentfarbe ---------- */
// Einleger (2D, Blick von hinten, daher gespiegelt): Rahmen mit Steg für den Schriftzug,
// die Buchstaben bleiben ausgespart und zeigen das Gehäuse-Grau; dazu das NFC-Symbol.
module frame2d(){
  fw = act_w+1.5+2*6;  fh = act_h+1.5+2*6;  lh = logo=="" ? 0 : logo_h;
  difference(){
    offset(r=2) translate([-fw/2, -fh/2-lh]) square([fw, fh+lh]);
    square([act_w+1.5, act_h+1.5],center=true);                       // Displayfenster
    if(logo!="") translate([0, -fh/2-lh/2+1])
      resize([logo_w,0],auto=true) text(logo, font=logo_font, size=6, halign="center", valign="center");
  }
}
module inlay2d(){
  translate([wall+cx+win_dx, wall+d_cy+win_dy]) mirror([1,0,0]) frame2d();
  translate([wall+cx, wall+n_cy]) mirror([1,0,0]) nfc_symbol(1.05);
}
module inlay(){ linear_extrude(inlay_t) inlay2d(); }

/* ---------- Frontschale ---------- */
module shell(){
  difference(){
    union(){
      difference(){
        body();
        translate([wall,wall,front]) linear_extrude(D) rrect(iW,iH,max(0.5,corner_r-wall));   // Innenraum folgt den Ecken
      }
      // Schraubdome in den Ecken
      for(p=[[boss_off,boss_off],[iW-boss_off,boss_off],[boss_off,iH-boss_off],[iW-boss_off,iH-boss_off]])
        translate([wall+p[0],wall+p[1],0]) cylinder(r=boss_r,h=D-back);
      // Rahmen für die NFC-Platine
      translate([wall+cx,wall+n_cy,front]) linear_extrude(3) difference(){
        square([nfc_w+2*clr+3, nfc_h+2*clr+3],center=true);
        square([nfc_w+2*clr, nfc_h+2*clr],center=true);
        translate([0,nfc_h/2]) square([24,10],center=true);   // Durchlass Steckerleiste
      }
      // seitliche Führung für das Display
      translate([wall+cx,wall+d_cy,front]) linear_extrude(disp_t*0.6) difference(){
        square([pocket_w+3, pocket_h+3],center=true);
        square([pocket_w, pocket_h],center=true);
      }
    }
    // Displayfenster mit Fase
    translate([wall+cx+win_dx, wall+d_cy+win_dy, -0.01])
      hull(){
        linear_extrude(0.01) square([act_w+1.5, act_h+1.5],center=true);
        translate([0,0,front+0.02]) linear_extrude(0.01) square([act_w+1.5+2*front, act_h+1.5+2*front],center=true);
      }
    // Schraublöcher M3 (selbstschneidend)
    for(p=[[boss_off,boss_off],[iW-boss_off,boss_off],[boss_off,iH-boss_off],[iW-boss_off,iH-boss_off]])
      translate([wall+p[0],wall+p[1],front+1]) cylinder(d=2.6,h=D);
    // Aussparung für den bündigen Einleger (Rahmen, Schriftzug, NFC-Symbol)
    translate([0,0,-0.01]) linear_extrude(inlay_t+0.01) inlay2d();
    // Lüftungsschlitze seitlich (oben = warme Luft raus, unten = rein)
    for(side=[0,1], y=[for(i=[0:5]) i*6])
      for(z0=[0]) {
        translate([side?W-wall-1:-1, wall+iH-30+y, D*0.35]) cube([wall+2,2.5,D*0.35]);
        translate([side?W-wall-1:-1, wall+d_y0+4+y, D*0.35]) cube([wall+2,2.5,D*0.35]);
      }
    // Kabelausgang unten (zur Rückwand hin offen)
    translate([wall+cx-7, -1, D-back-9]) cube([14, wall+2, 10]);
  }
}

/* ---------- Rückwand / Wandplatte ---------- */
pi_cy = d_cy;
px = pi_quer ? 29 : 24.5;  py = pi_quer ? 24.5 : 29;     // halbes Lochbild 58 x 49
module keyhole(){
  translate([0,0,-1]){ cylinder(d=9,h=back+2); translate([-2.25,0,0]) cube([4.5,10,back+2]); }
}
module backplate(){
  bw = W;  bh = H;
  post_len = (D - back) - (front + disp_t) - 0.3;     // drückt Display gegen Front
  npost    = (D - back) - (front + nfc_t) - 0.3;      // drückt NFC-Platine gegen Front
  difference(){
    union(){
      linear_extrude(back) rrect(bw,bh,corner_r);
      // Pi-Abstandshalter (Lochbild 49 x 58)
      for(dx=[-px,px], dy=[-py,py])
        translate([cx+wall+dx, pi_cy+wall+dy, back]) cylinder(d=6,h=5);
      // Druckstifte an den Displayecken
      for(dx=[-(pocket_w/2-2), pocket_w/2-2], dy=[-(pocket_h/2-3), pocket_h/2-3])
        translate([cx+wall+dx, d_cy+wall+dy, back]) cylinder(d=5,h=post_len);
      // Druckstifte NFC-Platine
      for(dx=[-(nfc_w/2-3), nfc_w/2-3])
        translate([cx+wall+dx, n_cy+wall-nfc_h/2+4, back]) cylinder(d=4,h=npost);
    }
    // Pi-Schraublöcher M2.5
    for(dx=[-px,px], dy=[-py,py]) translate([cx+wall+dx, pi_cy+wall+dy, -1]) cylinder(d=2.2,h=20);
    // Schraublöcher M3 mit Senkung (Wandseite)
    for(p=[[boss_off,boss_off],[iW-boss_off,boss_off],[boss_off,iH-boss_off],[iW-boss_off,iH-boss_off]])
      translate([p[0]+wall,p[1]+wall,-0.01]){ cylinder(d=3.4,h=back+1); cylinder(d1=6.5,d2=3.4,h=1.8); }
    // Schlüssellöcher für 2 Wandschrauben (4 mm, Kopf bis 8,5 mm), Abstand siehe Konsole
    translate([cx+wall, bh-14, 0]) keyhole();
    translate([cx+wall, 18, 0]) keyhole();
    // Kabeldurchlass für Unterputz-Kabel
    translate([cx+wall, (n_cy+d_y0)/2+4, -1]) hull(){ cylinder(d=10,h=back+2); translate([0,8,0]) cylinder(d=10,h=back+2); }
    // Lüftung hinter dem Pi
    for(i=[-3:3]) if(pi_quer) translate([cx+wall-30, pi_cy+wall+i*6-1.25, -1]) cube([60,2.5,back+2]);
                  else translate([cx+wall+i*6-1.25, pi_cy+wall-30, -1]) cube([2.5,60,back+2]);
  }
}

echo(str("Außenmaß B x H x T = ", W, " x ", H, " x ", D, " mm"));
echo(str("Abstand Wandschrauben = ", (H-14) - 18, " mm"));

if(part=="shell") shell();
else if(part=="inlay") inlay();
else if(part=="back") backplate();
else if(part=="preview"){                         // nur Ansicht: zusammengebaut mit Display und NFC
  color("#8a8f96") shell();
  color("#111418") translate([wall+cx-disp_w/2, wall+d_cy-disp_h/2, front]) cube([disp_w,disp_h,disp_t]);
  color("#0d2a33") translate([wall+cx+win_dx-act_w/2, wall+d_cy+win_dy-act_h/2, front-0.4]) cube([act_w,act_h,0.5]);
  color("#1f5fbf") translate([wall+cx-nfc_w/2, wall+n_cy-nfc_h/2, front]) cube([nfc_w,nfc_h,nfc_t]);
  color("#008c95") inlay();
  color("#008c95") translate([0,0,D]) mirror([0,0,1]) backplate();
}
else if(part=="open"){                            // Ansicht: Rückwand abgenommen
  color("#8a8f96") shell();
  color("#111418") translate([wall+cx-disp_w/2, wall+d_cy-disp_h/2, front]) cube([disp_w,disp_h,disp_t]);
  color("#1f5fbf") translate([wall+cx-nfc_w/2, wall+n_cy-nfc_h/2, front]) cube([nfc_w,nfc_h,nfc_t]);
  color("#008c95") translate([0,0,D+45]) mirror([0,0,1]) backplate();
  color("#2e7d32") translate([wall+cx-(pi_quer?pi_l:pi_w)/2, wall+d_cy-(pi_quer?pi_w:pi_l)/2, D+45-back-5-1.6]) cube([pi_quer?pi_l:pi_w, pi_quer?pi_w:pi_l, 1.6]);
}
else {
  color("#8a8f96") shell();
  color("#008c95") translate([0, 0, D+30]) mirror([0,0,1]) backplate();
}
