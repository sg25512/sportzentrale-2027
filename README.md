# Persönliche Sportzentrale

[Sportzentrale öffnen](https://sg25512.github.io/sportzentrale-2027/) · [Bestehendes Kalenderabonnement](https://sg25512.github.io/sportzentrale-2027/sportkalender.ics)

Die Website und der Kalender verwenden dieselben Ereignisse. Favoriten sind mit einem Stern gekennzeichnet. Die Oberfläche zeigt deutsche Uhrzeiten. Ganztägige Einträge können bestätigte Veranstaltungstage, ganze Wochenenden oder vorläufige Spieltage sein. Ein fehlender Sender bedeutet, dass für das jeweilige Land kein einzelner Programmbeleg vorliegt.

## Datenstand und Nachweise

- [Aktuelle Abdeckung für alle 47 Bereiche](data/coverage.json) mit Feldern für gespeicherte und verifizierte Datensätze, fehlende Zeiten, Orte, Teilnehmer und TV-Länder. Die Summe der Bereichszahlen enthält Überschneidungen. Die Gesamtzahl der weltweit veröffentlichten Einzeltermine ist offen.
- [Quellenabrufe](data/sources.json) mit letztem Versuch, Erfolg, Trefferzahl vor Zeitfilterung und Fehlern. Die Zeit der letzten Datenänderung steht im Ereignis. Ein alter Abruf kann einen inzwischen geänderten Spielplan enthalten.
- [Prüfung der 136 Alteinträge](data/bestandspruefung.json) und [vollständige ursprüngliche Fassung](https://github.com/sg25512/sportzentrale-2027/tree/sicherung/bestand-20261210-204ebd9).
- [Redaktionell übernommene Termine](data/curated.json) enthalten Quellen und Prüfdatum. Diese Quellen benötigen eine erneute inhaltliche Prüfung auf Änderungen. Ein rein erfolgreicher HTTP-Abruf bestätigt keinen Inhalt.

## Betrieb und Prüfung

Der Workflow ist auf 03:37 und 15:37 UTC eingestellt. Er verwendet öffentliche Quellen und einen Standard-Linux-Runner. Für PDF-Spielpläne wird das quelloffene pdftotext benötigt. Die Quelladapter lesen NBA-Saison-PDF und Tagespläne, LaLiga, Juventus, TFF, UEFA-Qualifikationen, Formel-1-Einzelsessions, MotoGP, NASCAR, IndyCar, WRC, World Athletics und UFC. Fehler einzelner Adapter lassen vorher gespeicherte zukünftige Termine bestehen. Ein verschwundener Eintrag allein beweist keine Absage. Explizite Statusinformationen werden abhängig vom Adapter verarbeitet.

Lokal in dieser Reihenfolge ausführbar:

```sh
python3 scripts/refresh.py
python3 scripts/bulletin.py
python3 scripts/update_calendar.py
python3 scripts/check.py
```

Der Workflow stellt ein Pages-Artefakt direkt bereit und vergleicht danach Website, Datenbank und Feed mit der öffentlichen Adresse. Der Status jedes Laufs ist unter [GitHub Actions](https://github.com/sg25512/sportzentrale-2027/actions) einsehbar. Das Abrufintervall des bestehenden iPhone-Abos bestimmt der Kalenderclient.

## Kosten

Kostenpflichtige APIs, zusätzliche Konten, private Kalender und zusätzliche ChatGPT-Aufgaben werden für die Anwendung nicht benötigt. Der Workflow ist für das öffentliche Repository und Standard-Runner konfiguriert. Pages-Artefakte haben eine kurze Aufbewahrung. Tarifänderungen und eine spätere Umstellung des Repositorys auf privat bedürfen einer erneuten Prüfung. [GitHub Actions – Abrechnung](https://docs.github.com/en/actions/concepts/billing-and-usage)

## Verbleibende Arbeiten

Die Abdeckung ist teilweise. Pro Wettkampf fehlen insbesondere deutsche, türkische und britische TV-Programmbelege, Übertragungsbeginn, Zugangstarif, Teilnehmerlisten, Sportstätten und Endzeiten. NBA-Saison-PDFs bilden den Veröffentlichungsstand ab. Die Tagespläne prüfen einen kürzeren Zeitraum erneut. Nationale Pokale und Freundschaftsspiele, weitere NBA-Phasen, Olympia-Einzelsessions, Rallye-Wertungsprüfungen, weitere Motorradsessions sowie Box- und MMA-Kampfkarten brauchen weitere Einzelquellen. Für UFC-Einzelkämpfe fehlt häufig die eigene Startzeit. Der Kalender weist sie ganztägig aus. Für Sportarten mit fehlendem Adapter müssen Veranstalter-Spielpläne auf bestätigte Daten geprüft und als belegte Datensätze ergänzt werden. Der Qualitätsbericht führt offene Bereiche ausdrücklich auf. Kalenderaktualisierungen auf einem privaten iPhone lassen sich serverseitig nicht beobachten.
