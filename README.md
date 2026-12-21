# Roadtrip-Karten

Ein Reisebegleiter fürs Handy: 984 kurze, kuriose Fakten entlang einer Autoreise von Seattle über British Columbia, den Alaska Highway, Alaska und den Yukon. Im Schnitt kommt alle 6,5 Kilometer eine neue Karte, vorgelesen vom Beifahrer.

**Zur Seite:** https://ggruenthaler.github.io/roadtrip-fun-facts/

## Die Reise

17. Mai bis 20. Juni 2027, 21 Fahretappen, rund 6.400 Kilometer:

Seattle → Kamloops → Prince George → Fort St. John → Fort Nelson → Muncho Lake → Liard Hot Springs → Watson Lake → Whitehorse → Haines Junction → Tok → Anchorage → Talkeetna → Denali → Fairbanks → Tok → Dawson City → Whitehorse → Skagway → Whitehorse → Atlin → Whitehorse

## So funktioniert es

1. Seite einmal mit Internet öffnen. Danach läuft sie auch ohne Netz.
2. Am besten über das Browser-Menü „Zum Home-Bildschirm“ hinzufügen. Dann liegt sie wie eine App auf dem Handy.
3. Mit **zurück** und **weiter** blättert man in Fahrtrichtung durch die Strecke.
4. **Wo sind wir?** bestimmt den Standort per GPS, springt zur passenden Karte und fährt dann mit: Sobald die nächste Karte erreicht ist, wechselt die Anzeige von selbst. Wer von Hand blättert, pausiert das Mitfahren.
5. Über **Etappe wählen** springt man direkt zu einem Reisetag. Die Liste und die **Einstellungen** öffnen sich als Blatt von unten; schließen mit ×, durch Tippen daneben oder mit Escape.
6. Die Seite gibt es auf Englisch (voreingestellt) und Deutsch. Umschalten unter **Einstellungen** oder ganz unten auf der Startseite.

Die Seite merkt sich die zuletzt gelesene Karte und die Sprache.

## Die Karten

Jede Karte gehört zu einer Etappe und einem Kilometer ab Etappenstart. Knapp zwei Drittel sind an einen Ort an der Strecke gebunden, der Rest füllt die Lücken dazwischen.

| Rubrik | Inhalt |
|---|---|
| Geschäft & Geld | Gründer, Firmen, Geschäftsideen, Pleiten |
| Köpfe | Persönlichkeiten und Originale |
| Orte | Was es mit einem Ort auf sich hat |
| Land & Leute | Alltag und Eigenheiten in Kanada und Alaska |
| Goldrausch | Klondike, Cariboo, Atlin, Nome |
| Die Straße | Bau und Geschichte des Alaska Highway und anderer Strecken |
| Tierwelt | wenig, aber ein bisschen |
| Kaffeepause | Tim Hortons |

**Zur Verlässlichkeit:** Die Fakten sind sorgfältig zusammengetragen, aber nicht einzeln gegen Quellen geprüft. Legenden sind mit „soll“ oder „angeblich“ gekennzeichnet. Einzelne Jahreszahlen oder Beträge können danebenliegen.

## Die Bilder

Jede Etappe hat ein eigenes Aquarell-Motiv, zum Beispiel die Hängebrücke über den Liard, den Schilderwald von Watson Lake oder den Denali. Die Bilder werden im Browser gezeichnet und sind keine Bilddateien.

- **Tageszeit:** Das Motiv erscheint als Morgen, Tag, Abend oder Nacht mit Mond und Sternen, je nachdem, wie hoch die Sonne gerade steht. Berechnet wird das aus Uhrzeit, Datum und Standort des Handys.
- **Ohne Standort:** Ist der Standort nicht bekannt, gelten Ort und Reisedatum der gerade angezeigten Karte, zusammen mit der Uhrzeit des Handys.
- **Mittsommer:** Im Norden wird es im Juni nicht richtig dunkel. Dort bleibt das Bild deshalb auch spät nachts beim Abend.
- **Variation:** Berge, Wald, Wolken und Sonnenstand sehen bei jeder Karte etwas anders aus.

## Dateien

| Datei | Zweck |
|---|---|
| `index.html` | Die ganze Seite: Karten, Route, Bilder und Schrift in einer Datei |
| `sw.js` | Hält die Seite für Strecken ohne Netz bereit |
| `icon.png` | Symbol für den Home-Bildschirm |
| `README.md` | Diese Beschreibung |
| `src/` | Quellen: Vorlage, Karten, Schrift, Build-Skript und Tests. `index.html` wird daraus erzeugt |
| `CLAUDE.md` | Kurzbeschreibung des Projekts für die Arbeit mit Claude |

## Technik

- Eine einzelne statische HTML-Seite, gehostet über GitHub Pages. Keine App, kein Konto, keine Werbung.
- Die Seite lädt nichts von fremden Servern. Die Schrift (Caveat, SIL Open Font License) ist eingebettet.
- Der Standort wird nur im Browser verarbeitet und nirgendwohin gesendet. Gespeichert werden lokal auf dem Gerät die zuletzt gelesene Karte, der letzte Standort und die Einstellungen.
- GPS braucht HTTPS und die Erlaubnis zur Ortung. Es funktioniert auch ohne Mobilfunknetz.
- Die Route ist aus groben Wegpunkten gebaut. Die Kilometerangabe kann deshalb um einige Kilometer abweichen.
- Auf Strecken, die mehrfach befahren werden (zum Beispiel Whitehorse–Jake’s Corner), entscheidet während der Reise das Datum, welche Etappe gemeint ist.

## Karten ändern

Die Karten stehen in `src/cards/*.txt`, eine Karte pro Zeile:

```
km|Rubrik|Titel|Text|Title|Text
```

Die letzten beiden Felder sind Titel und Text auf Englisch. Fehlen sie, zeigt die englische Seite die deutsche Fassung. Eine Zeile `L<Nummer>` eröffnet eine Etappe. `km` zählt ab Etappenstart; mit `~` statt einer Zahl legt das Build-Skript die Karte in die größte Lücke der Etappe. Die Rubrik ist ein Buchstabe: `b` Geschäft & Geld, `k` Köpfe, `o` Orte, `a` Land & Leute, `g` Goldrausch, `s` Die Straße, `n` Tierwelt, `c` Kaffeepause.

Danach neu bauen:

```
python3 src/build.py
```

Das schreibt `index.html` und `sw.js` neu und meldet unter anderem, wie viele Karten noch keine englische Fassung haben. `index.html` nicht von Hand bearbeiten. Die Etappen mit Datum, Länge und Wegpunkten stehen in `src/build.py` in der Liste `LEGS`.

---

Ein privates Bastelprojekt als Geschenk für eine Reise. Im selben Stil wie das [Klassik Hitster](https://github.com/ggruenthaler/klassik-hitster).
