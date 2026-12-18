# Changelog – CocktailBot App

Format: [MAJOR.MINOR.PATCH] – Datum. Neueste Version oben.
Backups liegen als nummerierte ZIPs in `versions/` im Projektordner.

## [1.54.0] – 2026-12-18
### Neu
- **Zufalls-Trigger per API:** `GET /api/trigger/random` löst einen zufälligen,
  aktuell verfügbaren und angebotenen Cocktail aus (nicht ausgeblendet, Angebot-
  Auswahl wird beachtet). Wiederholt nicht direkt denselben. Optional auf eine
  Kategorie begrenzbar: `?category=cocktails|alkoholfrei|shots`. Ideal für einen
  festen Twitch-Channelpoint. In der API-Hilfe verlinkt.

## [1.53.0] – 2026-12-18
### Geändert
- **OSC für grandMA3 überarbeitet:** Je Status jetzt eine eigene OSC-Adresse
  (voller Pfad, z. B. `/gma3/Page11/Key103`) statt einer Adresse mit Zahlenwert.
  Beim Eintreten des Status wird ein **echter Tastendruck** gesendet: `1.0`
  (drücken), kurze Pause, dann `0.0` (loslassen) – so erkennt die MA3 den Key.
  Test-Button sendet denselben Tastendruck. Hinweis zur MA3-OSC-Einrichtung ergänzt.

## [1.52.0] – 2026-12-08
### Behoben / Geändert
- **Bildsuche jetzt über Wikimedia Commons** (Openverse verlangt neuerdings einen
  Token -> HTTP 401). Commons braucht keinen Key, liefert offen lizenzierte Bilder
  mit Urheber und Lizenz je Treffer; Download läuft serverseitig nur über
  upload.wikimedia.org und wird lokal gespeichert. Button: „🔎 Bild online suchen (Wikimedia)".

## [1.51.0] – 2026-12-08
### Geändert
- **Bildsuche jetzt über Openverse** statt TheCocktailDB: offene CC-Mediensuche
  (u. a. Flickr/Wikimedia, 600 Mio.+ Bilder, kein API-Key). Deutlich mehr Treffer.
  Urheber und Lizenz werden je Treffer angezeigt; Download läuft serverseitig nur
  über api.openverse.org und wird lokal gespeichert. Button heißt jetzt
  „🔎 Bild online suchen (Openverse)". Für öffentliche Nutzung Lizenz/Urheber beachten.

## [1.50.0] – 2026-12-08
### Neu
- **Bilder von TheCocktailDB:** Im Rezept- und im Zutaten-Editor gibt es den Button
  „🔎 Bild von TheCocktailDB". Er sucht per Name, zeigt Treffer als Vorschau, und das
  gewählte Bild wird **serverseitig heruntergeladen und lokal gespeichert**
  (static/images/cocktails bzw. ingredients) – funktioniert danach offline im Kiosk.
  Der Pi lädt nur von thecocktaildb.com.

## [1.49.0] – 2026-12-08
### Neu
- **Pi herunterfahren im versteckten Menü:** Das Menü (Versionsnummer 5 s halten)
  hat auf dem Pi-Bildschirm jetzt einen Button „Raspberry Pi herunterfahren" (mit
  Rückfrage). Nur lokal am Gerät möglich. Die Installation (install_pi5.sh) legt die
  nötige sudo-Regel (NOPASSWD systemctl poweroff) an.

## [1.48.0] – 2026-12-08
### Behoben
- **Angebot-Schalter setzt die Auswahl nicht mehr zurück:** Das Aus-/Einschalten von
  „Nur ausgewählte Drinks anbieten" lädt die Partyplaner-Seite nicht mehr neu und
  lässt die Drink-Auswahl darunter unberührt (vorher wurden beim Ausschalten wieder
  alle Drinks angehakt).

## [1.47.0] – 2026-12-08
### Behoben (Sicherheit)
- **„Relais Active-Low": kleinere Klickfläche.** Auch dieser Schalter reagierte auf
  Klicks in der ganzen Feldbox (inkl. Hilfetext). Jetzt schalten nur noch Checkbox
  und Text direkt daneben – ergänzt den Fix von v1.42.0 für „Pumpe aktiv".

## [1.46.0] – 2026-12-08
### Neu
- **Akzentfarbe anpassbar (Allgemein):** Unter „Allgemein → Marke/Header" lässt sich
  die Akzentfarbe (Standard Neongrün) per Farbwähler oder Hex-Eingabe ändern – mit
  Sofort-Vorschau, „Übernehmen" zum Speichern und „Standard"-Button zum Zurücksetzen.

## [1.45.0] – 2026-12-08
### Neu
- **Einnahmen & Gewinn in der Statistik:** Bezahlte Bestellungen (PayPal) werden
  als Einnahmen erfasst, jede Zubereitung bucht ihre Zutatenkosten mit. Die
  Statistik zeigt jetzt Einnahmen, Zutatenkosten gesamt und Gewinn
  (Einnahmen − Kosten, grün/rot). Ältere Zubereitungen ohne erfassten Preis
  fehlen in der Kostensumme.

## [1.44.0] – 2026-12-08
### Neu
- **Einkaufsliste als PDF per Mail:** Beim Mailversand hängt jetzt ein sauberes
  PDF der Einkaufsliste an (Text/HTML wie bisher im Mailtext). Erzeugt ohne
  Zusatz-Software direkt auf dem Pi.

## [1.43.0] – 2026-12-08
### Behoben
- **Angebot-Auswahl bleibt erhalten:** Die Drink-Auswahl unter „Angebot &
  Einkaufsliste" richtet sich jetzt nach der gespeicherten Auswahl – unabhängig
  vom Schalter „Nur ausgewählte Drinks anbieten". So kann man die Einkaufsliste
  vorbereiten und auf Karte/Display trotzdem noch alles anbieten. Nur ohne je
  gespeicherte Auswahl sind alle zapfbaren vorausgewählt.

## [1.42.0] – 2026-12-08
### Behoben (Sicherheit)
- **Pumpen „aktiv": kleinere Klickfläche.** Bisher reagierte die ganze Zeilenbreite
  der Karte auf Klicks, sodass ein Fehltipp die Pumpe (Active-Low-Relais) umschalten
  konnte. Jetzt schalten nur noch die Checkbox und ihr Text direkt daneben.

## [1.41.0] – 2026-12-08
### Geändert
- **Rezepte-Reihenfolge je Kategorie:** Die Rezeptliste ist nach Cocktails /
  Alkoholfrei / Shots gruppiert; die ▲▼-Pfeile sortieren nur noch innerhalb der
  Kategorie (passend zu den Kopf-Reitern) statt global über alle Kategorien.

## [1.40.0] – 2026-12-08
### Behoben
- **Einkaufsliste rechnet mit Einheiten:** Deko (Stück/g/EL/TL) wird jetzt in ihrer
  Einheit gezählt statt in ml, skaliert nicht mit der Drinkgröße und wird beim
  Kaufen auf ganze Einheiten aufgerundet. Flüssiges bleibt ml/L mit Flaschen-Hinweis.

## [1.39.0] – 2026-12-08
### Neu
- **Zutaten-Einheiten:** Jede Zutat hat jetzt eine Einheit – **ml** (gepumpt, wie
  bisher) oder **g / Stück / EL / TL** für Deko wie Limettenscheiben oder
  Mandelsplitter. Nicht-ml-Zutaten sind automatisch „manuell" (werden nicht
  gepumpt).
### Geändert
- **Zutaten-Editor:** Einheit wählbar; Beschriftung von Behältergröße/Preis passt
  sich an (z. B. „Bestand max (Stück)", „Preis pro Stück"). Pumpen-Option nur bei ml.
- **Füllstände:** Deko-Zutaten erscheinen jetzt mit Bestand in ihrer Einheit
  (z. B. „18/20 Stück"); „Alle auffüllen"/„Alle setzen" berücksichtigen sie.
- **Rezept-Editor:** Mengenfeld zeigt die Einheit der gewählten Zutat; cl-Hilfe nur
  bei ml; Deko wird automatisch auf „manuell" gesetzt.
- **Rechnen:** Stück/g skalieren nicht mit der Größe, fließen nicht ins ml-Volumen
  und nicht in die Stärke-/ABV-Berechnung. Kosten nutzen bei Deko den Preis je
  Einheit.
- **Kiosk & Gästekarte:** Mengen werden in der jeweiligen Einheit angezeigt
  (z. B. „Limettenscheibe · 2 Stück").

## [1.38.0] – 2026-12-08
### Geändert
- **„Nur ausgewählte Drinks anbieten" verschoben:** Der Schalter sitzt jetzt oben
  bei der Partykarte direkt unter „Preise auf der Gästekarte anzeigen" und schaltet
  sofort (keine Checkbox mehr unten). Die Drink-Auswahl bleibt unter „Angebot &
  Einkaufsliste"; „Angebot speichern" sichert weiterhin die Auswahl.

## [1.37.0] – 2026-12-08
### Geändert
- **Kopfzeilen-Reiter folgen dem Partyplaner-Angebot:** Sind nur ausgewählte Drinks
  aktiv (z. B. nur Alkoholfrei), erscheinen oben auch nur noch die Reiter mit
  tatsächlich angebotenen Drinks. Leerer Reiter = weg; aktiver Reiter wechselt
  automatisch auf den ersten sichtbaren. Gilt jetzt für Cocktails/Alkoholfrei/Shots
  (vorher nur Shots).

## [1.36.0] – 2026-12-08
### Geändert
- **Partyplaner-Auswahl mit Bild & Zutaten:** Die Drink-Liste zeigt jetzt je Eintrag
  das **Vorschaubild** und eine **kompakte Zutatenliste** – so lässt sich das Angebot
  viel leichter zusammenstellen. Liste etwas höher für mehr Überblick.

## [1.35.0] – 2026-12-08
### Neu
- **Angebot kuratieren im Partyplaner:** Die Drink-Auswahl im Partyplaner ist jetzt
  das „Angebot" – mit „Nur ausgewählte Drinks anbieten" + „Angebot speichern" zeigen
  Kiosk und Gästekarte nur noch diese Drinks. Kein Pumpen-Deaktivieren mehr nötig.
  Dieselbe Auswahl steuert die **Einkaufsliste** (du kaufst nur, was du anbietest).
  Schalter aus = alle mixbaren Drinks werden angeboten (wie bisher).

## [1.34.0] – 2026-12-08
### Geändert
- **Nur noch EIN Bezahl-Schalter:** „Bezahlung aktiv (PayPal)" (im PayPal-Block)
  schaltet Kassieren + Preisanzeige im Kiosk gemeinsam. Der frühere zweite Schalter
  „Preise/Bezahlung aktiv" auf der Preis-Seite ist entfallen; dort werden nur noch
  die Preise festgelegt.
- **Preise auf der Gästekarte** sind jetzt separat im **Partyplaner** schaltbar
  („Preise auf der Gästekarte anzeigen") – unabhängig davon, ob kassiert wird.
- Intern: `price_for` berechnet immer den konfigurierten Preis; Anzeige/Kassieren
  entscheiden die Aufrufer (Kiosk = Bezahlmodus, Karte = `prices.show_menu`).

## [1.33.0] – 2026-12-08
### Geändert
- **Stärkeregler bei Shots komplett ausgeblendet** (ein Shot ist eine feste Menge).
- **Bei aktivem Bezahlmodell kann die Stärke nur noch nach unten** (max. 100 %,
  Vorauswahlen 25/50/100 %). So bekommt niemand einen stärkeren/größeren Drink als
  bezahlt. Ohne aktives Bezahlmodell bleibt der Bereich bis 150 %.

## [1.32.0] – 2026-12-08
### Neu
- **Rezept-Editor: Live-cl-Anzeige neben jedem ml-Feld** (z. B. „= 4 cl" bei 40 ml).
  Hilft besonders bei Shots; aktualisiert sich beim Tippen und ist touch-tauglich
  (zusätzlich Tooltip „Standard-Shot: 4 cl = 40 ml").

## [1.31.2] – 2026-12-08
### Geändert
- Partyplaner-Schnellauswahl: nur noch **Cocktails / Alkoholfrei / Shots** (ohne
  „Alle"/„Keine"), als **Mehrfachauswahl zum Umschalten** – Kategorien lassen sich
  kombinieren, jede aktive Kategorie ist grün (Akzentfarbe). Erneuter Klick nimmt
  die Kategorie wieder raus.

## [1.31.1] – 2026-12-08
### Neu
- **Partyplaner: Schnellauswahl nach Kategorie** (Alle / Cocktails / Alkoholfrei /
  Shots / Keine) über der Getränke-Auswahl – ein Klick wählt die ganze Kategorie,
  dann direkt die Einkaufsliste berechnen. Der **aktive Button wird in der
  Akzentfarbe (grün)** hervorgehoben; ein manueller Haken hebt die Markierung auf.
  (Shots-Button nur, wenn Shots vorhanden sind.)

## [1.30.2] – 2026-12-07
### Behoben
- Nach erfolgreicher Zahlung erschien manchmal die rote Meldung „Keine gueltige,
  bezahlte Bestellung". Ursache: der 2-Sekunden-Checkout-Poll konnte `prepare`
  doppelt auslösen (erster Aufruf macht den Drink, zweiter lief ins Leere). Jetzt
  wird `prepare` garantiert nur noch einmal ausgelöst.

## [1.30.1] – 2026-12-07
### Behoben
- Preise „Pro Cocktail & Größe": Der Platzhalter (z. B. „200 ml") wurde im zu
  schmalen Feld abgeschnitten („200m"). Felder verbreitert und Spinner-Pfeile
  ausgeblendet, sodass die Einheit vollständig sichtbar ist.

## [1.30.0] – 2026-12-07
### Neu
- **Bild-Upload direkt im Editor:** Im Zutaten- UND Rezept-Editor lässt sich jetzt
  ein Bild (PNG/JPG/WEBP/GIF, max. 8 MB) direkt hochladen – der Dateiname wird
  automatisch gesetzt und die Vorschau aktualisiert. Danach „Speichern". Alternativ
  weiterhin Dateiname manuell eintragbar. Endpunkt `/api/upload/<ingredients|cocktails>`.

## [1.29.0] – 2026-12-07
### Neu
- **OSC an ein Lichtpult (LED-Seite):** Zusätzlich zu WLED kann pro Status
  (Bereit/Zubereitung/Fehler/Fertig) eine OSC-Nachricht per UDP gesendet werden.
  Ein Ziel (Host/Port), eine Adresse (Standard `/cocktailbot`), je Status ein
  Ganzzahl-Wert (z. B. Cue-/Preset-Nummer) – leer = nichts senden. Pro Status
  ein Test-Button. Ohne Zusatzpakete (reines UDP, `hardware/osc.py`).

## [1.28.2] – 2026-12-07
### Geändert
- Logo-Empfehlung präzisiert: **100 px hoch, Breite max. 640 px** (Datei max. 2 MB).

## [1.28.1] – 2026-12-07
### Geändert
- Gästekarte: Reiter „Alkoholfreie Cocktails" → **„Alkoholfrei"** (einheitlich mit
  dem App-Header). Der **Shots-Reiter** erscheint dort weiterhin automatisch,
  sobald Shots vorhanden sind.

## [1.28.0] – 2026-12-07
### Geändert
- **Shots-Reiter im Header** wird ausgeblendet, wenn keine anzeigbaren Shots
  vorhanden sind (keine Shot-Rezepte bzw. – bei aktiver Option – keine
  verfügbaren). War man auf dem Reiter, springt die Ansicht auf „Cocktails".

## [1.27.0] – 2026-12-07
### Neu
- **Header-Marke konfigurierbar (Allgemein):** Standardname ist jetzt
  **„n3rdz CocktailBot"**. Unter Einstellungen → Allgemein lässt sich der
  **Name im Header ändern** (max. 24 Zeichen) oder ein **eigenes Logo hochladen**
  (PNG mit Transparenz / JPG / WEBP, empfohlen Höhe ~96 px, max. 2 MB), das den
  Namen ersetzt. Logo entfernen → wieder Name. Liegt im data/-Ordner (bleibt bei
  Updates erhalten).

## [1.26.0] – 2026-12-07
### Neu
- **Füllstände: Button „Alle Füllstände setzen".** Übernimmt in einem Rutsch die
  aktuell in den Feldern eingegebenen Werte für alle Zutaten – kein einzelnes
  „Setzen" mehr nötig. „Alle auffüllen" (auf voll) bleibt daneben erhalten.

## [1.25.1] – 2026-12-07
### Geändert
- Sortier-Option „Eigene Reihenfolge (wie im Original)" → nur noch
  **„Eigene Reihenfolge"**.

## [1.25.0] – 2026-12-07
### Geändert
- **Gästekarte folgt „nicht zapfbare ausblenden":** Ist die Option auf der
  Füllstand-/Übersichtsseite aktiv (`hide_unavailable`), werden aktuell nicht
  verfügbare Drinks jetzt auch auf der Gäste-Getränkekarte (`/menu`) ausgeblendet
  statt nur als „(zzt. aus)" markiert.

## [1.24.1] – 2026-12-07
### Behoben
- Popup-Bild der Getränkekarte wurde (v. a. am PC) stark beschnitten. Jetzt wird
  das Bild vollständig gezeigt (`object-fit:contain`, max. 46 % Bildschirmhöhe)
  statt fix 190 px zu croppen.

## [1.24.0] – 2026-12-07
### Neu
- **Interaktive Getränkekarte:** Tippen auf einen Drink öffnet ein Popup mit
  Bild, Beschreibung, %-Vol/Preis und einer **Zutaten-Übersicht mit Anteilen**
  (Balken + Prozent; Deko-Zutaten als „Deko" markiert). Etwaige Hinweise aus dem
  Rezept werden mit angezeigt. Schließen per Button, Hintergrund-Tipp oder ESC.

## [1.23.0] – 2026-12-07
### Neu
- **WLED-API-Hilfe auf der LED-Seite:** Aufklappbarer Bereich mit der
  Grundstruktur der HTTP-Befehle (`/win` mit T/A/R/G/B/FX/PL …), einem Beispiel
  und einem Link zur offiziellen Doku (kno.wled.ge/interfaces/http-api).

## [1.22.0] – 2026-12-07
### Neu
- **Gäste-Getränkekarte mit Reitern + Suche:** Oben Reiter je Kategorie
  (Cocktails / Alkoholfreie Cocktails / Shots, soweit vorhanden) zum Umschalten,
  plus ein **Suchfeld**, das über alle Drinks (Name + Beschreibung) sucht. Beim
  Drucken werden Reiter/Suche ausgeblendet und alle Kategorien gezeigt.

## [1.21.0] – 2026-12-07
### Neu
- **Gäste-Getränkekarte (`/menu`) mit Bildern:** Jeder Drink bekommt ein
  Thumbnail (endungsunabhängiger Bild-Resolver). Fehlt ein Bild, wird es sauber
  ausgeblendet (nur Text). Auch im Druck mit Bildern.

## [1.20.2] – 2026-12-07
### Neu
- **Versionsnummer 5 Sekunden gedrückt halten** (oben rechts) lädt nach kurzer
  Rückfrage die Seite neu – praktisch, um nach SSH-/Config-Änderungen den
  aktuellen Stand zu holen. Langes Halten (mit visuellem Feedback), damit es
  nicht versehentlich passiert; touch-tauglich.

## [1.20.0] – 2026-12-07
### Geändert
- **Mail-Config: eine einzige Quelle (`mail.env`).** Die App liest die
  Mail-Einstellungen jetzt **live** direkt aus `/etc/cocktailbot/mail.env` und
  das GUI **speichert auch wieder dorthin** (statt in `settings.json`). Dadurch:
  SSH-Änderung an der Datei ist nach einem Seiten-Reload sofort im GUI sichtbar,
  und was im GUI gespeichert wird, steht anschließend in der Datei. `settings.json`
  hält keine Mail-Werte mehr (alte werden ignoriert). Neuer Endpunkt `/api/mail/save`.
- Kommentare/Struktur der `mail.env` bleiben beim Speichern erhalten; Passwort wird
  nur geändert, wenn im GUI eingegeben.
### Hinweis
- Damit das GUI schreiben darf, muss `mail.env` dem App-Benutzer gehören
  (Installer macht das künftig automatisch; Bestand einmalig per
  `sudo chown pi: /etc/cocktailbot/mail.env`).

## [1.19.0] – 2026-12-07
### Neu
- **Additive Standard-Übernahme beim Menü-Update:** Neue ausgelieferte
  Standard-Rezepte und -Zutaten (z. B. die drei alkoholfreien Blau-Mocktails)
  werden beim Update automatisch ergänzt, ohne bestehende Rezepte, Zutaten,
  Füllstände, Preise, Statistik oder Einstellungen zu verändern (`merge_defaults.py`).
  Abgleich über `id` (ersatzweise Name); rein additiv, nie überschreibend.
### Geändert
- Update-Skript in `scripts/cocktailbot-update.sh` ausgelagert (einzige Quelle)
  und beim `apply` selbst-aktualisierend: Verbesserungen am Updater kommen künftig
  per Git automatisch mit. Live-Daten werden jetzt dateiweise gesichert, damit
  `data/` frisch aus Git kommt (Grundlage der additiven Übernahme).
- Installer installiert den Updater aus `scripts/` statt aus eingebettetem Text.
### Hinweis
- Die 0-%-Korrektur an der **bestehenden** Zutat „Blue Curaçao" wird – wie jede
  Änderung an vorhandenen Einträgen – bewusst NICHT übernommen (additiv = nur
  Ergänzung). Einmalig im Zutaten-Editor setzen.

## [1.11.0] – 2026-11-05
### Geändert
- „Pumpen & GPIO" und „Kalibrierung" zu **einer Seite „Pumpen"** zusammengefasst
  (Karten-Layout): pro Pumpe Zutat zuordnen, aktivieren, Test-Lauf und
  Kalibrieren an einer Stelle; Active-Low + Speichern darunter. Alter Menüpunkt
  „Kalibrierung" entfällt (Deep-Link leitet auf „Pumpen").

## [1.10.6] – 2026-11-05
### Neu
- Fertig-Meldung nach dem Zubereiten schließt automatisch nach 20 s.

## [1.10.5] – 2026-11-05
### Geändert
- Kiosk-Cocktailkarten: Bildhöhe 5:4 (zweite Zeile füllt den Bildschirm besser).

## [1.10.3] – 2026-11-05
### Geändert
- Scrollleiste im App-Design (dunkle Spur, grüner Schieber).

## [1.10.2] – 2026-11-05
### Geändert
- Kiosk-Ansicht (Pi-Display): Cocktail-Karten jetzt **4 pro Zeile** (statt vieler
  kleiner), größere quadratische Bilder und Schrift; vertikal scrollbar.

## [1.10.1] – 2026-11-05
### Behoben
- Vollbild-Starter: echtes Vollbild (Taskbar wird abgedeckt) – `--app` entfernt,
  `--kiosk --start-fullscreen` mit positionaler URL.

## [1.10.0] – 2026-11-05
### Neu
- **Desktop-Starter**: Icon „CocktailBot" auf dem Pi-Desktop startet die App im
  echten **Vollbild** (Kiosk, ohne Browser-Leisten). Neues Skript
  `cocktailbot-desktop.sh` legt Starter + Vollbild-Startskript an.
- **„CocktailBot beenden"** im Menü (Einstellungen → ganz unten, nur auf dem
  Pi-Bildschirm sichtbar) schließt den Vollbild-Browser und bringt den Pi zurück
  zum Desktop. Endpunkt `/api/kiosk/quit` (nur lokal).
- **Weißer Rum** als Standard-Zutat ergänzt (inkl. Icon).
### Geändert
- Installer startet den Kiosk nicht mehr automatisch beim Booten, sondern legt
  den Desktop-Starter an (manuelles Starten per Icon). Doppeltes `git` im
  Paket-Setup entfernt.

## [1.9.0] – 2026-11-05
### Neu
- PayPal: **Sandbox- und Live-Zugangsdaten gleichzeitig** hinterlegbar
  (`COCKTAILBOT_PAYPAL_SANDBOX_*` und `COCKTAILBOT_PAYPAL_LIVE_*`), Umschalten
  der Umgebung direkt in der App unter Einstellungen → Preise → PayPal. Der
  „Testmodus" (Simulation) bleibt davon unabhängig. Verbindung je Umgebung
  testbar; die gewählte Umgebung wird pro Bestellung gespeichert.
- Mail-Backup: **alle SMTP-Angaben** (Host, Port, Sicherheit, Benutzer, From,
  To, Passwort) lassen sich in `/etc/cocktailbot/mail.env` vorbelegen und
  bleiben in der App änderbar (App-Einstellung hat Vorrang vor der Datei).
- Vorlagen `paypal.env.example` (beide Umgebungen) und `mail.env.example`
  (alle Felder) erweitert.
### Technik
- `payments.py` komplett umgebungsabhängig (base_url/creds/Token je mode,
  Rückwärtskompatibilität über generische Variablen).
- `/api/pay/config` liefert `credentials` (sandbox/live), `/api/pay/test`
  akzeptiert `mode`; `/api/state` zeigt die wirksame Mail-Konfiguration.

## [1.8.0] – 2026-11-05
### Neu
- Backup der Einstellungen unter „Einstellungen → Backup": Sicherung aller
  Daten (Rezepte, Zutaten, Pumpen, Preise, Einstellungen) als Zip **lokal auf
  dem Pi**, mit Liste, Download, Wiederherstellen (inkl. automatischer
  Sicherheitskopie vorher) und Löschen. Wiederherstellen auch aus einer
  hochgeladenen Datei (USB/Mail).
- **Passwörter (Admin/Mail) werden aus dem Backup entfernt** – es kann gefahrlos
  verschickt werden; beim Wiederherstellen bleiben die laufenden Secrets erhalten.
- Backup **per Mail** versenden (SMTP-Einstellungen in der Oberfläche; Passwort
  wird serverseitig gehalten, alternativ in `/etc/cocktailbot/mail.env`).
- **USB-Erstinstallation**: `cocktailbot-setup.sh` holt die aktuellste Version
  aus Git und installiert alles; vorbereitete `paypal.env`/`mail.env` neben dem
  Skript werden automatisch übernommen (Secrets nie im Repo).
- Vorlagen `paypal.env.example` und `mail.env.example` zum Vorbereiten am PC.
- `configure-mail.sh` zum Hinterlegen des Mail-Passworts.
### Technik
- Neue Endpunkte `/api/backup/create|list|download|delete|restore|mail`;
  `/api/state` versteckt jetzt auch `smtp_password` (nur `smtp_password_set`).
- Installer legt `backups/` an und lädt zusätzlich `mail.env` als EnvironmentFile.

## [1.7.0] – 2026-11-05
### Neu
- Menü-Update: unter „Einstellungen → Updates" lässt sich direkt am Gerät nach
  einer neuen Version suchen und mit einem Tipp aktualisieren (holt den Code aus
  Git und startet den Bot neu). **Live-Daten (Rezepte, Füllstände, Preise,
  Verbrauch) bleiben beim Update erhalten.**
- Bilder sind jetzt endungsunabhängig: liegt z. B. `mojito.png` im Ordner,
  findet die App es auch, wenn im Rezept `mojito.jpg` steht (neue Routen
  `/img/cocktail/<name>` und `/img/ingredient/<name>`).
### Technik
- Installer richtet App als Git-Checkout ein, legt `cocktailbot-update.sh`,
  `/etc/cocktailbot/update.conf` und eine eng begrenzte sudo-Regel an.
- `configure-update.sh` hinterlegt optional einen GitHub-Token (nur für ein
  privates Repo nötig).
- `/api/state` liefert die Version; neue Endpunkte `/api/update/status|check|apply`.

## [1.6.2] – 2026-11-05
### Behoben
- Speichern-Meldung unter „Pumpen & GPIO" erwähnt den Neustart-Hinweis nur
  noch, wenn Active-Low tatsächlich geändert wurde (vorher irritierend beim
  reinen Speichern der Pumpenzuordnung).

## [1.6.1] – 2026-11-05
### Geändert
- Option „Relais Active-Low" von „Allgemein" in den Reiter „Pumpen & GPIO"
  verschoben (thematisch passender), mit kurzer Erklärung.

## [1.6.0] – 2026-11-05
### Neu
- Partykarte (Getränkekarte): teil- und druckbare Karte aller verfügbaren
  Cocktails unter /menu, mit QR-Code zum Teilen (Gäste öffnen sie am Handy).
- Partyplaner mit Einkaufsliste: aus Gästezahl, Getränken pro Gast und
  Cocktail-Auswahl wird der Zutatenbedarf berechnet und gegen den Vorrat
  gestellt – Ausgabe als Einkaufsliste (Liter und benötigte Flaschen).

## [1.5.0] – 2026-11-05
### Neu
- Danke-Seite als PayPal-Return-URL: nach erfolgreicher Zahlung sieht der Gast
  am Handy „Danke, [Name]! [Cocktail] wird zubereitet". Return-URL wird
  automatisch gebaut (LAN-IP des Pi; optional per paypal.public_base).
- Konsum-Übersicht pro Gast auf der Danke-Seite: Anzahl Cocktails, Menge und
  geschätzter Alkohol (g und Standardgläser), mit sachlichem Hinweis.
  Zähler je PayPal-Zahler; /api/pay/tally/reset setzt ihn zurück.
- Testmodus leitet ebenfalls auf die Danke-Seite (statt der nackten
  Simulations-Meldung).
### Behoben
- Teil-Updates der Einstellungen überschreiben verschachtelte Blöcke
  (prices/paypal/wled) nicht mehr versehentlich.

## [1.4.1] – 2026-11-05
### Neu
- Ist eine Pumpe deaktiviert, werden alle Cocktails mit dieser Zutat komplett
  ausgeblendet. Ist die Zutat nur leer, bleiben sie sichtbar (als nicht zapfbar
  markiert).
- Knopf auf der Füllstände-Seite: „Nicht zapfbare ausblenden" versteckt alle
  aktuell nicht zapfbaren Cocktails (umschaltbar).

## [1.4.0] – 2026-11-04
### Neu
- PayPal-Kassenmodus (Einstellungen → Preise → PayPal): Gast bezahlt per
  QR-Code/PayPal, danach wird zubereitet. Ablauf wie im Original: Bestellung
  erstellen → QR scannen → bezahlen → Zubereitung. Doppelte Nutzung einer
  Zahlung wird verhindert; Gratis-Getränke überspringen die Bezahlung.
- Testmodus: der komplette Ablauf ist ohne echtes PayPal-Konto prüfbar
  („Zahlung simulieren"). Echte Zugangsdaten kommen auf dem Pi in
  /etc/cocktailbot/paypal.env (Skript configure-paypal.sh), nie ins Frontend.
- QR-Code serverseitig (python3-qrcode); fehlt die Lib, wird ein Zahlungslink
  gezeigt.

## [1.3.1] – 2026-11-04
### Geändert
- Kiosk-Ansicht auf das tatsächliche 7"-Display 800×480 abgestimmt (kompaktere
  Kopfzeile, engeres Kartenraster, 4:3-Bilder, scrollende Dialoge).

## [1.3.0] – 2026-11-04
### Neu
- Preise-Seite (Einstellungen → Preise): Standardpreis pro Kategorie,
  Preis pro Kategorie+Größe (überschreibt Einzelpreise), Preis pro Cocktail+Größe
  und „Gratis" pro Cocktail. Preis erscheint auf Karten und im Detail.
- LED & WLED-Seite: zusätzlich zur Pico-LED können pro Status (bereit/läuft/
  Fehler/fertig) WLED-URLs hinterlegt und getestet werden; werden bei
  Statuswechsel automatisch aufgerufen.
### Geändert
- Kiosk-Ansicht auf die echte Displayauflösung 1024×600 abgestimmt.
- LED-Einstellungen von „Allgemein" auf die neue LED & WLED-Seite verschoben.

## [1.2.0] – 2026-11-04
### Neu
- Zutaten können Bilder haben (Editor-Feld + Vorschau in Zutatenliste und
  Füllständen). Für jede Zutat ein sauberes, eigenes Flaschen-Icon als Standard.
- Kiosk-Ansicht: Das lokale 10-Zoll-Pi-Display (Aufruf über localhost) bekommt
  automatisch größere Touch-Ziele; Tablets/PC im LAN die normale Ansicht.
- Stärkeregler mit Rastpunkten 25/50/100/125/150 % (Zwischenwerte weiter möglich),
  standardmäßig aktiv.
- Stop-Knopf bei Reinigung und Entlüften (hält sofort alle Pumpen an).
- Verstecktes Master-Admin-Passwort (immer gültig, nicht änderbar/angezeigt).
### Geändert
- Kalibrierung: Default-Testdauer 2 s; GPIO-Spalte an zweite Stelle (nach Pumpe).
### Behoben
- Abgeschnittene Cocktail-Beschreibungen werden jetzt vollständig umbrochen.

## [1.1.4] – 2026-11-04
### Geändert
- „+ Neue Zutat" wird jetzt oben (statt unten) angezeigt.

## [1.1.3] – 2026-11-04
### Neu
- Füllstände: Knopf „Alle auffüllen" oben rechts setzt alle automatischen
  Zutaten in einem Schritt auf voll (Stand = Kapazität).

## [1.1.2] – 2026-11-04
### Behoben
- Fertig-Dialog zeigte bei manuellen Zutaten zwei Mengen (hochgerechnete ml
  plus die ml im Hinweistext). Jetzt hat der Hinweis Vorrang; die hochgerechnete
  Menge entfällt für manuelle Zutaten (z. B. „+ Cola – 150ml Cola hinzufügen").

## [1.1.1] – 2026-11-04
### Geändert
- Für die 17 Drinks mit älteren Bildern wieder die alten (bevorzugten) Fotos
  verwendet; die neuen optimierten Bilder bleiben nur dort, wo vorher keins war.

## [1.1.0] – 2026-11-04
### Neu
- 52 Cocktailbilder eingebunden (fast alle Rezepte, inkl. alkoholfreie).
- Bilder fürs Kiosk-Display optimiert: auf max. 800 px verkleinert und als
  JPEG komprimiert (gesamt ~100 MB → ~5,4 MB). Originale bleiben im Bilderordner.
- Nur „Almond Citrus Cooler" hat noch kein eigenes Bild (Platzhalter).

## [1.0.2] – 2026-11-04
### Geändert
- Flaschengröße (Kapazität) aller alkoholfreien Zutaten auf 1000 ml gesetzt
  (Säfte, Sirupe, Cola, Tonic, Sprudelwasser usw.). Spirituosen und reine
  Garnituren unverändert.

## [1.0.1] – 2026-11-04
### Behoben
- Zubereitungsdialog zeigte faktisch nur eine Zutat (die parallelen Meldungen
  überschrieben sich). Jetzt werden alle automatisch dosierten Zutaten
  angezeigt und einzeln abgehakt (✓ fertig, • läuft, „zum Schluss" für delayed).

## [1.0.0] – 2026-11-04
Erste versionierte Fassung. Fasst die bisherigen Iterationen zusammen.

### Enthalten
- Eigenständige App für Raspberry Pi 5 (Flask-Backend + Touch-Oberfläche), Mock-Modus für den PC.
- Hardware identisch zum bestehenden Aufbau: 18 Pumpen, Active-Low,
  GPIO-Belegung 17,18,27,22,23,24,25,4,5,6,13,19,26,16,20,21,12,15; Pi 5 über rpi-lgpio.
- Überlappende Dosierung (100 ms Versatz), „delayed"-Zutaten zuletzt.
- 53 Rezepte (49 aus dem Original-Image + 4 aus der CSV), 24 Zutaten, echte Pumpenbelegung.
- 17 eigene Cocktailbilder eingebunden, Rest mit Platzhalter.
- Editoren für Zutaten (Name, Alkohol/-frei, Preis/L) und Rezepte
  (ml, automatisch/manuell, „erst am Ende", Hinweise).
- Kalibrierung, Reinigung, Entlüften, Füllstände.
- API/Webhook zum Auslösen jedes Cocktails, optionales Token.
- Einstellungs-Passwort (Sperre im Partybetrieb).
- Kostenstatistik aus Preis pro Liter.
- Sortierung der Cocktailkarten inkl. eigener Reihenfolge (wie im Original).
- Durchgehend Umlaute in Oberfläche und Meldungen.

### Behoben
- Leere Einstellungs-Tabellen (fehlerhaftes `<tr>`-Parsing).
- Unsichtbar überlagernde Modals (CSS `[hidden]`).
- Doppelt kodierte Umlaute (68 Stellen).

<!--
Vorlage für die nächste Version (oben einfügen):

## [1.0.1] – JJJJ-MM-TT
### Neu
- ...
### Geändert
- ...
### Behoben
- ...
-->
