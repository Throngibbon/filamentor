# Filamentor-Waage M – schmale Bauform, Spule hochkant

Die Spule steht hochkant in der blauen Mulde. **Nur die Mulde wiegt**: Sie liegt über ein Distanzstück auf dem freien Ende der Wägezelle. Gehäuse und NFC-Arm stehen fest, rundum bleiben 3 mm Luft. Strom kommt über eine USB-C-Einbaubuchse in der Rückwand (wie beim ersten Gehäuse: Flansch 25 × 8,1 mm, 2 Schrauben im Abstand 17 mm, von innen eingesetzt). Eine Anschlagleiste an der Mulde hält die Spule vom Arm weg. Das 2,8″-Display sitzt vorne auf der Schräge im blauen Rahmen.

![Übersicht](vorschau_m/uebersicht.png)

Das Modell erzeugt `python3 model_m.py`, die Bilder `python3 vorschau_m.py`.

## Druckdateien

| Datei | Teil | Druckmaße (mm) | Druckrichtung |
|---|---|---|---|
| `3mf_m/Filamentor_M_Gehaeuse.3mf` | Gehäuse | 118 × 53 × **250 hoch** | **auf der Rückwand liegend**, ohne Stützen |
| `3mf_m/Filamentor_M_Bodenplatte.3mf` | Bodenplatte mit Zellensockel und Domen | 118 × 250 × 12 | flach, Senkungen unten |
| `3mf_m/Filamentor_M_Mulde.3mf` | Mulde + Schriftzug/Logo (zweite Farbe) | 92 × 127 × 43 | Boden unten |
| `3mf_m/Filamentor_M_Kleinteile.3mf` | NFC-Arm, Distanzstück, Display-Rahmen | – | Arm kopfüber, Rahmen mit der Sichtseite unten |

Das Gehäuse wird **auf der Rückwand liegend ohne Stützmaterial** gedruckt. Damit das klappt, sind die Schraubdome als Blöcke mit 45°-Anlauf an die Seitenwände gesetzt, hinter der Vorderwand sitzen 4 Rippen (die Vorderwand ist die letzte Schicht), und in der Mulden- und der Display-Öffnung stehen je 2 **Opferstege** – nach dem Druck mit dem Seitenschneider herausknipsen. Es braucht 250 mm Bauhöhe: passt auf X1C/P1S, X2D und K2 Plus, auf der K1 nur knapp. Vorschlag: PLA oder PETG, 3 Wände, 15 % Füllung. Mulde und Display-Rahmen in Makita-Blau, Schriftzug und Logo grau (mit AMS/CFS oder als Farbwechsel).

## Schrauben und Einsätze

| Anzahl | Teil | wofür |
|---|---|---|
| 8 | M3-Gewindeeinsatz (Loch Ø 4,0, Länge 5,7) | 6 im Gehäuse, 2 im Arm |
| 6 | M3 × 10 Zylinderkopf | Bodenplatte → Gehäuse, von unten versenkt |
| 2 | M3 × 8 | Arm von unten durch die Gehäuse-Oberseite |
| 2 | M5 × 12 | Bodenplatte → festes Ende der Wägezelle, von unten versenkt |
| 2 | M4 × 35 | Mulde → Distanzstück → freies Ende der Wägezelle, von oben versenkt |
| 4 | M3 × 8 selbstschneidend | ESP32-Adapter auf die Dome |
| 4 | M3 × 6 selbstschneidend | Display-Platine an die Dome des Rahmens (klemmt den Rahmen fest) |
| 2 | M2 × 6 selbstschneidend | HX711 (falls die Platine Löcher hat) |

Der PN532 braucht keine Schrauben: Er steckt senkrecht im Arm, steht auf zwei Füßchen und liegt an der dünnen Wand (1,2 mm) zur Spule.

## Zusammenbau

1. Gewindeeinsätze ins Gehäuse (6) und in den Arm (2) einschmelzen.
2. PN532 von unten in den Arm stecken, Kabel durch den Schlitz führen, Arm mit 2× M3 × 8 von innen festschrauben.
3. Display mit dem LCD nach oben von innen in die Schräge setzen, Rahmen von außen aufsetzen, 4× M3 × 6 von innen durch die Display-Platine in die Rahmen-Dome.
4. Wägezelle mit 2× M5 von unten auf den Sockel der Bodenplatte schrauben (festes Ende vorne, Pfeil nach unten).
5. ESP32-Adapter und HX711 auf die Dome, verdrahten. USB-C-Einbaubuchse von innen in die Tasche der Rückwand setzen, mit den 2 beiliegenden Schrauben von außen festschrauben, Kabel zum ESP32 stecken.
6. Gehäuse aufsetzen, 6× M3 × 10 von unten.
7. Distanzstück aufs freie Ende, Mulde drauf, 2× M4 × 35 von oben. Die Mulde darf nirgends anliegen.

## Maße, die du nachmessen solltest

Angenommen sind: Lochabstand ESP32-Adapter 74 × 59 (gemessen), Display-Platine 77 × 44 (gemessen), HX711 26 mm, Wägezelle M5 (fest) / M4 (frei) mit 15 mm Lochabstand. Abweichungen in `model_m.py` oben eintragen und neu erzeugen.

## NFC

Der Leser sitzt 25 mm über dem tiefsten Punkt der Mulde. Klebe den NFC-Aufkleber (NTAG215, Ø 25 mm) auf die Spulenseite **2,5 cm vom Rand** und lege die Spule mit dem Aufkleber nach unten zum Arm ein – das passt für jede Spulengröße.
