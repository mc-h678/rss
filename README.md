# RSS-Feed: EXPRESS.de – 1. FC Köln

Dieses kleine Skript erzeugt einen inoffiziellen RSS-Feed aus der öffentlichen
Themenseite von EXPRESS.de. Es übernimmt nur Überschrift, Link, Datum,
Kurzbeschreibung und Vorschaubild. Die Artikel selbst bleiben bei EXPRESS.de.

## Einmal lokal ausführen

Voraussetzung: Python 3.9 oder neuer. Weitere Pakete sind nicht nötig.

```bash
python express_fc_rss.py
```

Danach liegt der Feed in `rss.xml`. Zum Abonnieren im RSS-Reader braucht die
Datei eine per HTTPS erreichbare Adresse.

## Kostenlose Feed-URL mit GitHub Pages

1. Ein neues GitHub-Repository anlegen und den Inhalt dieses Ordners hochladen.
2. Unter **Settings → Actions → General → Workflow permissions** die Option
   **Read and write permissions** aktivieren.
3. Unter **Settings → Pages → Build and deployment** als Quelle
   **Deploy from a branch**, Branch **main** und Ordner **/(root)** wählen.
4. Unter **Actions** den Workflow **RSS aktualisieren** einmal manuell starten.

Danach lautet die Feed-Adresse in der Regel:

```text
https://DEIN-GITHUB-NAME.github.io/REPOSITORY-NAME/rss.xml
```

Der Workflow prüft alle 30 Minuten auf neue Beiträge. Durch den Cache werden
bereits bekannte Artikelseiten nicht erneut abgerufen. Wenn sich nichts ändert,
wird auch kein neuer Commit erzeugt.

## Optional: korrekte Selbst-URL im Feed

Im Workflow kann der Aufruf so ergänzt werden:

```bash
python express_fc_rss.py --feed-url "https://DEIN-GITHUB-NAME.github.io/REPOSITORY-NAME/rss.xml"
```

## Hinweise

- Nur für den privaten, nichtkommerziellen Gebrauch gedacht.
- Der Feed ist technisch unabhängig von EXPRESS.de und nicht offiziell.
- Bei einer Änderung der EXPRESS-Seitenstruktur muss der Parser eventuell
  angepasst werden.
- GitHub Pages ist öffentlich. Wer die Feed-Datei wirklich geheim halten will,
  sollte sie auf einem privaten Server oder NAS mit Zugriffsschutz ausliefern.
