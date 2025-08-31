# Projekt: YouTube Video Segmenter (yt-sc)

## 1) Projektanforderungen
- Funktionale Anforderungen
  - Eingabe einer YouTube-URL, Validierung der URL und Extraktion eines Transkripts mit Timestamps (bevorzugt DE, fallback EN)
  - Erstellen eines Segmentierungs-Skripts aus dem Transkript (aktuell: genau 1 Segment aus der Mitte)
  - Download des YouTube-Videos (yt-dlp), optionaler Fallback falls Download fehlschlägt
  - Verarbeitung/Schneiden des Videos anhand des Skripts (moviepy) und Bereitstellung des resultierenden Segments zum Download
  - Alternative: Direkter Datei-Upload eines Videos (optional inkl. Transkriptdatei .json/.srt/.vtt/.txt)
  - Session-Verwaltung, persistente Ablage temporärer Artefakte pro Session (Transcript, segments_info, Output)
  - REST-Endpunkte: /process, /segments/<session_id>, /download/<session_id>/<filename>, /cleanup, /upload_video, /direct_upload
  - Web-UI zur Steuerung (Bootstrap, Font Awesome), Progress-Anzeige, Fehler-/Hinweis-Meldungen
- Nicht-funktionale Anforderungen
  - Robustheit gegen fehlende Transkripte, YouTube-Download-Fehler, große Cookies/Sessions
  - Performantes und stabiles Schneiden (VideoFileClip, Threads, preset=ultrafast)
  - Logging (INFO/DEBUG/ERROR) zur Fehlersuche
  - Sicherheit: sichere Dateinamen (secure_filename), keine Secrets im Repo, Session Secret via ENV möglich
  - Portabilität (Windows/Unix), Pfadbehandlungen und temporäre Verzeichnisse

## 2) Beschreibung/Funktionalität
- Server (Flask)
  - index: Rendert UI
  - process: Validiert URL, extrahiert Transkript (YouTubeTranscriptApi), erzeugt segmentation_script.json, versucht Videodownload (yt-dlp). Bei Erfolg: schneidet Segment(e) mit moviepy; bei Fehlschlag: liefert Segmente nur als Metadaten und ermöglicht anschließenden Upload eines eigenen Videos
  - segments: Liefert segments_info für die aktive Session (aus Session oder temporärer Datei)
  - download: Stellt erzeugte Segmentdatei zum Download bereit
  - cleanup: Löscht temporäre/Output-Dateien der Session und räumt Session-Keys auf
  - upload_video: Nimmt Video entgegen und verarbeitet es mit zuvor erzeugtem Skript
  - direct_upload: Nimmt Video (und optional Transkript) entgegen, erzeugt Transkript/Skript und verarbeitet direkt
- Client (static/js/script.js)
  - Form-Handling (YouTube-URL, direkter Upload), Progress-Bar, Alerts, Ergebnisanzeige
  - Download einzelner Segmente, Cleanup, Reset der UI
- Video-/Transcript-Logik
  - youtube_utils: URL-Validierung, Video-ID-Extraktion, Transkript (DE→EN→auto), Download via yt-dlp mit robusten Optionen
  - video_processor: Erzeugt segmentation_script.json mit einem Ein-Segment-Plan (Mitte des Transkripts). process_video_segments lädt Video, schneidet Subclip, schreibt MP4, liefert Metadaten (Start, Ende, Dauer, Filename)
- Assets/Struktur
  - templates/index.html, static/css/style.css, static/js/script.js, static/output/<session_id>/, TEMP_DIR für Sessiondaten
  - archive/ enthält Beispieldaten (segments/*.mp4, subtitles/*.json) zu Demonstrations-/Testzwecken

## 3) Status/Todos
- Status (Stand Code)
  - Kernpfad YouTube→Transkript→Skript→Download/Upload→Schnitt: implementiert
  - UI/Interaktion vorhanden (Bootstrap), Alerts/Progress vorhanden
  - Fehlerbehandlung für fehlgeschlagenen Download implementiert, Upload-Fallback aktiv
  - Session/Temporärdatei-Handhabung vorhanden, Cookie-Größe berücksichtigt
- Offene Punkte/Todos
  - Mehrsegment-Schnitt: Derzeit nur 1 Segment (mittlerer Transkript-Block). Erweiterung auf sinnvolle Segmentierung (z.B. Pausen, Semantik, Länge) inkl. UI-Liste und Sammel-Download
  - Metadaten-Anzeige: text fehlt im segments_info des Backends; Frontend erwartet segment.text. segments_info um text ergänzen (aus Script übernehmen)
  - Stabilität/Resilienz: Bessere Fehler-/Edgecase-Handling bei leeren/kurzen Transkripten, sehr kurzen Videos, fehlerhaften Untertiteldateien
  - Performance: Caching für Transkripte, asynchrones Processing, Fortschritts-API statt reinem Client-Spinner
  - Security: Upload-Validierung (Dateityp/Größe), Ratenbegrenzung, CSRF, Content Security Policy für Frontend
  - Internationalisierung: Einheitliche Sprache in UI/Antworten (de/en), Konfigurierbare Locale
  - Tests: Unit-/Integrationstests für youtube_utils, video_processor, Flask-Routen; e2e mit Beispiel-Videos/Transkripten
  - Deployment: Dockerfile, Procfile/README mit Start/Laufzeit-Anforderungen (ffmpeg/moviepy Abhängigkeiten), Prod-Server (gunicorn)
  - UX: Besseres Progress/Status-Feedback, persistente Historie (optionale DB), Download-zip für mehrere Segmente
  - Accessibility: ARIA/Keyboard-Navigation
  - Logging/Monitoring: strukturierte Logs, Log-Level konfigurierbar, Sentry/ähnliches

## 4) Was noch zu tun ist (detailiert)
- Segmentierungslogik
  - Regeln implementieren: Segmentlänge (z.B. 15–60s), Zusammenfassen benachbarter Untertitel bis Max-Länge, Aufteilung an langen Pausen/Zeichen
  - segments_info mit text, start_time, end_time, duration, filename, transcript_indices
  - Frontend anpassen: Liste mehrerer Segmente, Einzelauswahl, „Alle herunterladen“ (ggf. Zip-Endpoint)
- Backend-Verbesserungen
  - /process: Asynchronisierung (RQ/Celery/Threading), Polling-Endpunkt /status/<session_id>
  - /download-all: Serverseitiges Zippen mehrerer Segmente
  - Robustere Untertitel-Parser für .srt/.vtt
  - Validierung/Rate-Limit/Uploadgrößen (MAX_CONTENT_LENGTH), MIME-Check
- Frontend
  - Fortschrittsanzeige mit realen Statuswerten, Fehler-Toast-Komponenten
  - Mehrsprachigkeit Toggle; konsistente Formulierungen
  - Drag&Drop Upload, Anzeige von Transkript-Snippets bei Segmenten
- Infrastruktur
  - Dockerfile + docker-compose (Python, ffmpeg, yt-dlp Abhängigkeiten), Prod-WSGI (gunicorn), Reverse Proxy Hinweise
  - CI (Lint/Typecheck/Test), Pre-commit Hooks (black/ruff/isort)
  - README mit Setup (python -m venv, pip install -r requirements.txt, env-Variablen), Startskripte, Troubleshooting
- Qualitätssicherung
  - Unit-Tests: extract_transcript (Sprach-Fallback, Fehlerfälle), download_youtube_video (Mock), create_segmentation_script (Grenzfälle), process_video_segments (Zeitkappung)
  - Integrationstests der Flask-Endpunkte (pytest + flask testing client)
  - Sample-Daten/Fixtures nutzen (archive/)

## 5) Fortschritt (0–100)
- Transkript-Extraktion: 80% (Basis + Sprach-Fallback vorhanden; Edgecases/Tests fehlen)
- Videodownload: 70% (robuste yt-dlp-Optionen; Fehler-Fallback ok; Tests/Telemetry fehlen)
- Segmentierung: 40% (nur 1 Segment aus Mitte; Regeln/Mehrsegment fehlen)
- Videoschnitt/Export: 70% (funktional; Performance/Fehler/Tests ausbaufähig)
- API/Server-Logik: 75% (Routen + Session/Fallback vorhanden; Async/Status fehlen)
- Frontend/UX: 65% (UI/Progress/Alerts vorhanden; Mehrsegment/Mehrsprachigkeit/Accessibility fehlen)
- Sicherheit/Validierung: 40% (Grundlagen vorhanden; Upload-/Raten-/CSRF-Härtung fehlt)
- Tests/CI/Docs/Deploy: 25% (kaum vorhanden)

Gesamter Fortschritt (gewichteter Eindruck): 60%
