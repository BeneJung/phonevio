# Plan: Our VIO mit eigenen Bausteinen besser als ORB-SLAM3

Geschrieben am 9. Dez. 2026. Nur ein Plan, noch nichts gebaut. Beginn nach der Abgabe
(Ziel 23. Dez., Frist 4. Jan. 2027, Prüfung 7. Jan.), also realistisch ab dem 8. Jan. 2027.

Grundlage: `ORBSLAM3_GAPS.md` (29 Punkte, Stand der Gegenüberstellung vom 9. Dez.),
`OWN_VIO.md` ("Our own method against real ground truth", "Test set", "How the code does it")
und `OPEN_ITEMS.md`. `ORBSLAM3_GAPS.md` bleibt vorerst unverändert; sein Abschnitt "How: wrap
first, port what wins" und die "Rules for code taken from ORB-SLAM3" passen nicht mehr zu
diesem Plan und werden später angepasst.

## 1. Ziel und was "besser" heisst

Our VIO bekommt die Fähigkeiten, die ORB-SLAM3 hat und Our VIO fehlen, als **eigene
Implementierungen** aus den Papern und in Our VIOs eigener Architektur (KLT-Tracker, Gyro-
Vorhersage, Rolling Shutter, Kameraverzögerung, `WholeFit` bleiben). Jeder Baustein wird
direkt gegen ORB-SLAM3 gemessen. Ziel ist, ORB-SLAM3 zu schlagen.

"Besser" ist pro Datensatz festgelegt, bevor gebaut wird, damit hinterher niemand das
Kriterium passend wählt:

| Datensatz | Gewonnen, wenn | Realistisch? |
|---|---|---|
| Eigene Handy-Aufnahmen | mehr verfolgte Frames, weniger Karten pro Aufnahme, kleinerer Start-Ende-Fehler, auf mindestens 3 von 4 Kennzahlen | ja: hier ist ORB-SLAM3 schwach (z. B. keine Karte auf `9559250e9a`), und Our VIO hat Selbstkalibrierung von Verzögerung, Rolling Shutter und Linse |
| TUM-VI room1–6 | ATE (SE3, Median über 5 Seeds) gleich oder kleiner, bei 100 % der Frames | mittel: heute 7,33 gegen 3,85 cm, fast alles Massstab (4,4 % zu kurz) |
| EuRoC (alle 11) | ATE im Live-Betrieb höchstens so gross wie ORB-SLAM3s, über alle Frames; im vollen Durchlauf kleiner | schwer im Live-Betrieb (heute 37,4 / 20,4 gegen 7,1 / 3,5 cm), im vollen Durchlauf schon fast erreicht (8,5 / 3,9 gegen 7,1 / 3,5) |

Zusätzlich auf allen: Streuung über Seeds, Laufzeit pro Frame und Speicher auf dem Handy.
Ein Sieg, der den Rechenaufwand verdreifacht, zählt nur halb.

## 2. Regeln für die eigene Implementierung (GPL-frei)

Der Stand des Nutzers (9. Dez.): Den ORB-SLAM3-Code zu kennen ist kein Problem. Verboten
ist, Code oder seine Struktur zu übernehmen oder zu übersetzen. Our VIO bleibt frei von GPL,
damit es unabhängig vom Port in den App Store kann.

1. **Quelle ist das Paper, nicht der Code.** Pro Baustein zuerst eine kurze Spezifikation in
   eigenen Worten (Ein- und Ausgaben, Gleichungen, Paper mit Abschnitt), dann der Code
   gegen diese Spezifikation. Paper-Liste je Baustein in Abschnitt 4.
2. **Nichts nebeneinander übersetzen.** Beim Schreiben ist `PhoneVIO/OrbSlamSwift/` und die
   C++-Quelle nicht offen. Verglichen wird ORB-SLAM3 nur über sein Verhalten im Benchmark
   (Trajektorie, Zahlen, Zeiten), nicht Zeile für Zeile.
3. **Eigene Struktur.** Our VIOs Datenmodell (Tracks, Fenster, Segmente) wird erweitert,
   nicht durch ORB-SLAM3s Klassen (`KeyFrame`, `MapPoint`, `Atlas`, `KeyFrameDatabase`) mit
   gleichen Feldern und Methoden ersetzt. Namen nach Our VIOs Konventionen.
4. **Keine GPL-Artefakte.** Das ORB-Vokabular `ORBvoc` stammt aus ORB-SLAM und wird nicht
   benutzt; Our VIO trainiert ein eigenes (Baustein 5). Das Bitmuster des BRIEF-Deskriptors
   aus OpenCV (BSD/Apache) ist erlaubt mit Herkunftsvermerk, besser ein eigenes, gelerntes
   Muster. Einstellwerte (Schwellen, Fenstergrössen) sind kein Code, werden aber auf eigenen
   Daten neu gewählt, nicht abgeschrieben.
5. **Nachweis.** Jede neue Datei nennt im Kopf die Paper, nach denen sie geschrieben ist.
   Jeder Baustein bekommt einen Eintrag in `OWN_VIO.md` mit Spezifikation, Messung und
   Entscheid, so dass die unabhängige Herkunft später belegbar ist.
6. Wie bisher: jeder Baustein hinter einem Schalter, aus, bis er gemessen ist; an ist er,
   wenn er auf dem ganzen Testsatz hilft oder neutral ist und auf den Handy-Aufnahmen hilft.

## 3. Schritt 0: Benchmark zuerst (5–7 Tage)

Bevor ein Baustein gebaut wird, steht der Vergleich, damit jeder Schritt sofort messbar ist.

**Drei Verfahren, gleiche Eingaben:**

| Verfahren | Wie | Wozu |
|---|---|---|
| Our VIO, Live-Kette | `scripts/live_check`, kausal, ohne Nachbearbeitung | fairer Vergleich mit ORB-SLAM3, das auch kausal läuft |
| Our VIO, voller Durchlauf | `RecordingPass` mit Loop Closing und `WholeFit` | was die App nach der Aufnahme zeigt |
| ORB-SLAM3 (unser 1:1-Swift-Port) | `final_check` der App, mono-inertial | der Vergleich, auf dem Mac und auf dem Handy |
| ORB-SLAM3 C++ upstream `4452a3c` | `code/docker/orbslam3`, mono-inertial | Kontrolle, dass der Port nichts verschenkt; Streuung durch Threads |

Live gegen ORB-SLAM3 ist der Hauptvergleich. Der volle Durchlauf wird getrennt berichtet,
da er nicht kausal ist (ORB-SLAM3 macht nach einem Loop zwar ein globales BA, aber keinen
Fit über die ganze Aufnahme).

**Datensätze:**

- **EuRoC**, alle 11 Sequenzen (heute nur MH_01, V1_01). `eval/ground_truth/make_export.py`
  und `make_recording.py` gibt es schon.
- **TUM-VI** room1–6 (512 px, Motion Capture über die ganze Länge). Fisheye ist im
  Durchlauf schon drin, die Live-Prüfung braucht es noch. Die Korridor- und
  Aussensequenzen haben Ground Truth nur an Start und Ende; später als Start-Ende-Fehler.
- **Eigene Handy-Aufnahmen**: die 8 des Testsatzes (`code/runs` fehlt seit vor dem 7. Dez.,
  aus den Rohaufnahmen neu erzeugen) und die Rundgänge der Teammitglieder mit markiertem
  Start- und Endpunkt (`OPEN_ITEMS.md`, Punkt 2). Dazu gezielt schwere Fälle: schnelle
  Drehungen über 100 °/s, Dämmerlicht, lange Gänge (über 5 min), ein Raum mehrmals
  durchlaufen (für Relokalisierung und Loops).
- ADVIO-15 nur zur Information (Ground Truth 63–92 cm von ARKit entfernt).

**Kennzahlen pro Lauf:** ATE-RMSE nach SE3-Ausrichtung (Hauptzahl, wie ORB-SLAM3s eigene
Auswertung), Sim3-ATE und Massstab, Drift als relativer Fehler über 10-s- und 30-s-Fenster,
Anteil verfolgter Frames, Anzahl Karten, Start-Ende-Fehler, Laufzeit pro Frame (Median, p95)
und Spitzenspeicher, auf dem Mac und auf einem iPhone. Jeweils 5 Seeds, Median, Bereich,
Standardabweichung (`score.py` kann das schon für EuRoC).

**Was gebaut wird:** ein Befehl `phonevio bench <satz>` (oder ein Skript in `eval/bench/`),
der alle Datensätze in einheitliche Exporte bringt, die vier Verfahren laufen lässt und
eine Tabelle schreibt: eine Zeile pro Sequenz, je Verfahren Median und Bereich, Gewinner
fett. Dazu ein **Regressionstor**: ein Baustein darf auf keiner Sequenz ausserhalb der
Seed-Streuung schlechter werden, ohne dass es in der Tabelle rot erscheint. Der schnelle
Satz (MH_01, V1_01, room1, 3 Handy-Aufnahmen, 5 Seeds) läuft nach jeder Änderung, der
volle Satz vor jedem Entscheid.

**Ausgangslage festhalten**, bevor gebaut wird: die heutigen Zahlen aller Verfahren auf dem
vollen Satz, als `eval/bench/baseline_2027-01.md`.

## 4. Bausteine in Reihenfolge

Reihenfolge nach dem, was am meisten kostet. Auf EuRoC ist es gemessen die Drift (10-s-
Fenster 4,3 / 3,3 cm, also lokal so gut wie ORB-SLAM3; das Ganze 37,4 / 20,4 cm), und die
Ursache ist, dass der Tracker einen verlorenen Punkt nie wiederfindet. Auf den Handys sind
es die Kartenverluste. Deshalb zuerst Deskriptoren und Tracking gegen die lokale Karte, dann
Relokalisierung und Loops. Das weicht von der Reihenfolge in `ORBSLAM3_GAPS.md` ab
(Relokalisierung vor lokaler Karte), weil die Messung vom 4. Dez. die Drift als
Hauptursache zeigt.

Aufwand in Personentagen konzentrierter Arbeit mit Claude, inklusive Messung; Zeilen sind
Swift und grob. Unsicherheit etwa ±50 %.

| # | Baustein | Gaps | Aufwand | Swift-Zeilen | Messziel |
|---|---|---|---|---|---|
| 0 | Benchmark und Ausgangslage | – | 5–7 T | 600 (Python, Skripte) | Tabelle aller Verfahren auf allen Sätzen |
| 1 | Deskriptoren auf Keyframes und Kartenpunkten | 1, 17 | 6–8 T | 900 | neutral bei Schalter aus, < 3 ms pro Keyframe auf dem Handy |
| 2 | Kovisibilität und Tracking gegen die lokale Karte | 12, 2, 13 | 15–20 T | 2.000 | Live-Drift halbiert: MH_01 unter 18 cm, V1_01 unter 10 cm |
| 3 | Kartenpflege: Fusion, Aussortieren, lokales BA über kovisible Keyframes | 14, 15, 16 | 8–10 T | 1.000 | weitere 20–30 % ATE, Speicher bei langen Aufnahmen konstant |
| 4 | IMU eng gekoppelt: Vorintegration, Posen- und lokales inertiales BA, IMU-Initialisierung | 6, 7, 8, 10 (9, 11) | 15–20 T | 2.000 | Massstabsfehler auf TUM-VI unter 1 %, Live auf EuRoC so gut wie ORB-SLAM3 |
| 5 | Eigenes Vokabular, Keyframe-Datenbank, Relokalisierung | 18, 3, 4 | 10–12 T | 1.300 | Karten pro Handy-Aufnahme von 6–27 auf höchstens 3 |
| 6 | Loop-Erkennung, Sim3, Posengraph mit 4 Freiheitsgraden, globales BA | 19, 20, 21, 22 | 10–14 T | 1.500 | voller Durchlauf unter ORB-SLAM3 auf EuRoC und TUM-VI; ersetzt `LoopClosing.swift` |
| 7 | Mehrere Karten und Zusammenführen | 23, 24 | 10–12 T | 1.300 | 100 % der Frames in einer Karte, wo der Ort wiedergesehen wird |
| | **Summe Kern** | | **79–103 T** | **~10.600** | |

Danach, je nach Ergebnis: LiDAR-Tiefe als Messung (25, 8–10 T), Karte speichern und laden,
Lokalisierung gegen sie (27, 6–8 T), mehrere Aufnahmen in einer Karte (26, 5 T), Stereo mit
zwei Rückkameras (28) und Ultraweitwinkel (29, Fisheye-Modell ist schon da). Punkt 5
(Initialisierung mit Homographie oder Fundamentalmatrix) nur vergleichen, nicht bauen.

Für eine Person Vollzeit sind das 4–5 Monate; mit dem Team parallel (ab Baustein 4 lassen
sich 4, 5 und das Benchmark-Wachstum trennen) etwa 2–3 Monate.

### Baustein 1: Deskriptoren (6–8 T)

- **Was:** An jedem Keyframe ein binärer Deskriptor (rBRIEF, 256 Bit, orientiert) an den
  KLT-Punkten und an zusätzlichen FAST-Ecken, über eine Bildpyramide (z. B. 8 Stufen, Faktor
  1,2), gleichmässig verteilt (Rasterzellen statt Octree). Der KLT-Tracker bleibt für Frame
  zu Frame; Deskriptoren nur an Keyframes, damit die 7 ms pro Frame bleiben.
- **Pro Kartenpunkt:** ein repräsentativer Deskriptor (der mit dem kleinsten mittleren
  Hamming-Abstand zu den anderen), mittlere Blickrichtung, Tiefenbereich für die erwartete
  Pyramidenstufe.
- **Paper:** Rublee et al., "ORB: an efficient alternative to SIFT or SURF", ICCV 2011;
  Rosten & Drummond, FAST, ECCV 2006; Calonder et al., BRIEF, ECCV 2010; Mur-Artal et al.,
  ORB-SLAM, T-RO 2015 (Abschnitt zu Kartenpunkten).
- **Eigenes:** vDSP oder Metal für Pyramide und Gauss; das bestehende BRIEF aus dem
  experimentellen Loop Closing ist der Ausgangspunkt.
- **Tor:** mit Schalter aus byte-gleiche Ergebnisse; mit Schalter an ohne Nutzer der
  Deskriptoren ebenfalls gleich, nur langsamer.

### Baustein 2: Tracking gegen die lokale Karte (15–20 T, der wichtigste)

- **Was:** Ein Kovisibilitätsgraph über Keyframes (Kante, wenn mindestens 15 gemeinsame
  Punkte). Pro Frame nach der KLT-Pose: Punkte der lokalen Karte (Keyframes, die mit dem
  aktuellen Punkte teilen, und deren Nachbarn) in das Bild projizieren, die im Bild und im
  Tiefenbereich liegen, im Fenster um die Projektion per Deskriptor suchen, und als weitere
  Beobachtungen in die Posenverfeinerung geben. Ein Punkt, den KLT verloren hat, kommt so
  zurück. Neue Punkte zusätzlich aus Nachbar-Keyframes per Epipolarsuche (13).
- **Das ändert Our VIOs Modell am meisten:** Kartenpunkte leben länger als die 30 s, die
  heute gelten, und gehören einer Karte statt einem Track. Gesehenes wird nicht mehr nach
  Zeit vergessen, sondern nach Qualität (Baustein 3).
- **Unterschied zum gescheiterten Versuch vom 4./5. Dez.** ("Map reuse in the live chain",
  0,6 % der Hinweise gefunden): dort ohne Deskriptoren, nur über KLT-Startpunkte. Hier per
  Deskriptor mit Pyramidenstufe, also auch nach Blickwinkel- und Abstandsänderung.
- **Paper:** Mur-Artal et al., ORB-SLAM (T-RO 2015), Abschnitte Tracking und Local Mapping;
  Strasdat et al., "Double window optimisation", ICCV 2011 (Kovisibilität); Klein & Murray,
  PTAM, ISMAR 2007 (Projektion der Karte, Suche im Fenster).
- **Messung:** Drift über 30-s-Fenster, ATE live, Anteil wiedergefundener Punkte pro Frame,
  Laufzeit. Ziel siehe Tabelle.

### Baustein 3: Kartenpflege (8–10 T)

- Doppelte Punkte zusammenführen (Projektion in Nachbar-Keyframes, gleicher Deskriptor).
- Punkte aussortieren, die in weniger als z. B. 25 % der Frames gefunden werden, in denen sie
  sichtbar sein sollten; Keyframes entfernen, deren Punkte zu 90 % von drei anderen gesehen
  werden.
- Lokales BA über die kovisiblen Keyframes statt des festen Fensters von 8; deren Nachbarn
  fest. Our VIOs Levenberg-Marquardt mit Schur-Komplement wird erweitert, nicht ersetzt.
- **Paper:** Mur-Artal et al. 2015 (Culling); Triggs et al., "Bundle adjustment: a modern
  synthesis", 1999.

### Baustein 4: IMU eng gekoppelt (15–20 T)

- **Vorintegration** auf der Mannigfaltigkeit mit Bias-Jacobis und Kovarianz (in Python
  gibt es eine einfachere Form; in Swift neu).
- **Pose pro Frame** mit IMU-Faktor zum letzten Frame oder Keyframe (heute nur Gyro).
- **Lokales inertiales BA** mit Geschwindigkeiten und Biases, Marginalisierung des ältesten
  Keyframes.
- **IMU-Initialisierung** als Schätzung von Massstab, Schwerkraft und Biases (zuerst nur
  inertial auf der visuellen Trajektorie, dann gemeinsam), ersetzt die lose Anpassung in
  `InertialAlign.swift`, wenn sie gewinnt.
- **Achtung:** Our VIO ist bewusst lose gekoppelt (He et al., CVPR 2023: lose 0,15 gegen eng
  0,23 Massstabs-RMSE), und Stufe 3b/3e zeigte Kartenverluste mit Beschleunigungsmesser im
  BA. Deshalb beide Varianten im Benchmark, nicht ersetzen, bevor eng gemessen gewinnt.
  Hebelarm und Kameraverzögerung, die Our VIO schon kennt, gehen hier mit ein.
- **Paper:** Forster et al., "On-manifold preintegration", T-RO 2017; Campos et al.,
  "Inertial-only optimization for visual-inertial initialization", ICRA 2020; Mur-Artal &
  Tardós, "Visual-inertial monocular SLAM with map reuse", RA-L 2017; Leutenegger et al.,
  OKVIS, IJRR 2015 (Marginalisierung).

### Baustein 5: Vokabular und Relokalisierung (10–12 T)

- **Eigenes Vokabular:** hierarchisches k-Medians für binäre Deskriptoren (z. B. k = 10,
  6 Ebenen), TF-IDF-Gewichte, trainiert auf eigenen Handy-Aufnahmen plus Teilen von EuRoC
  und TUM-VI, die nicht im Testsatz sind. Damit kein `ORBvoc`. Gespeichert in eigenem
  Format, ein paar MB.
- **Keyframe-Datenbank** mit invertiertem Index; Kandidaten nach Ähnlichkeit, gruppiert nach
  Kovisibilität.
- **Relokalisierung:** Kandidaten-Keyframe, Deskriptor-Zuordnung, PnP in RANSAC (eigenes P3P
  oder EPnP), Posenverfeinerung, dann Suche gegen die lokale Karte. Statt heute: neue Karte.
- **Fallback-Tracking** gegen den Referenz-Keyframe per Vokabular (3), wenn KLT zu wenig hat.
- **Paper:** Gálvez-López & Tardós, "Bags of binary words", T-RO 2012; Nistér & Stewénius,
  "Scalable recognition with a vocabulary tree", CVPR 2006; Kneip et al., P3P, CVPR 2011;
  Lepetit et al., EPnP, IJCV 2009 (MLPnP nach Urban et al. 2016 optional).
- **Hinweis:** Die Bibliothek DBoW2 selbst steht unter BSD-Lizenz und wäre erlaubt; eine
  eigene, kleine Implementierung in Swift ist trotzdem einfacher als eine C++-Abhängigkeit
  in der reinen Swift-App.

### Baustein 6: Loop Closing (10–14 T)

- Loop-Kandidaten aus der Datenbank, bestätigt über mehrere aufeinanderfolgende Keyframes.
- Ähnlichkeitstransformation (Sim3, mit IMU SE3) per Horn in RANSAC, dann verfeinert.
- Korrektur: Punkte fusionieren, Posengraph über einen Wesentlichen Graphen (Spannbaum,
  starke Kovisibilitätskanten, Loop-Kanten), mit IMU 4 Freiheitsgrade (Gier und Position),
  dann globales BA im Hintergrund. Die heutige Korrektur ohne Orientierung entfällt.
- **Paper:** Horn, "Closed-form solution of absolute orientation", JOSA 1987; Strasdat et al.,
  "Scale drift-aware large scale monocular SLAM", RSS 2010; Mur-Artal et al. 2015 (Essential
  Graph); Qin et al., VINS-Mono, T-RO 2018 (4-DoF-Posengraph).
- **Messung:** voller Durchlauf, aber auch live, da ORB-SLAM3 live Loops schliesst.

### Baustein 7: Mehrere Karten (10–12 T)

- Statt Segmente mit Massstabsband: jede Karte vollständig behalten; bei Wiedererkennen
  einer alten Karte zusammenführen (Sim3 oder SE3 mit IMU, lokales BA an der Naht, dann
  Posengraph). Our VIOs Überbrückung über Verluste per Beschleunigungsmesser bleibt als
  erste Schätzung der Lage zwischen zwei Karten; das hat ORB-SLAM3 nicht und ist ein Vorteil.
- **Paper:** Elvira et al., "ORBSLAM-Atlas: a robust and accurate multi-map system", IROS
  2019; Campos et al., "ORB-SLAM3", T-RO 2021 (Abschnitt Map Merging).

## 5. Wo Our VIO schon vorne ist und bleiben soll

Diese Teile werden nicht angetastet, sondern mit gemessen, weil sie auf dem Handy den
Unterschied machen: KLT mit Helligkeitsnormierung und Gyro-Vorhersage (robust im Dunkeln und
bei schnellen Drehungen), Kameraverzögerung und Rolling-Shutter-Auslesezeit aus der Aufnahme,
Linse und Hebelarm geschätzt, `WholeFit` mit Loops, die Überbrückung über Kartenverluste, die
Live-Hinweise. ORB-SLAM3 hat davon nichts, deshalb sind Handy-Aufnahmen der Ort, an dem der
Sieg am ehesten gelingt.

## 6. Ablauf pro Baustein

1. Spezifikation aus den Papern in `OWN_VIO.md` (eigene Worte, Gleichungen, Quellen).
2. Implementierung in Our VIOs eigener Quelle, über `import_our_vio.sh` in die App; Schalter
   aus.
3. Tor: Schalter aus gibt byte-gleiche Ergebnisse.
4. Schneller Benchmark-Satz nach jeder Änderung; voller Satz vor dem Entscheid.
5. Entscheid an oder aus nach Abschnitt 2, Punkt 6; Zeile in der Chronologie von
   `OWN_VIO.md`.
6. Erst danach der nächste Baustein. Ein Baustein, der nach doppeltem Aufwand nichts
   bringt, wird abgebrochen und die Ursache notiert.

## 7. Risiken

- **Live auf EuRoC bleibt schwer.** ORB-SLAM3 ist dort seit Jahren abgestimmt; ein
  Gleichstand innerhalb der Streuung ist schon ein Erfolg. Der Plan setzt den Sieg auf
  Handy-Aufnahmen und TUM-VI, nicht auf EuRoC live.
- **Laufzeit auf dem Handy.** Deskriptoren und lokale Karte kosten. Grenze: insgesamt unter
  33 ms pro Frame bei 30 Hz auf einem iPhone 15, sonst Deskriptoren nur in einem zweiten
  Thread.
- **Eng gekoppelte IMU kann schaden** (siehe Baustein 4). Darum beide Varianten.
- **Testdaten fehlen.** `code/runs` muss neu erzeugt werden; ohne die Rundgänge der
  Teammitglieder fehlt der Start-Ende-Fehler auf Handys.
- **Herkunftsnachweis.** Falls die App in den Store soll, muss belegbar sein, dass Our VIO
  nicht aus dem Port abgeleitet ist: dafür die Spezifikationen und Einträge in `OWN_VIO.md`
  (Abschnitt 2, Punkt 5).

## 8. Erste Schritte nach der Prüfung

1. `code/runs` aus den Rohaufnahmen neu erzeugen; EuRoC komplett und TUM-VI room1–6 laden.
2. Benchmark (Schritt 0) bauen und die Ausgangslage aller vier Verfahren festhalten.
3. Spezifikation von Baustein 1 schreiben, dann bauen.
