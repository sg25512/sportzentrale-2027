# Persönliche Sportzentrale

[Sportzentrale](https://sg25512.github.io/sportzentrale-2027/) · [Kalenderabonnement](https://sg25512.github.io/sportzentrale-2027/sportkalender.ics)

Öffentliche Sportquellen liefern Termine, bekannte Uhrzeiten, Veranstaltungsinformationen und Quellenlinks. Unbekannte Uhrzeiten werden ganztägig angezeigt. Favoriten sind mit einem Stern markiert. Der Kalender enthält Favoriten und ausgewählte Highlights; die Website zeigt den größeren Datenbestand.

## Automatischer Betrieb

GitHub Actions aktualisiert die Daten täglich um 03:37 und 15:37 UTC. Keine KI, keine TV-Recherche, keine kostenpflichtigen APIs und keine ChatGPT-Aufgaben. Das öffentliche Repository verwendet Standard-Runner. Das iPhone bestimmt sein eigenes Abrufintervall.

```sh
python3 scripts/refresh.py
python3 scripts/bulletin.py
python3 scripts/update_calendar.py
python3 scripts/check.py
```

Der Workflow veröffentlicht Website und Kalender und prüft die öffentlich erreichbaren Dateien. PDF-Quellen benötigen pdftotext.

## Grenzen

Die Abdeckung ist teilweise. Quellenlinks können auch allgemeine Spielpläne sein; nicht alle Veranstaltungsdetails sind veröffentlicht oder unabhängig geprüft. Bei Abruffehlern bleiben vorhandene Termine erhalten. Ein fehlender Quelleneintrag beweist keine Absage.

[Abdeckung](data/coverage.json) · [Quellenstatus](data/sources.json) · [Redaktionelle Termine](data/curated.json) · [Workflow-Läufe](https://github.com/sg25512/sportzentrale-2027/actions)
