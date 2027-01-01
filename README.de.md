# Xbox Save Transfer

**Tool zum Herunterladen, Bearbeiten und Hochladen von Xbox-Spielständen.**

[简体中文](README.md) · [English](README.en.md)

![Xbox Save Transfer Mark 2 · Xbox-Spielstände aus der Cloud laden, bearbeiten, sichern, wiederherstellen und hochladen](images/mark2/de-cover.jpg)

**Auf einer handelsüblichen Xbox Series X erfolgreich getestet.** Ein Spielstand von *Grand Theft Auto VI* (GTA VI) wurde aus der Xbox-Cloud heruntergeladen, mit einem externen Editor bearbeitet, wieder hochgeladen und anschließend auf der Konsole geladen. Das Bankguthaben wurde von **94.061 $ auf genau 500.000 $** geändert. Der neue Betrag war im Spiel zu sehen.

Dafür genügen eine handelsübliche Xbox und ein Windows-PC. Ein Umbau der Konsole oder ein Entwicklerkit ist nicht erforderlich.

**⚠️ Kostenloser Download. Weder Privatnachrichten noch das Folgen eines Kontos, der Beitritt zu einer Gruppe, Zahlungen oder Aktivierungscodes sind erforderlich. Wer solche Bedingungen stellt, ist kein offizieller Vertriebskanal dieses Projekts.**

[**Mark 2 herunterladen · Windows x64-Installationsprogramm**](https://github.com/LotteWS/Xbox-Save-Transfer/releases/download/Mark2/Xbox-Save-Transfer-Mark2-setup.exe) · [**Portable ZIP-Datei**](https://github.com/LotteWS/Xbox-Save-Transfer/releases/download/Mark2/Xbox-Save-Transfer-Mark2-Portable-x64.zip) · [Versionshinweise](https://github.com/LotteWS/Xbox-Save-Transfer/releases/tag/Mark2) · [Quellcode](https://github.com/LotteWS/Xbox-Save-Transfer/archive/refs/tags/Mark2.zip)

## Funktionen

### Einzelne Spielstände herunterladen

In diesem Beispiel zeigt GTA VI 18 Cloud-Einträge an, darunter manuelle Spielstände, der automatische Spielstand und Spieleinstellungen. Um nur den automatischen Spielstand zu laden, markiere **Automatischer Spielstand** und klicke auf **Auswahl laden**.

![In der Liste von GTA VI ist nur der automatische Spielstand ausgewählt](images/mark2/de-picker.jpg)

### Cloud-Spielstände und lokale Sicherungen in der Bibliothek

Unter jedem Cover steht die Anzahl der Cloud-Spielstände und lokalen Sicherungen. In dieser Bibliothek hat Forza Horizon 4 beispielsweise 225 Cloud-Einträge und GTA VI 18. Für beide Spiele gibt es jeweils eine lokale Sicherung.

In der **Bibliothek** kannst du nach Sicherungs-, Download- oder Upload-Datum sortieren. Mit dem Herz auf der Spielseite fügst du ein Spiel zur **Aufgabenliste** hinzu. Der **Verlauf** auf der Startseite zeigt die letzte Aktion pro Spiel.

![Cloud-Spielstände, Sicherungen und Aufgabenliste in der Bibliothek](images/mark2/de-library.jpg)

### Dateien in einer lokalen Kopie bearbeiten oder ersetzen

Der automatische Spielstand von GTA VI enthält hier zwei Dateien, `Save Game Data` und `Save Game Header`. Du kannst sie einzeln ersetzen. Wenn du einen externen Editor verwendest, speichere die Datei im Arbeitsordner und klicke anschließend auf **Aktualisieren**.

![Die beiden Dateien des automatischen Spielstands von GTA VI](images/mark2/de-files.jpg)

### Experimentelle Funktionen

- Einzelne oder alle Cloud-Spielstände eines Spiels löschen.
- Leere Container erstellen und ausgewählte Container löschen.
- Die Ordnerstruktur der Spielstände ansehen.
- Eine Datei, einen Containerordner oder mehrere Container hochladen.
- Eine lokale Datei per Datei-ID außerhalb eines Containers hochladen.
- Die letzten zehn Löschungen einzeln rückgängig machen.

## Praxistest

**GTA VI auf der Xbox Series X.** Der bearbeitete Spielstand wurde in die Cloud hochgeladen und auf der Konsole erfolgreich geladen.

![GTA VI auf der Xbox Series X mit einem Bankguthaben von 500.000 $](images/gta-vi-xbox-series-x-500000.webp)

**Für andere Xbox-Spiele steht der Konsolentest noch aus.** Die Übertragung nutzt Xbox Connected Storage. Welche Spielstände verfügbar sind, hängt vom Speicherdienst, den Kontoberechtigungen und der Datenstruktur ab.

Spiele mit anderen Diensten, Zugriffsbeschränkungen, fehlenden Cloud-Daten oder einem nicht unterstützten Containerprotokoll können möglicherweise nicht übertragen werden. Keine Entschlüsselung von Spielformaten, Prüfung spielspezifischer Regeln oder Signierung für andere Konten. Eine erfolgreiche Rückleseprüfung bestätigt keinen Konsolentest in jedem Spiel. Zugangsdaten bleiben im nativen Authentifizierungsprozess der Xbox-App; das Tool fragt nicht nach dem Microsoft-Passwort.

## Download und Verwendung

### Paket auswählen

- [**Installation**](https://github.com/LotteWS/Xbox-Save-Transfer/releases/download/Mark2/Xbox-Save-Transfer-Mark2-setup.exe) — Starte `Xbox-Save-Transfer-Mark2-setup.exe`, wähle den Installationsordner und bei Bedarf eine Desktopverknüpfung. Du findest die App anschließend im Startmenü.
- [**Portable Version**](https://github.com/LotteWS/Xbox-Save-Transfer/releases/download/Mark2/Xbox-Save-Transfer-Mark2-Portable-x64.zip) — Entpacke `Xbox-Save-Transfer-Mark2-Portable-x64.zip` vollständig und starte `Xbox-Save-Transfer.exe` im entpackten Ordner.

Benötigt Windows 10/11 x64, die Windows-Xbox-App und Microsoft Edge WebView2. Das portable Windows-Paket benötigt kein zusätzliches Python.

### Erster Start und Spieleliste

Melde dich in der Xbox-App für Windows an. Öffne Xbox Save Transfer und klicke oben rechts auf dein Profilbild, um das Konto zu prüfen. Beim ersten Start siehst du unter **Abgerufen** nur eine Karte. Klicke auf **Jetzt abrufen**, um die Spieleliste zu laden.

![Beim ersten Start auf der Startseite auf Jetzt abrufen klicken](images/mark2/de-start.jpg)

Klicke unter **Abgerufen** auf ein Cover, markiere die gewünschten Spielstände und klicke auf **Auswahl laden**. Öffne die lokale Kopie anschließend unter **Aktionen**. Der **Verlauf** zeigt für jedes Spiel die letzte Aktion an.

![Die Startseite zeigt die Spiele unter Abgerufen und die lokalen Kopien unter Aktionen](images/mark2/de-home.jpg)

Du kannst auch ein Spiel in der **Bibliothek** öffnen und auf **Spielstände** klicken. Auf der Spielseite kannst du außerdem Sicherungen ansehen und importieren.

![Spielstände auswählen und Sicherungen auf der Seite von GTA VI öffnen](images/mark2/de-detail.jpg)

### Weitere Spielstände laden und das Ergebnis prüfen

Klicke im selben Durchgang auf **Zur Liste**. Der Eintrag **Automatischer Spielstand** bleibt markiert und trägt den Hinweis **Heruntergeladen**. Das Kontrollkästchen ist gesperrt. Wählst du jetzt **Manueller Spielstand 15** aus, zeigt die Schaltfläche **Auswahl laden (1)** an. Nur dieser Spielstand wird nachgeladen.

![Der automatische Spielstand ist gesperrt und nur der manuelle Spielstand 15 kommt hinzu](images/mark2/de-append.jpg)

Beide Spielstände landen im selben Download. Wähle links einen Speicherplatz aus, um seine Dateien zu sehen. Rechts kannst du eine Sicherung anlegen, den Ordner öffnen oder den Download als ZIP exportieren.

![Manueller Spielstand 15 und automatischer Spielstand im aktuellen Download](images/mark2/de-batch.jpg)

Klicke oben rechts auf die Glocke und öffne eine Benachrichtigung. Hier wurde ein Container nachgeladen, sodass der Download jetzt zwei Container umfasst. Mit **Diagnose kopieren** kannst du die Details in einen Fehlerbericht übernehmen.

![Download-Ergebnis mit Spiel, Anzahl der Container, Datei und Diagnose kopieren](images/mark2/de-inbox.jpg)

### Lokale Kopie bearbeiten oder eine Datei ersetzen

Klicke auf **Bearbeiten** und wähle eine Datei. Der integrierte Editor öffnet UTF-8-Text und Binärdateien bis 2 MiB. Binärdaten erscheinen in der Hexadezimalansicht. Klicke auf **Kopie speichern**. Für externe Editoren wähle **Arbeitsordner öffnen** und nach dem Speichern **Aktualisieren**.

Für eine bereits bearbeitete Datei wählst du **Datei einsetzen**. Als Quelle stehen eine einzelne Datei, ein Ordner, ein ZIP-Archiv oder **Dateien im Satz** zur Auswahl. Wähle links die Quelle und prüfe rechts **Zielspielstand** und **Zieldatei**. Wenn die Datei zum Speicherplatz passt, klicke auf **Einsetzen → Ersetzen**, um die lokale Arbeitskopie zu aktualisieren.

![Links die Quelldatei und rechts die Auswahl von Zielspielstand und Zieldatei](images/mark2/de-replace.jpg)

### Änderungen prüfen und hochladen

Beende das Spiel vor dem Hochladen sowohl auf der Konsole als auch auf dem PC und warte, bis die Cloud-Synchronisierung abgeschlossen ist. Eine laufende Spielsitzung wird sofort getrennt. Dabei können temporäre automatische Spielstände oder ungespeicherte Fortschritte verloren gehen. Bewahre die Originalsicherung auf.

Klicke auf **Änderungen senden**, markiere die gewünschten Spielstände und öffne die **Vorschau**. Hier hat sich im automatischen Spielstand von GTA VI nur `Save Game Data` geändert. Prüfe Spiel, Konto, Speicherplatz und Dateien, bevor du auf **Bestätigen · Senden** klickst.

![Vorschau mit der geänderten Datei des automatischen Spielstands und ihrer Größe](images/mark2/de-send.jpg)

Vor dem Schreiben fordert das Tool die Cloud-Sperre an, sichert die aktuellen Cloud-Daten und prüft Versionskonflikte. Danach werden alle Dateien der ausgewählten Container zurückgelesen und geprüft. Unveränderte Referenzen bleiben erhalten. Mehrere Container bilden keine serverseitig atomare Transaktion. Nach einer Unterbrechung zuerst den letzten Upload nur lesend prüfen; das Backup vor dem Schreiben bleibt erhalten.

Die Prüfung der einzelnen Speicherplätze findest du in Mark 2 unter **Weitere Optionen → Letzten Schreibvorgang nur prüfen**.

### Sichern, exportieren und wiederherstellen

Öffne einen lokalen Spielstand und klicke auf **Sichern**. Unter **Letzte Sicherungen** siehst du je Spiel die neueste Sicherung, beginnend mit der zuletzt erstellten. **Alle Sicherungen** zeigt sämtliche Einträge. Mit **ZIP exportieren** nimmst du eine vollständige Sicherung mit. Melde dich auf dem anderen PC mit demselben Konto an, öffne das Spiel und wähle unter **Sicherungen** den Eintrag **ZIP importieren** oder **Ordner importieren**. Beim Import einer Sicherung aus Mark 1 legt Mark 2 eine separate Kopie an.

![Letzte Sicherungen mit Spiel und Datum](images/mark2/de-backups.jpg)

Wähle im aktuellen Download **Weitere Optionen → Andere Sicherung wiederherstellen**. Wähle die Sicherung und die Speicherplätze aus und öffne die **Vorschau**. Prüfe die Dateien und klicke auf **Bestätigen · Wiederherstellen**, um die aufgeführten Dateien in der Cloud zu ersetzen. Nach einem Upload steht in der zurückgelesenen Sicherung **Letzten Upload rückgängig machen** zur Verfügung.

![Die Vorschau zeigt die Datei des automatischen Spielstands, die aus der Sicherung übernommen wird](images/mark2/de-restore.jpg)

### Speicherort ändern

Klicke unter **Einstellungen → Spiele und Spielstände → Sicherungen und Speicher** auf **Ordner ändern**. Neue Downloads und Sicherungen landen im neuen Ordner. Vorhandene Sicherungen bleiben über die Liste erreichbar. Weitere Dateien für den aktuellen Download landen im bisherigen Ordner.

![Den Sicherungsordner ändern oder öffnen](images/mark2/de-storage.jpg)

### Lokale Spielstände öffnen

Öffne unter **Spielstandtools → Lokale Spielstände bearbeiten** eine Datei, einen Ordner oder ein ZIP-Archiv. Wähle die gewünschte Datei aus und speichere sie nach dem Bearbeiten unter einem neuen Namen.

![Lokale Spielstände bearbeiten und Sicherungen in den Spielstandtools verwalten](images/mark2/de-tools.jpg)

### Sprache wählen oder Übersetzung hinzufügen

Unter **Einstellungen → App → Sprache und Region** stehen 简体中文, Deutsch und English zur Auswahl. **Sprache hinzufügen** am Ende der Liste öffnet eine Vorlage. Speichere die Datei im Ordner aus der ersten Zeile und starte die App neu, um die neue Sprache auszuwählen.

![Sprache hinzufügen am Ende der Sprachenliste](images/mark2/de-language.jpg)

Standarddatenordner: `%LOCALAPPDATA%/Xbox-Save-Transfer`. Mit `--data-dir PFAD` ändern. Backups enthalten persönliche Spielstände und Kontokennungen und gehören nicht in öffentliche Repositorys.

## Erstellen und Lizenz

Verwende Python 3.10 x64 und führe die folgenden Befehle im Projektverzeichnis aus. Für das Installationsprogramm wird [Inno Setup 7](https://jrsoftware.org/inno-setup/downloads) benötigt. Nimm `ISCC.exe` in den PATH auf. Für die portable Version allein ergänze den letzten Befehl um `--portable-only`.

```powershell
python -m pip install -r requirements-dev.txt
python main.py
python tools/build.py
```

Die Pakete liegen in `dist\Mark 2`.

GNU GPL v3, siehe [LICENSE](LICENSE). Lizenzen der mitgelieferten Abhängigkeiten: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) und `licenses/`. Kostenlose Software ohne kostenpflichtige Aktivierung. Kein offizielles Microsoft-Produkt; Xbox ist eine Marke des jeweiligen Rechteinhabers.

### Kostenlose Software und sichere Downloads

**Xbox Save Transfer ist vollständig kostenlos. Es gibt weder eine kostenpflichtige Version noch kostenpflichtige Aktivierungscodes oder autorisierte Anbieter für eine kostenpflichtige Freischaltung.**

**Die offiziellen Versionen stehen direkt im GitHub-Repository und auf der Releases-Seite dieses Projekts kostenlos zum Download bereit. Du musst niemandem schreiben, keinem Konto folgen, keiner Gruppe beitreten und keine zusätzlichen Aufgaben erfüllen.**

**Wer den Download an eine Privatnachricht, das Folgen eines Kontos, einen Gruppenbeitritt, eine Zahlung, den Kauf eines Installationspakets oder einen exklusiven Zugang knüpft, ist kein offizieller Vertriebskanal.**

Das Projekt duldet weder den Verkauf unter falschem Namen noch erfundene Lizenzen, Aktivierungsgebühren oder manipulierte Versionen mit Viren, Trojanern, Programmen zum Diebstahl von Zugangsdaten oder anderer Schadsoftware.

**Zahle weder angeblichen Vertriebspartnern noch vermeintlichen Supportmitarbeitern oder Insidern Geld. Gib ihnen niemals deine Microsoft-Zugangsdaten, Passwörter oder Bestätigungscodes.**

Beziehe offizielle Versionen ausschließlich aus dem GitHub-Repository des Projekts. Achte auf irreführende Werbung, kostenpflichtige Downloadportale, weiterverkaufte Dateien, gefälschte Websites und Installationsprogramme unbekannter Herkunft.

Die von der [GPL-3.0](LICENSE) gewährten Rechte bleiben von diesen Hinweisen unberührt. Xbox Save Transfer ist kein offizielles Microsoft-Produkt.

### Wiederverwendung von Code und Quellenangabe

**Bleibt eine bestehende Version unverändert oder werden nur andere Funktionen aktualisiert, musst du keine Quellenangabe nachtragen.**

Wenn du Code aus diesem Projekt neu einbindest oder änderst, ist die Quellenangabe nur erforderlich, wenn **mindestens eine** der folgenden Bedingungen erfüllt ist:

- Der Code stammt aus **Mark 2 oder einer späteren Version**.
- Du bindest den Code **am oder nach dem 1. Januar 2027** ein oder änderst ihn ab diesem Datum. Das gilt auch für Code aus Mark 1.

Verlinke [Xbox Save Transfer von LotteWS](https://github.com/LotteWS/Xbox-Save-Transfer) auf der Seite oder im Bereich der jeweiligen Funktion. Damit der Hinweis zum Design deiner Oberfläche passt, kannst du ihn dort frei platzieren. Ein kleiner, gut lesbarer Link in einer Ecke oder in der Fußzeile genügt. Einzelheiten findest du in [NOTICE](NOTICE).
