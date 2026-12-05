# Xbox Save Transfer

Windows-Anwendung zum Herunterladen und Sichern von Xbox-Cloud-Spielständen, Ersetzen lokaler Dateien und Hochladen. Autor: [LotteWS](https://github.com/LotteWS).

## Verwendung

Benötigt Windows 10/11 x64, die Windows-Xbox-App und Microsoft Edge WebView2. Das portable Windows-Paket benötigt kein zusätzliches Python.

1. Das vollständige Windows-ZIP entpacken und `Xbox-Save-Transfer.exe` starten.
2. In der Xbox-App anmelden oder das Konto wechseln. Im Tool Konto und Spiele laden und die angezeigte Identität prüfen.
3. Ein Spiel wählen, es auf Konsole und PC vollständig beenden und die Cloud-Spielstände herunterladen.
4. Den Download-Ordner oder den Ordner für bearbeitbare Dateien öffnen. Das Originalbackup bleibt separat. Dateien unter `editable/` bearbeiten oder einzeln im Tool ersetzen.
5. Lokale Dateien aktualisieren, Container auswählen und den Upload prüfen. Konto, Spiel und Dateien vor der Bestätigung kontrollieren.

Vor dem Schreiben fordert das Tool die Cloud-Sperre an, sichert die aktuellen Cloud-Daten und prüft Versionskonflikte. Danach werden alle Dateien der ausgewählten Container zurückgelesen und geprüft. Unveränderte Referenzen bleiben erhalten. Mehrere Container bilden keine serverseitig atomare Transaktion. Nach einer Unterbrechung zuerst den letzten Upload nur lesend prüfen; das Backup vor dem Schreiben bleibt erhalten.

Der Wiederherstellungsmodus lädt die Dateien des geprüften Originalbackups in ausgewählte vorhandene Cloud-Container. Container oder Dateien werden nicht stillschweigend hinzugefügt oder gelöscht. Backups anderer Spiele oder Konten können nicht vermischt werden.

## Lokale Dateien

Jeder Download erhält einen Spiel-/Title-ID-Ordner und einen eigenen Zeitstempelordner. Die Oberfläche zeigt nur den aktuellen Satz. `backup.json` und `containers/` bewahren die Originale; `editable/` und `workspace.json` enthalten die bearbeitbaren Dateien und ihre Zuordnung. Der Export erstellt ein neues Zeitstempel-ZIP mit beiden Fassungen. Dieses ZIP kann erneut importiert werden. Ordnerschaltflächen öffnen die tatsächlichen Speicherorte; Importieren ist ein eigener Vorgang.

Standarddatenordner: `%LOCALAPPDATA%/Xbox-Save-Transfer`. Mit `--data-dir PFAD` ändern. Backups enthalten persönliche Spielstände und Kontokennungen und gehören nicht in öffentliche Repositorys.

## Kompatibilität

Für Xbox Connected Storage, soweit das aktuelle Konto darauf zugreifen darf. Spiele benötigen gültige SCID-, PFN- und Title-ID-Metadaten. Fehlende Angaben werden angezeigt und nicht geraten. Echte Metadaten lassen sich als JSON mit `name`, `title_id`, `scid` und `pfn` importieren. Eine optionale `xuid` muss dem bestätigten Konto entsprechen.

Spiele mit anderen Diensten, Zugriffsbeschränkungen, fehlenden Cloud-Daten oder einem nicht unterstützten Containerprotokoll können möglicherweise nicht übertragen werden. Keine Entschlüsselung von Spielformaten, Prüfung spielspezifischer Regeln oder Signierung für andere Konten. Eine erfolgreiche Rückleseprüfung bestätigt keinen Konsolentest in jedem Spiel. Zugangsdaten bleiben im nativen Authentifizierungsprozess der Xbox-App; das Tool fragt nicht nach dem Microsoft-Passwort.

## Erstellen und Lizenz

Python 3.10 x64 verwenden und `scripts/build.ps1` ausführen. Das Skript installiert die festgelegten Abhängigkeiten, kompiliert neu und erzeugt Windows- und Quellcode-ZIPs. Quellcode starten: Abhängigkeiten installieren und `python scripts/desktop_entry.py` ausführen.

GNU GPL v3, siehe [LICENSE](LICENSE). Lizenzen der mitgelieferten Abhängigkeiten: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) und `licenses/`. Kostenlose Software ohne kostenpflichtige Aktivierung. Kein offizielles Microsoft-Produkt; Xbox ist eine Marke des jeweiligen Rechteinhabers.
