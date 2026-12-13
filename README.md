# PhotoSort

Sortiert, kategorisiert und kuratiert Urlaubsfotos, die auf einer [OpenCloud](https://opencloud.eu)-Instanz liegen. Fotos werden projektbasiert organisiert (z.B. "Costa Rica"), können manuell bewertet werden (Favorit / Album-würdig / Verwerfen) oder per Hybrid-KI (lokale Heuristiken + optionale Cloud-Bewertung) automatisch für ein Album vorgeschlagen werden. Ausgewählte Fotos werden zurück nach OpenCloud exportiert.

Web-App, installierbar als PWA, gehostet per Docker Compose auf einem Homeserver.

## Wie dieses Projekt entwickelt wird

PhotoSort wird vollständig von KI (Claude Code) entwickelt. Die Rolle des Menschen ist die des Stakeholders: Anforderungen, Ideen und Bugs werden im Dialog oder über GitHub Issues beschrieben; die KI klärt Unklarheiten per Rückfrage, arbeitet testgetrieben und dokumentiert Entscheidungen. Eine ausführliche Beschreibung des Agenten-Teams und des Workflows steht unter [`docs/ai-workflow.md`](./docs/ai-workflow.md); die verbindlichen Regeln selbst in [`CLAUDE.md`](./CLAUDE.md), die fachlichen und technischen Spezifikationen unter [`specs/`](./specs/README.md).

## Loslegen

Anleitung zum lokalen Entwickeln und Ausprobieren (inkl. Demo-Stack ohne echten OpenCloud-Server und dem Prüfstack für die browsergestützte Oberflächenprüfung) steht unter [`docs/setup.md`](./docs/setup.md). Für die optionale Cloud-Sehenswürdigkeit-Erkennung wird zusätzlich ein API-Key für den gewählten Cloud-Provider benötigt (`ANTHROPIC_API_KEY`, Default, oder wahlweise `MISTRAL_API_KEY` über `LANDMARK_PROVIDER=mistral`), sobald die Einwilligung dafür in einem Projekt aktiviert wird (Details ebenfalls in `docs/setup.md`).

Wer die Instanz selbst betreibt: Sicherung und Wiederherstellung der Datenbank sowie der Umzug auf PostgreSQL 18 stehen unter [`docs/betrieb.md`](./docs/betrieb.md).

Optional läuft zusätzlich **Eye** (Desert Ant Labs) als dritte Laufwahl neben „Cloud" und „nur lokal": ein lokaler Bildmodell-Dienst für Motivstärken, Dokumentausschluss, Albumtauglichkeit und Feinlabels, ohne Cloud-Anbieter und ohne Kosten je Bild. Er ist standardmäßig abgeschaltet, liegt hinter dem Compose-Profil `eye`, seine Gewichte werden nie eingecheckt; der Einrichtungsschritt steht in `docs/setup.md` (Abschnitt „Eye").

## Projektstruktur

| Pfad | Inhalt |
|---|---|
| [`docs/`](./docs/) | Aufbereitete Dokumentation: [Setup](./docs/setup.md), [Betrieb: Sicherung, Wiederherstellung, Umzug](./docs/betrieb.md), [Architektur](./docs/architecture.md), [AI-Workflow](./docs/ai-workflow.md) |
| `specs/` | Architektur, Entscheidungen (ADRs), Feature-Spezifikationen |
| `backend/` | FastAPI-Backend + Worker (Foto-Verarbeitung, KI-Scoring) |
| `eye/` | Eye-Sidecar (Node, Desert Ant Labs): lokaler Bildmodell-Dienst für die dritte Laufwahl, eigenständiges Paket hinter dem Compose-Profil `eye` |
| `frontend/` | React/Vite PWA |
| `scripts/` | Eigenständiges Dev-/Demo-Tooling (z.B. `seed-opencloud-demo.py`), außerhalb der Produktiv-Codebasis |
| `e2e/` | Browsergestützte Oberflächenprüfung (Playwright/Chromium) gegen den lokal laufenden Prüfstack — eigenständiges Paket, außerhalb der Produktiv-Codebasis |
| `.github/` | Issue-/PR-Templates, CI |

## Status

Frühe Aufbauphase. Siehe [`specs/features/`](./specs/features) für den aktuellen Stand der geplanten Features.
