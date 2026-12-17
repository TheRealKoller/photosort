# Changelog

## [0.59.0](https://github.com/TheRealKoller/photosort/compare/v0.58.0...v0.59.0) (2026-12-17)


### Features

* **album-entwurf:** Tag abschließen ohne Scrollen (Spec 0688) ([#690](https://github.com/TheRealKoller/photosort/issues/690)) ([e168c86](https://github.com/TheRealKoller/photosort/commit/e168c864bdfcd89e73113e1da966e0664f31f9ef))
* **claude:** Lokale Docker-Läufe von Agenten im eigenen Arbeitsbaum (Spec 0686) ([#694](https://github.com/TheRealKoller/photosort/issues/694)) ([0c0efc4](https://github.com/TheRealKoller/photosort/commit/0c0efc4e5761d208f7ffdad2f3e4ee22afd46d79))
* **personen:** beliebig viele Personen benennen und fürs Album markieren (Spec 0689) ([#695](https://github.com/TheRealKoller/photosort/issues/695)) ([bc4af0f](https://github.com/TheRealKoller/photosort/commit/bc4af0fdd6f3c7d6d5be7ff217acf09fc45b7ac2))
* **personen:** beliebig viele Personen benennen und fürs Album markieren (Spec 0689) ([#695](https://github.com/TheRealKoller/photosort/issues/695)) ([5797e83](https://github.com/TheRealKoller/photosort/commit/5797e832e3f73ef8ef077f7703b3dcd5423efb82))
* **sicherung:** tägliche automatische, geprüfte Sicherung der Datenbank (Spec 0685) ([#692](https://github.com/TheRealKoller/photosort/issues/692)) ([8ebf4c2](https://github.com/TheRealKoller/photosort/commit/8ebf4c2556abec3c9179cc1f99fec0b37c0ec639))


### Bug Fixes

* **claude:** Copilot-Review an Anforderungsereignis statt reviewRequests erkennen (Spec 0366) ([#696](https://github.com/TheRealKoller/photosort/issues/696)) ([2f8eb39](https://github.com/TheRealKoller/photosort/commit/2f8eb39d82b1902f53c7074afbd78131a5048bc4))
* **fotodetail:** Direktlink findet Fotos jenseits der ersten 60 (Spec 0614) ([#693](https://github.com/TheRealKoller/photosort/issues/693)) ([27962f8](https://github.com/TheRealKoller/photosort/commit/27962f8b590cce50ba3b959ac25a9e742512c879))
* **frontend:** Dependabot-Alerts zu vite, glob, minimatch und semver beheben ([#700](https://github.com/TheRealKoller/photosort/issues/700)) ([f71b599](https://github.com/TheRealKoller/photosort/commit/f71b5999af5cbb3293b11ffbeddb5562ea43c00e))

## [0.58.0](https://github.com/TheRealKoller/photosort/compare/v0.57.0...v0.58.0) (2026-12-13)


### Features

* Datenbank auf PostgreSQL 18 mit Sicherungs- und Umzugsanleitung (Spec 0684) ([#687](https://github.com/TheRealKoller/photosort/issues/687)) ([7483179](https://github.com/TheRealKoller/photosort/commit/74831790310e474b9c66b60f5fa0aa0e4666a19e))


### Bug Fixes

* **backend:** HEIC-Dekodierung auf pillow-heif 1.9.0 mit libheif 1.23.7 anheben (Spec 0630) ([#681](https://github.com/TheRealKoller/photosort/issues/681)) ([c2e7641](https://github.com/TheRealKoller/photosort/commit/c2e7641b4b80118dd6328bda64d200ef34be4dc2))

## [0.57.0](https://github.com/TheRealKoller/photosort/compare/v0.56.0...v0.57.0) (2026-12-03)


### Features

* **export:** Endauswahl in Tagesordnern chronologisch benannt exportieren (Spec 0601) ([#677](https://github.com/TheRealKoller/photosort/issues/677)) ([bc68a0d](https://github.com/TheRealKoller/photosort/commit/bc68a0df5305c190192ed78e5eb55ac32b36d7ad))
* RAW-Partner beim Export der Endauswahl mitnehmen (Spec 0600) ([#679](https://github.com/TheRealKoller/photosort/issues/679)) ([2439177](https://github.com/TheRealKoller/photosort/commit/2439177ea5aa0d2fe1bd355a7733d9a5afc51da0))
* Tagesstand des Album-Entwurfs je Person und Kalendertag (Spec 0659) ([#674](https://github.com/TheRealKoller/photosort/issues/674)) ([3f1c860](https://github.com/TheRealKoller/photosort/commit/3f1c860cf48ad768a0250f42ed66a09489f56f38))


### Bug Fixes

* **ausschuss:** Ausschuss-Detail nennt beim Gruppengewinner den Grund Duplikat (Spec 0541) ([#676](https://github.com/TheRealKoller/photosort/issues/676)) ([ea6eaad](https://github.com/TheRealKoller/photosort/commit/ea6eaad578037d2869b5bf2f852e465d91d4fecc))

## [0.56.0](https://github.com/TheRealKoller/photosort/compare/v0.55.0...v0.56.0) (2026-11-27)


### Features

* **api:** Oberflächentypen aus der Schnittstellenbeschreibung (Spec 0654) ([#672](https://github.com/TheRealKoller/photosort/issues/672)) ([f0e3464](https://github.com/TheRealKoller/photosort/commit/f0e346479d0fc9fc45a3da27abb6101846dfcf16))
* **duplikate:** Duplikatsansicht im Originalformat ohne Beschnitt (Spec 0638) ([#644](https://github.com/TheRealKoller/photosort/issues/644)) ([f53c3b4](https://github.com/TheRealKoller/photosort/commit/f53c3b461df5515f23747061ac2f1f1665eab248))
* **ship:** Wartepunkt meldet offene Befunde am Pull Request (Spec 0505) ([#673](https://github.com/TheRealKoller/photosort/issues/673)) ([b0c5887](https://github.com/TheRealKoller/photosort/commit/b0c5887b66415c680b51265394318963b6d674c7))


### Bug Fixes

* **e2e:** Bildflächen erst im geladenen Zustand messen ([#646](https://github.com/TheRealKoller/photosort/issues/646)) ([34170dc](https://github.com/TheRealKoller/photosort/commit/34170dc6d787c1adee540b4c26af2594264d44ad))

## [0.55.0](https://github.com/TheRealKoller/photosort/compare/v0.54.0...v0.55.0) (2026-11-14)


### Features

* Automatisch entschiedene Duplikatgruppen (Spec 0639) ([#642](https://github.com/TheRealKoller/photosort/issues/642)) ([5e563c2](https://github.com/TheRealKoller/photosort/commit/5e563c2b74ad4b098d82b86d99a74867abd7f7f5))
* **duplikate:** Duplikatgruppen nur aus echten Duplikaten ([#640](https://github.com/TheRealKoller/photosort/issues/640)) ([8ecd796](https://github.com/TheRealKoller/photosort/commit/8ecd7960bc428ff52dcca3a840ddd4e034490cee))
* Eyes Albumtauglichkeit im Album-Entwurf (Spec 0621) ([#634](https://github.com/TheRealKoller/photosort/issues/634)) ([644ed26](https://github.com/TheRealKoller/photosort/commit/644ed26fe48c771dd8589eb95271bd01c74c49c5))
* Vorgänge einzeln und gesammelt abbrechen (Spec 0641) ([#643](https://github.com/TheRealKoller/photosort/issues/643)) ([27e6aeb](https://github.com/TheRealKoller/photosort/commit/27e6aebf1a53bb401f494b45c81e7b906b4502b8))

## [0.54.0](https://github.com/TheRealKoller/photosort/compare/v0.53.0...v0.54.0) (2026-11-08)


### Features

* **eye:** Eye-Übersetzung v3 mit definierenden Signalen (Spec 0622) ([#626](https://github.com/TheRealKoller/photosort/issues/626)) ([27d02d3](https://github.com/TheRealKoller/photosort/commit/27d02d392dc8d6f6935a3e0d0419b0caaf1dde1c))
* **eye:** Treffendere Eye-Übersetzung v2 für Ausschluss, Tiere und Aktivität (Spec 0615) ([#619](https://github.com/TheRealKoller/photosort/issues/619)) ([a7fb9c4](https://github.com/TheRealKoller/photosort/commit/a7fb9c4efe72d11b6aa53a6f3f32f8fdad25bb14))
* **modellwahl:** Modellwahl je Projekt und Tätigkeit (Spec 0383) ([#633](https://github.com/TheRealKoller/photosort/issues/633)) ([a8df801](https://github.com/TheRealKoller/photosort/commit/a8df8012cdd6d06b33887ef9716521ecb18e1a6d))


### Bug Fixes

* **heic:** HEIC-/HEIF-Fotos anzeigen und auswerten (Spec 0627) ([#629](https://github.com/TheRealKoller/photosort/issues/629)) ([f3456e1](https://github.com/TheRealKoller/photosort/commit/f3456e17c4da9698a6684f19fccf8526b70a74c0))

## [0.53.0](https://github.com/TheRealKoller/photosort/compare/v0.52.0...v0.53.0) (2026-11-07)


### Features

* Eye als dritte Laufwahl beim Klassifizierungslauf (Spec 0609) ([#611](https://github.com/TheRealKoller/photosort/issues/611)) ([659d9c1](https://github.com/TheRealKoller/photosort/commit/659d9c17c31a1abfacf364c193e60e372e477ed1))
* **eye-eval:** Eye gegen die Cloud ausgewertet, Entscheidung „Eye bleibt“ (Spec 0610) ([#617](https://github.com/TheRealKoller/photosort/issues/617)) ([7e7c3b7](https://github.com/TheRealKoller/photosort/commit/7e7c3b704116eb362c4e2b44b48a91270c1debdc))
* **eye-eval:** Eye-Auswertungswerkzeug für die Cloud-Ablösung (Spec 0606) ([#607](https://github.com/TheRealKoller/photosort/issues/607)) ([5163cb7](https://github.com/TheRealKoller/photosort/commit/5163cb7ea98dfda06f1ae5e9ea97827ca5c586d2))
* **pruefung:** Klassifizierungsverfahren am Foto vergleichen und beurteilen (Spec 0616) ([#618](https://github.com/TheRealKoller/photosort/issues/618)) ([5d22ca2](https://github.com/TheRealKoller/photosort/commit/5d22ca2880867e86b39f20108468d53c25edd2a3))


### Bug Fixes

* **eye:** Tag-Konfidenzen aus dem SDK-Schlüssel tags lesen ([#613](https://github.com/TheRealKoller/photosort/issues/613)) ([50933a3](https://github.com/TheRealKoller/photosort/commit/50933a36c1980a58f8c3e97144c03adc1f70e88f)), closes [#612](https://github.com/TheRealKoller/photosort/issues/612)

## [0.52.0](https://github.com/TheRealKoller/photosort/compare/v0.51.1...v0.52.0) (2026-11-01)


### Features

* **export:** Endauswahl nach OpenCloud exportieren (Spec 0263) ([#602](https://github.com/TheRealKoller/photosort/issues/602)) ([3794a3d](https://github.com/TheRealKoller/photosort/commit/3794a3d41dfbc334ef7eff6c2804909502d586d1))


### Bug Fixes

* **api:** Projektangabe beim Tausch deklarativ begrenzen ([#598](https://github.com/TheRealKoller/photosort/issues/598)) ([4e719a1](https://github.com/TheRealKoller/photosort/commit/4e719a189705a8e9a72396a2ffac22eb54e3ec7e))
* **frontend:** Query-Cache bei Abmelden und 401 leeren (Spec 0561) ([#596](https://github.com/TheRealKoller/photosort/issues/596)) ([2f88092](https://github.com/TheRealKoller/photosort/commit/2f880923079377d8e4212728efedfc10e4dee8a0))
* **frontend:** Tastaturfokus an Fotokacheln rundum sichtbar ([#599](https://github.com/TheRealKoller/photosort/issues/599)) ([fb3c977](https://github.com/TheRealKoller/photosort/commit/fb3c977aedf164fbd75f861b7a355c7150c94e62))

## [0.51.1](https://github.com/TheRealKoller/photosort/compare/v0.51.0...v0.51.1) (2026-10-07)


### Bug Fixes

* **e2e:** Bühnen-Test misst erst nach dem Laden der Abschnitte oberhalb des Bezugs ([#586](https://github.com/TheRealKoller/photosort/issues/586)) ([80d4f2d](https://github.com/TheRealKoller/photosort/commit/80d4f2da8500e4e2f66f5884a0cebe2d7888b6fb))
* **events:** Ortsausreißer trennen keine Events, unbestätigte Sehenswürdigkeitsnamen entfallen (Spec 0584) ([#588](https://github.com/TheRealKoller/photosort/issues/588)) ([bebc3e7](https://github.com/TheRealKoller/photosort/commit/bebc3e74c52596d46a27e217e9e3caf7c939c91c))
* **frontend:** kurzes Tippen öffnet nur die Großansicht (Spec 0585) ([#589](https://github.com/TheRealKoller/photosort/issues/589)) ([6b8eab1](https://github.com/TheRealKoller/photosort/commit/6b8eab1c9def4360c4fd8760b7497f606b228cd8))
* **worker:** Cloud-Kategorisierung großer Projekte nicht mehr als Stillstand abbrechen (Spec 0590) ([#591](https://github.com/TheRealKoller/photosort/issues/591)) ([5e20e4a](https://github.com/TheRealKoller/photosort/commit/5e20e4a34d031cdfc82f42a4a217add8bf439c65))

## [0.51.0](https://github.com/TheRealKoller/photosort/compare/v0.50.0...v0.51.0) (2026-10-05)


### Features

* Alternativen als Aufnahmeserie, aufklappbar, mit Tauschen und Hinzufügen (Spec 0578) ([#580](https://github.com/TheRealKoller/photosort/issues/580)) ([8bd0460](https://github.com/TheRealKoller/photosort/commit/8bd0460b1f35fc7afd6b161675bee2542f7aa057))
* Kuratierungskacheln mit Foto im Mittelpunkt und Details bei Bedarf (Spec 0579) ([#582](https://github.com/TheRealKoller/photosort/issues/582)) ([a01a204](https://github.com/TheRealKoller/photosort/commit/a01a20462cd126e81f6fae0655cbb93cfcaef940))

## [0.50.0](https://github.com/TheRealKoller/photosort/compare/v0.49.0...v0.50.0) (2026-10-04)


### Features

* Ersatzvorschläge im Album-Entwurf zeitlich geordnet (Spec 0569) ([#576](https://github.com/TheRealKoller/photosort/issues/576)) ([16870af](https://github.com/TheRealKoller/photosort/commit/16870af55638e1fefbd2dabb72c513e1570898e5))
* **frontend:** eine Hauptaktion je Schrittseite mit haftender Aktionsleiste (Spec 0568) ([#575](https://github.com/TheRealKoller/photosort/issues/575)) ([71b0e72](https://github.com/TheRealKoller/photosort/commit/71b0e72900acd280cbef52c248ef19313c5bb471))
* Richtwert vor der Klassifizierung einstellbar, sofort wirksam und standardmäßig 150 (Spec 0567) ([#572](https://github.com/TheRealKoller/photosort/issues/572)) ([115ecc3](https://github.com/TheRealKoller/photosort/commit/115ecc31fac5cc318101f4a763285f5db4789eac))

## [0.49.0](https://github.com/TheRealKoller/photosort/compare/v0.48.1...v0.49.0) (2026-10-03)


### Features

* Ablauf-Übersicht beim ersten Öffnen eines Projekts, dritter Schritt heißt überall Klassifizierung (Spec 0566) ([#571](https://github.com/TheRealKoller/photosort/issues/571)) ([de251ab](https://github.com/TheRealKoller/photosort/commit/de251ab8216e162a29fd2bddd804be23dbb4087c))
* Duplikatgruppen im Ausschuss als Stapel und in der Vergleichsansicht (Spec 0533) ([#540](https://github.com/TheRealKoller/photosort/issues/540)) ([a7c97e8](https://github.com/TheRealKoller/photosort/commit/a7c97e85970df20f1f4f278c465a2eee52979ea2))
* **frontend:** Großansicht in der Kuratierung (Spec 0531) ([#538](https://github.com/TheRealKoller/photosort/issues/538)) ([1768c2b](https://github.com/TheRealKoller/photosort/commit/1768c2b10f67448e77f6f5c07f9525396982995d))
* **frontend:** Neue Versionen ohne Strg+F5 in Browser und PWA (Spec 0565) ([#570](https://github.com/TheRealKoller/photosort/issues/570)) ([7c2a6a5](https://github.com/TheRealKoller/photosort/commit/7c2a6a5c7db1d6247e4d47c6bb5db9b45b9a3e87))
* Größere, unbeschnittene Fotos im Album-Entwurf und in der Endauswahl (Spec 0563) ([#564](https://github.com/TheRealKoller/photosort/issues/564)) ([0b08e17](https://github.com/TheRealKoller/photosort/commit/0b08e17b37612dd571f77f5a304db65a0612a751))
* Ordnerauswahl beim Projektanlegen sortierbar und durchsuchbar (Spec 0532) ([#544](https://github.com/TheRealKoller/photosort/issues/544)) ([b50750c](https://github.com/TheRealKoller/photosort/commit/b50750cb0b7c835a2fb8821aaf4473cf051f7c61))
* **personen:** die beiden Nutzer auf Fotos lokal erkennen und benennen (Spec 0292) ([#549](https://github.com/TheRealKoller/photosort/issues/549)) ([a681458](https://github.com/TheRealKoller/photosort/commit/a681458313b0185257e282715cb34d4bc113f8d0))
* **personen:** Personenübersicht je Projekt mit Zuordnen und Zurücknehmen von Gesichtern (Spec 0551) ([#552](https://github.com/TheRealKoller/photosort/issues/552)) ([b68cccc](https://github.com/TheRealKoller/photosort/commit/b68cccc1f7d53325649337b3b38ebe013922cced))
* **selection:** Auswahlvorschlag berücksichtigt erkannte Personen (Spec 0548) ([#557](https://github.com/TheRealKoller/photosort/issues/557)) ([9b081cb](https://github.com/TheRealKoller/photosort/commit/9b081cb0ef118edfa486dcf1b60aca5471496027))
* Single-Origin-API-Proxy über Frontend-nginx, Backend-Port entfällt (Spec 0049) ([#546](https://github.com/TheRealKoller/photosort/issues/546)) ([ea52749](https://github.com/TheRealKoller/photosort/commit/ea52749eeabd4e1ee2e1587c632f9ea878a31014))
* Verständlicher Album-Entwurf mit Tauschen und Hinzufügen am Foto (Spec 0558) ([#560](https://github.com/TheRealKoller/photosort/issues/560)) ([aaec48e](https://github.com/TheRealKoller/photosort/commit/aaec48ed85972e8defb840de6a8e974b869d4a20))


### Bug Fixes

* **e2e:** Zurück-Zusage der Großansicht stabil prüfen (Spec 0550) ([#553](https://github.com/TheRealKoller/photosort/issues/553)) ([820aac4](https://github.com/TheRealKoller/photosort/commit/820aac42519f0a6c5fc20c3648c838e9063951d3))

## [0.48.1](https://github.com/TheRealKoller/photosort/compare/v0.48.0...v0.48.1) (2026-09-25)


### Bug Fixes

* **backend:** Gebäude-Allow-Liste gegen die Modell-Labels repariert und erweitert (Spec 0283) ([#534](https://github.com/TheRealKoller/photosort/issues/534)) ([665c3a1](https://github.com/TheRealKoller/photosort/commit/665c3a1a2c5a9627c926c91ac7edab6cb2cf7219))

## [0.48.0](https://github.com/TheRealKoller/photosort/compare/v0.47.0...v0.48.0) (2026-09-24)


### Features

* Ausschuss wird ein Schritt mit Uebersicht, Detailansicht und Sammelbestaetigung (Spec 0525) ([#527](https://github.com/TheRealKoller/photosort/issues/527)) ([ed358d0](https://github.com/TheRealKoller/photosort/commit/ed358d08aca707ab5da5cbe71ed265c1cbcf4800))
* **backend:** Sehenswürdigkeitsname benennt ein Event nur bei passendem Aufnahmeort ([#530](https://github.com/TheRealKoller/photosort/issues/530)) ([26bc58c](https://github.com/TheRealKoller/photosort/commit/26bc58c747ca2cf225c086a03ced6b86910c9c15))
* **event-probe:** den Album-Richtwert ausweisen und den Motivwechsel abschaltbar messen (Spec 0506) ([#519](https://github.com/TheRealKoller/photosort/issues/519)) ([81ce1ca](https://github.com/TheRealKoller/photosort/commit/81ce1cad7513736baf704a863698723348075e92))
* **event-probe:** die Kohärenz eines Events in fünf Anzahlen messen (Spec 0506, PR 7) ([#520](https://github.com/TheRealKoller/photosort/issues/520)) ([659eefd](https://github.com/TheRealKoller/photosort/commit/659eefd00de2a2bb07ecc10edb066ba34067a600))
* **event-probe:** Empfindlichkeit des Motivwechsels messen (Spec 0506, PR 2 von 3) ([#515](https://github.com/TheRealKoller/photosort/issues/515)) ([1e5c2c6](https://github.com/TheRealKoller/photosort/commit/1e5c2c6cd56edef2f0ef2c9b1662c2c2b89ab427))
* **event-probe:** jeder Bericht nennt seinen Lauf, und Spec 0506 ist abgenommen ([#522](https://github.com/TheRealKoller/photosort/issues/522)) ([dc37a2c](https://github.com/TheRealKoller/photosort/commit/dc37a2c558e26684eb0ed2f214d9d94a5942380d))
* **event-probe:** messen, woran eine Zusammenlegung scheitert (Spec 0506, PR 4) ([#517](https://github.com/TheRealKoller/photosort/issues/517)) ([6abf896](https://github.com/TheRealKoller/photosort/commit/6abf8967bf9593a19ef165ddde8120a6e50ca3d7))
* **events:** Dauergrenze statt Kalendertag und zu kleine Cluster zusammenlegen (Spec 0506, PR 3 von 3) ([#516](https://github.com/TheRealKoller/photosort/issues/516)) ([9abe221](https://github.com/TheRealKoller/photosort/commit/9abe2218086e51d7bdb7f6efd3f47509a337213e))
* **events:** der Motivwechsel begründet nur noch mit (Spec 0506, PR 8) ([#521](https://github.com/TheRealKoller/photosort/issues/521)) ([e4cb7ab](https://github.com/TheRealKoller/photosort/commit/e4cb7abb085ba5f8e93dfaff1677ffef095a1aca))
* **events:** die Sehenswürdigkeit trennt nicht mehr, Stufe 3 bekommt ihre eigene Grenze (Spec 0506, PR 5) ([#518](https://github.com/TheRealKoller/photosort/issues/518)) ([64d1789](https://github.com/TheRealKoller/photosort/commit/64d1789314f72c5fbeca0683911912ce36d22fcc))
* **events:** Messkommando für die Event-Gliederung (Spec 0506, PR 1 von 2) ([#512](https://github.com/TheRealKoller/photosort/issues/512)) ([de02a40](https://github.com/TheRealKoller/photosort/commit/de02a40242b3ba3b528c19bc193b9099a4d6bce1))
* **frontend:** Bilddetailansicht zeigt das Foto groß und das Urteil zuerst (Spec 0497) ([#509](https://github.com/TheRealKoller/photosort/issues/509)) ([3e767a0](https://github.com/TheRealKoller/photosort/commit/3e767a0d427c5e39d447270c0a940ca658ff808f))
* Sehenswürdigkeitsname braucht Rückhalt (Spec 0514) ([#524](https://github.com/TheRealKoller/photosort/issues/524)) ([9abab2b](https://github.com/TheRealKoller/photosort/commit/9abab2bf558fb9ccb28c6cc37c180ca42853cd0b))


### Bug Fixes

* **backend:** Fremdschluessel in der Testsuite durchsetzen (Spec 0350) ([#528](https://github.com/TheRealKoller/photosort/issues/528)) ([7b53295](https://github.com/TheRealKoller/photosort/commit/7b5329565e3232fe7a3a0e80f72c20202b6005af))
* **frontend:** Texte und Typografie der Bilddetailansicht an den Entwurf angleichen ([#513](https://github.com/TheRealKoller/photosort/issues/513)) ([4812dba](https://github.com/TheRealKoller/photosort/commit/4812dbac189588bd46cdadc4c8404f8c1c10f336))

## [0.47.0](https://github.com/TheRealKoller/photosort/compare/v0.46.0...v0.47.0) (2026-09-17)


### Features

* Jede Aufnahme in voller Helligkeit zeigen (Spec 0498) ([#501](https://github.com/TheRealKoller/photosort/issues/501)) ([227f858](https://github.com/TheRealKoller/photosort/commit/227f85810f44f084073ca9d1e505724026a233fd))
* Motivstärke als Reihe aus acht Füllstandssymbolen (Spec 0490) ([#499](https://github.com/TheRealKoller/photosort/issues/499)) ([9d24b4a](https://github.com/TheRealKoller/photosort/commit/9d24b4af10dfbbc65a178cf4bf2c96a61ad5ff13))
* Restdauer des laufenden Klassifizierungslaufs (Spec 0481) ([#507](https://github.com/TheRealKoller/photosort/issues/507)) ([da3eda4](https://github.com/TheRealKoller/photosort/commit/da3eda40ceb30eef4b6c727a59aff3e9296b72fd))


### Bug Fixes

* **agents:** Nur zugeteilte Werkzeuge zusagen, Produktentscheidung abgeben (Spec 0454) ([#503](https://github.com/TheRealKoller/photosort/issues/503)) ([643ca97](https://github.com/TheRealKoller/photosort/commit/643ca97363a1d2ece2598624469e9a56b5f94fee))
* **laufstand:** Schrittstand aus dem Transkript statt aus dem Ausgabefenster (Spec 0493) ([#502](https://github.com/TheRealKoller/photosort/issues/502)) ([fdb5a04](https://github.com/TheRealKoller/photosort/commit/fdb5a0468771f5b05e25ed6563f8c4919359a50f))

## [0.46.0](https://github.com/TheRealKoller/photosort/compare/v0.45.0...v0.46.0) (2026-09-15)


### Features

* Duplikat-Gruppen in einem Durchgang mit sichtbarer Vorauswahl (Spec 0486) ([#496](https://github.com/TheRealKoller/photosort/issues/496)) ([2cde58d](https://github.com/TheRealKoller/photosort/commit/2cde58d9fcf526d00f217f771d2630ab530019fa))
* Duplikate im Ausschuss nebeneinander vergleichen und einzeln entscheiden (Spec 0374) ([#484](https://github.com/TheRealKoller/photosort/issues/484)) ([06d89b5](https://github.com/TheRealKoller/photosort/commit/06d89b508e7dc57b9c465a7ed6f6ff19e13a1659))
* Events heißen nach ihrem Ort, Teil 2 von 2 (Spec 0434) ([#483](https://github.com/TheRealKoller/photosort/issues/483)) ([1cb138f](https://github.com/TheRealKoller/photosort/commit/1cb138f4214d9be8e6256da3a8aca28086b25669))
* **events:** Motivwechsel trennt Events als vorgelagerte Stufe (Spec 0477) ([#491](https://github.com/TheRealKoller/photosort/issues/491)) ([69783ec](https://github.com/TheRealKoller/photosort/commit/69783ec62dc60de28e00facbf8d4701c71c6c07b))
* Fotoübersicht zeigt jedes Bild vollständig (Spec 0489) ([#494](https://github.com/TheRealKoller/photosort/issues/494)) ([e1e452d](https://github.com/TheRealKoller/photosort/commit/e1e452d2035f87b4153e73ac8cba18fc48653e92))
* Ortsauskunft messen, bevor der Weg gewählt wird, Teil 1 von 2 (Spec 0434) ([#478](https://github.com/TheRealKoller/photosort/issues/478)) ([7e7aac8](https://github.com/TheRealKoller/photosort/commit/7e7aac840a57d3c3f5361a9e46a49ded3a8e6505))
* Projektübersicht zeigt Umfang und nächsten Schritt (Spec 0375) ([#482](https://github.com/TheRealKoller/photosort/issues/482)) ([9657a41](https://github.com/TheRealKoller/photosort/commit/9657a4167b4279c258a03936162e97839ac81200))
* **scripts:** Nummernvergabe bleibt bei Parallelarbeit eindeutig (Spec 0485) ([#488](https://github.com/TheRealKoller/photosort/issues/488)) ([1999876](https://github.com/TheRealKoller/photosort/commit/1999876a53471fa081cb288fb358b2af65ab67ff))
* verlässliche und einheitliche Sehenswürdigkeitsnamen (Spec 0469) ([#487](https://github.com/TheRealKoller/photosort/issues/487)) ([5c38709](https://github.com/TheRealKoller/photosort/commit/5c38709b05091c714ddd7fb75d7bf93eabf19253))

## [0.45.0](https://github.com/TheRealKoller/photosort/compare/v0.44.0...v0.45.0) (2026-09-14)


### ⚠ BREAKING CHANGES

* **frontend:** gemeinsame Endauswahl löst die Vergleichsseite ab, Teil 2 von 2 (Spec 0431) ([#471](https://github.com/TheRealKoller/photosort/issues/471))

### Features

* **backend:** Endauswahl als Projektentscheidung über beiden Album-Entwürfen, Teil 1 von 2 (Spec 0431) ([#468](https://github.com/TheRealKoller/photosort/issues/468)) ([825682a](https://github.com/TheRealKoller/photosort/commit/825682a1e8d4c18996d6628ac52615368df5e377))
* **frontend:** gemeinsame Endauswahl löst die Vergleichsseite ab, Teil 2 von 2 (Spec 0431) ([#471](https://github.com/TheRealKoller/photosort/issues/471)) ([5ec7920](https://github.com/TheRealKoller/photosort/commit/5ec7920ecad4cab11d46fb6b44aef28b005dd388))
* laufende Diagnose der Modellfehler auf der Statistikseite, Teil 2 von 3 (Spec 0432) ([#474](https://github.com/TheRealKoller/photosort/issues/474)) ([8f7d981](https://github.com/TheRealKoller/photosort/commit/8f7d98161614007863fabb57ad4b2903082e8bf0))
* Nacharbeit am Album-Entwurf wird festgehalten, Teil 1 von 3 (Spec 0432) ([#473](https://github.com/TheRealKoller/photosort/issues/473)) ([7cf6d8f](https://github.com/TheRealKoller/photosort/commit/7cf6d8f8acc45292fdd008b5aff4192397a7a55a))
* Qualitätsgewichte aus dem Feedback ableiten und übernehmen, Teil 3 von 3 (Spec 0432) ([#476](https://github.com/TheRealKoller/photosort/issues/476)) ([81dc3e8](https://github.com/TheRealKoller/photosort/commit/81dc3e8169eb31c7882975e120c0960140911331))

## [0.44.0](https://github.com/TheRealKoller/photosort/compare/v0.43.0...v0.44.0) (2026-09-13)


### ⚠ BREAKING CHANGES

* `GET /projects/{id}/curation-candidates` antwortet 404.
* Album-Entwurf je Nutzer mit Aufnehmen und Streichen, Teil 2 von 3 (Spec 0430) ([#465](https://github.com/TheRealKoller/photosort/issues/465))
* Bewertung heisst Albumentscheidung, Favorit als eigene Angabe, Teil 1 von 3 (Spec 0430) ([#463](https://github.com/TheRealKoller/photosort/issues/463))
* Auswahlvorschlag mit Richtwert, Event-Kontingenten und Motivmischung (Spec 0429) ([#462](https://github.com/TheRealKoller/photosort/issues/462))
* Hauptkategorie, Vorrangreihenfolge und Konfidenz-Schwelle ablösen, Teil 3 von 3 (Spec 0427) ([#450](https://github.com/TheRealKoller/photosort/issues/450))

### Features

* **ai-workflow:** CI-Ergebnis abwarten und begrenzt nachbessern (Spec 0405) ([#448](https://github.com/TheRealKoller/photosort/issues/448)) ([4da7e26](https://github.com/TheRealKoller/photosort/commit/4da7e2635eaf4bc90cfed2b522fc0a16b0a3fc11))
* **ai-workflow:** Designentwurf beim Schärfen und Durchgriff bis in die Spec, Teil 2 von 2 (Spec 0452) ([#458](https://github.com/TheRealKoller/photosort/issues/458)) ([5b21296](https://github.com/TheRealKoller/photosort/commit/5b21296b25cec87d53d7f5a22766ea532674ef1b))
* **ai-workflow:** Laufstand eines Umsetzungslaufs auf Abruf (Spec 0449) ([#453](https://github.com/TheRealKoller/photosort/issues/453)) ([92c9250](https://github.com/TheRealKoller/photosort/commit/92c925052dc86c9f9b18f1c0ca5360ee2ef5c9ec))
* **ai-workflow:** Story-Entwurf anheften und am Ready-Gate ausliefern, Teil 1 von 2 (Spec 0452) ([#456](https://github.com/TheRealKoller/photosort/issues/456)) ([6d795c8](https://github.com/TheRealKoller/photosort/commit/6d795c8e2876559532db421b30ad93f520822a1e))
* Album-Entwurf je Nutzer mit Aufnehmen und Streichen, Teil 2 von 3 (Spec 0430) ([#465](https://github.com/TheRealKoller/photosort/issues/465)) ([005d56d](https://github.com/TheRealKoller/photosort/commit/005d56da12c0bb824643401b97a07cb308208f07))
* Albumtauglichkeit vom Modell bewerten, Qualitaet vom Inhalt trennen (Spec 0428) ([#457](https://github.com/TheRealKoller/photosort/issues/457)) ([f83c87b](https://github.com/TheRealKoller/photosort/commit/f83c87b5cae9fd32f0fc877beb3239497e165767))
* Austauschen im Album-Entwurf, Teil 3 von 3 (Spec 0430) ([#466](https://github.com/TheRealKoller/photosort/issues/466)) ([440a0bf](https://github.com/TheRealKoller/photosort/commit/440a0bfd7bcfa65a5e0032a62bdaaf2be68c69f8))
* Auswahlvorschlag mit Richtwert, Event-Kontingenten und Motivmischung (Spec 0429) ([#462](https://github.com/TheRealKoller/photosort/issues/462)) ([e11439f](https://github.com/TheRealKoller/photosort/commit/e11439f1a4588882084a115fcf7cb92041ca7619))
* **backend:** Events statt Zeitcluster gliedern das Album (Spec 0425) ([#439](https://github.com/TheRealKoller/photosort/issues/439)) ([fbe19c0](https://github.com/TheRealKoller/photosort/commit/fbe19c035ae6a60e84e4ea6177981d3e4e05e6a1))
* Bewertung heisst Albumentscheidung, Favorit als eigene Angabe, Teil 1 von 3 (Spec 0430) ([#463](https://github.com/TheRealKoller/photosort/issues/463)) ([22c406a](https://github.com/TheRealKoller/photosort/commit/22c406a855af533b226d4288d53d376e035756f4))
* Cloud-Klassifizierung liefert Motivstärken, Teil 2 von 3 (Spec 0427) ([#447](https://github.com/TheRealKoller/photosort/issues/447)) ([da53dae](https://github.com/TheRealKoller/photosort/commit/da53dae3981a9159e83e7282061ea92aa2e0739f))
* Hauptkategorie, Vorrangreihenfolge und Konfidenz-Schwelle ablösen, Teil 3 von 3 (Spec 0427) ([#450](https://github.com/TheRealKoller/photosort/issues/450)) ([22e9bf6](https://github.com/TheRealKoller/photosort/commit/22e9bf6607a01089bffe2cef756d190c0197d5d3))
* Motive mit Stärke statt einer Hauptkategorie, Teil 1 von 3 (Spec 0427) ([#446](https://github.com/TheRealKoller/photosort/issues/446)) ([2368cf2](https://github.com/TheRealKoller/photosort/commit/2368cf2b9e87bc92d795ab5ba4acf8c78c9a1b48))
* Zeitversatz je Kamera und Projekt korrigieren (Spec 0426) ([#445](https://github.com/TheRealKoller/photosort/issues/445)) ([115beec](https://github.com/TheRealKoller/photosort/commit/115beec599da010c2fd995f2d7fc6a4521f59ef1))

## [0.43.0](https://github.com/TheRealKoller/photosort/compare/v0.42.0...v0.43.0) (2026-09-11)


### Features

* Dateiarbeit läuft über die dedizierten Werkzeuge (Spec 0395) ([#403](https://github.com/TheRealKoller/photosort/issues/403)) ([191506e](https://github.com/TheRealKoller/photosort/commit/191506ea1c9fd8d626aebc8999e695ce17659a9f))
* früheres Qualitäts-Feedback über einen Prüfbefehl und einen Prüfpunkt je TDD-Einheit (Spec 0398) ([#415](https://github.com/TheRealKoller/photosort/issues/415)) ([52749d6](https://github.com/TheRealKoller/photosort/commit/52749d63df21b09de939ee4ca5b27895e788bc64))
* **github-access:** Issues tragen ihren Bereich als Label (Spec 0259) ([#418](https://github.com/TheRealKoller/photosort/issues/418)) ([903a9ee](https://github.com/TheRealKoller/photosort/commit/903a9eeec441be319f0751879847660216acd087))
* **skills:** Entwurfsrundenlauf endet auf Wunsch im Pull Request (Spec 0392) ([#401](https://github.com/TheRealKoller/photosort/issues/401)) ([bf74188](https://github.com/TheRealKoller/photosort/commit/bf7418852db25e810f82ebdd85b96cfe7fd93e6a))


### Bug Fixes

* doppelte Dokumentnummern fallen auf statt still zu bleiben (Spec 0406) ([#412](https://github.com/TheRealKoller/photosort/issues/412)) ([bf4582d](https://github.com/TheRealKoller/photosort/commit/bf4582dbe6f6e520c8394861c813b66d845463da))
* **penpot:** Bausteine tragen die Flächen des Produkts (Spec 0377) ([#413](https://github.com/TheRealKoller/photosort/issues/413)) ([2752b7e](https://github.com/TheRealKoller/photosort/commit/2752b7e12b99735ad6908efab78a4746cae4e037))
* **penpot:** der Korrekturlauf erreicht alle Varianten (Spec 0377) ([#416](https://github.com/TheRealKoller/photosort/issues/416)) ([c8c2bdf](https://github.com/TheRealKoller/photosort/commit/c8c2bdf80b58b373f385e9ac398b85d7a94ce684))

## [0.42.0](https://github.com/TheRealKoller/photosort/compare/v0.41.0...v0.42.0) (2026-09-10)


### Features

* **frontend:** Schrittleiste zeigt den Fortschritt und verdeckt die Kopfzeile nicht mehr (Spec 0387) ([#389](https://github.com/TheRealKoller/photosort/issues/389)) ([141092d](https://github.com/TheRealKoller/photosort/commit/141092dee6f2743bd18ec8430cca842c0deeb825))


### Bug Fixes

* **scripts:** Abgleich mit main läuft aus dem Arbeitsbaum durch (Spec 0365) ([#393](https://github.com/TheRealKoller/photosort/issues/393)) ([107a8c8](https://github.com/TheRealKoller/photosort/commit/107a8c8044fd527cfbf79c129c377c7bebc77c97))
* verwaiste lokale Bildkopien nach jedem Scan aufräumen (Spec 0349) ([#394](https://github.com/TheRealKoller/photosort/issues/394)) ([08f2046](https://github.com/TheRealKoller/photosort/commit/08f20466f7c63b5a769aa8f5fdc225ca6fb881bf))

## [0.41.0](https://github.com/TheRealKoller/photosort/compare/v0.40.0...v0.41.0) (2026-09-10)


### Features

* Cloud-Läufe sitzen Anbieter-Rate-Limits aus (Spec 0382) ([#385](https://github.com/TheRealKoller/photosort/issues/385)) ([0104121](https://github.com/TheRealKoller/photosort/commit/01041219518b4f3c2a38d989ab6b0ed95111c70e))
* **cloud-vision:** mistral-small-2603 löst ministral-8b-2512 als Modellwahl ab (Spec 0369) ([#371](https://github.com/TheRealKoller/photosort/issues/371)) ([d20bd7b](https://github.com/TheRealKoller/photosort/commit/d20bd7b990323ba3dfbbefb5d9b548f35c577a19))
* **design:** Projektverwaltung in Penpot entwerfen (Spec 0358) ([#376](https://github.com/TheRealKoller/photosort/issues/376)) ([a509eaf](https://github.com/TheRealKoller/photosort/commit/a509eaf03c5474ecae19e5c6f1f492a4b40247ff))
* Fotocluster nach Ort und Zeit (Spec 0051) ([#381](https://github.com/TheRealKoller/photosort/issues/381)) ([36f7e15](https://github.com/TheRealKoller/photosort/commit/36f7e150733dc67533fda4c8b05600db0b613287))
* **frontend:** Bedienelemente zuerst in der Einzelbildansicht (Spec 0370) ([#386](https://github.com/TheRealKoller/photosort/issues/386)) ([dda29b1](https://github.com/TheRealKoller/photosort/commit/dda29b12042a3c2289b9ee03896bc2f2ab597348))
* Nebenkategorien — ein Foto gehört mehreren Kategorien an (Spec 0300) ([#373](https://github.com/TheRealKoller/photosort/issues/373)) ([c37b6ef](https://github.com/TheRealKoller/photosort/commit/c37b6ef569e85cd8a9e373928e26fc2c68be8971))
* **skills:** Design-Entwürfe in Runden mit Auswahl (Spec 0380) ([#384](https://github.com/TheRealKoller/photosort/issues/384)) ([7797426](https://github.com/TheRealKoller/photosort/commit/7797426e927ad86b2f91aec9edc529c950b25ec7))
* voller Bildvorrat beim Kuratieren sichtbar (Spec 0357) ([#378](https://github.com/TheRealKoller/photosort/issues/378)) ([3ce2a7f](https://github.com/TheRealKoller/photosort/commit/3ce2a7f8f9035521a7912e11baba3007f739f4f5))

## [0.40.0](https://github.com/TheRealKoller/photosort/compare/v0.39.0...v0.40.0) (2026-09-09)


### Features

* Klassifizierungslauf vor, während und nach dem Lauf nachvollziehbar (Spec 0348) ([#367](https://github.com/TheRealKoller/photosort/issues/367)) ([330b038](https://github.com/TheRealKoller/photosort/commit/330b038edf83af4eda5487363aef954bf649ae57))

## [0.39.0](https://github.com/TheRealKoller/photosort/compare/v0.38.0...v0.39.0) (2026-09-09)


### Features

* Kategorie-Konfidenz anzeigen und auswerten (Spec 0299) ([#362](https://github.com/TheRealKoller/photosort/issues/362)) ([432c90d](https://github.com/TheRealKoller/photosort/commit/432c90d76742ac13636d8590d5afee73f1abb071))

## [0.38.0](https://github.com/TheRealKoller/photosort/compare/v0.37.0...v0.38.0) (2026-09-09)


### Features

* **frontend:** Einstellungen und Statistik im Navigations-Nebenbereich (Spec 0347) ([#359](https://github.com/TheRealKoller/photosort/issues/359)) ([4441665](https://github.com/TheRealKoller/photosort/commit/44416656872a6bdad798b17c30386924adf983f1))

## [0.37.0](https://github.com/TheRealKoller/photosort/compare/v0.36.0...v0.37.0) (2026-09-08)


### Features

* Penpot als alleinige Design-Quelle (Spec 0352) ([#355](https://github.com/TheRealKoller/photosort/issues/355)) ([ae7d47a](https://github.com/TheRealKoller/photosort/commit/ae7d47a38e56143840f54b0a9bb7125c9543fdb4))

## [0.36.0](https://github.com/TheRealKoller/photosort/compare/v0.35.0...v0.36.0) (2026-09-06)


### Features

* Ein Ort für jeden GitHub-Zugriff über den Skill github-access (Spec 0339) ([#344](https://github.com/TheRealKoller/photosort/issues/344)) ([d3cb67c](https://github.com/TheRealKoller/photosort/commit/d3cb67c05ae52c06fac416cd969aeafb9c9a8757))

## [0.35.0](https://github.com/TheRealKoller/photosort/compare/v0.34.0...v0.35.0) (2026-09-05)


### Features

* **skills:** refinement schärft den Issue-Titel mit (Spec 0288) ([#334](https://github.com/TheRealKoller/photosort/issues/334)) ([ec0ecf3](https://github.com/TheRealKoller/photosort/commit/ec0ecf3ae25112164c38580d08583d200efc14ec))

## [0.34.0](https://github.com/TheRealKoller/photosort/compare/v0.33.0...v0.34.0) (2026-09-05)


### Features

* **e2e:** browsergestützte Oberflächenprüfung für Claude (Spec 0174) ([#329](https://github.com/TheRealKoller/photosort/issues/329)) ([45e699c](https://github.com/TheRealKoller/photosort/commit/45e699cb9a1321f3a9ff19a972e5f4d0ec8c0130))

## [0.33.0](https://github.com/TheRealKoller/photosort/compare/v0.32.0...v0.33.0) (2026-09-05)


### Features

* **scripts:** Remote-Grenze des Story-Lebenszyklus messen statt raten ([#323](https://github.com/TheRealKoller/photosort/issues/323)) ([a674fd6](https://github.com/TheRealKoller/photosort/commit/a674fd6ffdd0b2fcb078f39e878e4dcca77de032))

## [0.32.0](https://github.com/TheRealKoller/photosort/compare/v0.31.0...v0.32.0) (2026-09-05)


### Features

* **frontend:** Design-System "Dark Utility Register" — Fundament (Spec 0320) ([#322](https://github.com/TheRealKoller/photosort/issues/322)) ([99b87fa](https://github.com/TheRealKoller/photosort/commit/99b87faf66ce45883484756d28b5cf37c2687160))

## [0.31.0](https://github.com/TheRealKoller/photosort/compare/v0.30.0...v0.31.0) (2026-09-03)


### Features

* **setup:** gh-Bereitstellung für Remote-Sessions dokumentieren und an MIN_GH_VERSION binden ([#315](https://github.com/TheRealKoller/photosort/issues/315)) ([4b3040a](https://github.com/TheRealKoller/photosort/commit/4b3040a6144ccc92059c32f4b6145acaafbe6c51))


### Bug Fixes

* **setup:** Fehlschlag der gh-Bereitstellung darf die Cloud-Session nicht blockieren ([#319](https://github.com/TheRealKoller/photosort/issues/319)) ([04f341c](https://github.com/TheRealKoller/photosort/commit/04f341c85ae004328f5f859a772c1e045da0565f))

## [0.30.0](https://github.com/TheRealKoller/photosort/compare/v0.29.0...v0.30.0) (2026-09-02)


### Features

* **scripts:** Board-Zugriff probieren statt raten, plus Diagnose-Kommando `doctor` (Spec 0309) ([#313](https://github.com/TheRealKoller/photosort/issues/313)) ([06cf923](https://github.com/TheRealKoller/photosort/commit/06cf923683b81312c4a5c906b92b040c7e4e5165))
* **spec-0207:** Projekt-Statistikseite mit Ist-Kostenerfassung der Remote-Laeufe ([#311](https://github.com/TheRealKoller/photosort/issues/311)) ([8b5cb3f](https://github.com/TheRealKoller/photosort/commit/8b5cb3fa66ccf787b70f5fc534dc8459bf7df9b2))

## [0.29.0](https://github.com/TheRealKoller/photosort/compare/v0.28.0...v0.29.0) (2026-09-01)


### Features

* **spec-0296:** Klassifizierung mit einem Auslöser und laufbezogener Cloud-Checkbox ([#307](https://github.com/TheRealKoller/photosort/issues/307)) ([9b2fa5c](https://github.com/TheRealKoller/photosort/commit/9b2fa5c5f0fae452edce09f50cd90f5f1d732609))

## [0.28.0](https://github.com/TheRealKoller/photosort/compare/v0.27.1...v0.28.0) (2026-08-31)


### Features

* **spec-0289:** festes Kategorien-Set statt offenem Vokabular ([#293](https://github.com/TheRealKoller/photosort/issues/293)) ([17b4fe9](https://github.com/TheRealKoller/photosort/commit/17b4fe9a28337169b07643ba11dff61614ade14c))


### Bug Fixes

* **scripts:** gh-board.py laedt die Board-Item-Liste vollstaendig (Spec 0302) ([#303](https://github.com/TheRealKoller/photosort/issues/303)) ([5a2f789](https://github.com/TheRealKoller/photosort/commit/5a2f7894a9eb47d448ccfd1dea4fa18facf1c531)), closes [#302](https://github.com/TheRealKoller/photosort/issues/302)

## [0.27.1](https://github.com/TheRealKoller/photosort/compare/v0.27.0...v0.27.1) (2026-08-30)


### Bug Fixes

* **scripts:** Board-Operationen melden einen bereits erreichten Zielzustand nicht mehr als Fehler (Spec 0278) ([#290](https://github.com/TheRealKoller/photosort/issues/290)) ([6f99315](https://github.com/TheRealKoller/photosort/commit/6f993156571207ada8512c36c68ebe89fa30582f))

## [0.27.0](https://github.com/TheRealKoller/photosort/compare/v0.26.1...v0.27.0) (2026-08-30)


### Features

* **frontend:** Design-System "Organic" aus dem Claude-Design-Mockup importieren (Spec 0285) ([#285](https://github.com/TheRealKoller/photosort/issues/285)) ([32aed69](https://github.com/TheRealKoller/photosort/commit/32aed693e25db389ee7d9995681693bdba8e5740))

## [0.26.1](https://github.com/TheRealKoller/photosort/compare/v0.26.0...v0.26.1) (2026-08-30)


### Bug Fixes

* **backend:** Landschaft inhaltsbasiert erkennen, Spezifitaets-Vorrang und Nicht-erkannt-Zustand (Spec 0217) ([#282](https://github.com/TheRealKoller/photosort/issues/282)) ([f33b93d](https://github.com/TheRealKoller/photosort/commit/f33b93def03ece6db62e638166dbef6de1f64af2))

## [0.26.0](https://github.com/TheRealKoller/photosort/compare/v0.25.0...v0.26.0) (2026-08-30)


### Features

* **scripts:** PR verknuepft sein Issue per Closing-Zeile, finalize verifiziert das (Spec 0251) ([#280](https://github.com/TheRealKoller/photosort/issues/280)) ([004ad48](https://github.com/TheRealKoller/photosort/commit/004ad48e6a6818aecbd29bd318232b2a966ed97f))

## [0.25.0](https://github.com/TheRealKoller/photosort/compare/v0.24.0...v0.25.0) (2026-08-30)


### Features

* **frontend:** Bewertungsdetails in Bloecke Qualitaet und Kategorien gliedern (Spec 0209) ([#277](https://github.com/TheRealKoller/photosort/issues/277)) ([c673173](https://github.com/TheRealKoller/photosort/commit/c6731739ce5290ba263565a9a0ddc265def50a44))

## [0.24.0](https://github.com/TheRealKoller/photosort/compare/v0.23.0...v0.24.0) (2026-08-30)


### Features

* **skills:** spec-writer legt Feature-Branch an - ein PR pro Story (Spec 0269) ([#275](https://github.com/TheRealKoller/photosort/issues/275)) ([a7f37cd](https://github.com/TheRealKoller/photosort/commit/a7f37cddc0ed1b016d3419aed5b4fa8efbc8c676))

## [0.23.0](https://github.com/TheRealKoller/photosort/compare/v0.22.0...v0.23.0) (2026-08-30)


### Features

* **scripts:** refinement setzt Prioritaet first-write-wins im Board (Spec 0257) ([#273](https://github.com/TheRealKoller/photosort/issues/273)) ([1df8cfe](https://github.com/TheRealKoller/photosort/commit/1df8cfecf0961f0f89ff7afcb77044d26db1095d))

## [0.22.0](https://github.com/TheRealKoller/photosort/compare/v0.21.0...v0.22.0) (2026-08-30)


### Features

* **frontend:** Remote-Kategorisierung auf Kriterien-Bewertungsseite (Spec 0218) ([#270](https://github.com/TheRealKoller/photosort/issues/270)) ([9c4fb43](https://github.com/TheRealKoller/photosort/commit/9c4fb43af5ed92984a3028ab4f6a2785217a0114))

## [0.21.0](https://github.com/TheRealKoller/photosort/compare/v0.20.0...v0.21.0) (2026-08-30)


### Features

* **github-project-sync:** Spec-Finalisierung im Feature-PR statt Nachzieh-PR (Spec 0066) ([#265](https://github.com/TheRealKoller/photosort/issues/265)) ([652d1cb](https://github.com/TheRealKoller/photosort/commit/652d1cbc16aaf26b39f07f71b748ab1274fc9a59))

## [0.20.0](https://github.com/TheRealKoller/photosort/compare/v0.19.0...v0.20.0) (2026-08-28)


### Features

* **cloud-vision:** Cloud-Vision-Status-Transparenz in den Foto-Details (Spec 0058) ([#255](https://github.com/TheRealKoller/photosort/issues/255)) ([0abab17](https://github.com/TheRealKoller/photosort/commit/0abab1798ea8c1958e3b0f056bc2ce8a0f8be145))

## [0.19.0](https://github.com/TheRealKoller/photosort/compare/v0.18.1...v0.19.0) (2026-08-28)


### Features

* **logging:** strukturiertes Logging fuer Cloud-Vision-Fehler (Spec 0056) ([#247](https://github.com/TheRealKoller/photosort/issues/247)) ([bc1c70c](https://github.com/TheRealKoller/photosort/commit/bc1c70c80c9eae0def70484929450099620d3d16))

## [0.18.1](https://github.com/TheRealKoller/photosort/compare/v0.18.0...v0.18.1) (2026-08-28)


### Bug Fixes

* **compose:** LANDMARK_PROVIDER und MISTRAL_API_KEY durchreichen (Spec 0057) ([#243](https://github.com/TheRealKoller/photosort/issues/243)) ([1d54f9d](https://github.com/TheRealKoller/photosort/commit/1d54f9d57058319d42c5ae18c3fb8de21d120b29))

## [0.18.0](https://github.com/TheRealKoller/photosort/compare/v0.17.0...v0.18.0) (2026-08-28)


### Features

* **github-project-sync:** roadmap.md entfernen, Priorität nativ im GitHub-Project-Board (Spec 0063) ([#239](https://github.com/TheRealKoller/photosort/issues/239)) ([2789717](https://github.com/TheRealKoller/photosort/commit/278971752062be262f2503211d4ca06a2118aab2))
* **github-project-sync:** Status-Lebenszyklus mit Umsetzungsfortschritt (Ready/Todo/In Progress/Review/Done) ([#229](https://github.com/TheRealKoller/photosort/issues/229)) ([c751c0d](https://github.com/TheRealKoller/photosort/commit/c751c0d508043cdd0118d35753b3953e184f8d9f))
* **skills:** Ideen-Pipeline verschlanken — spec-writer Skip-Schwelle lockern, refinement Lohnenswert-Gate ([#230](https://github.com/TheRealKoller/photosort/issues/230)) ([#235](https://github.com/TheRealKoller/photosort/issues/235)) ([eaffe4c](https://github.com/TheRealKoller/photosort/commit/eaffe4cee0c9e1d418ad7a3cff5aa6fc3b80f63c))


### Bug Fixes

* **github-project-sync:** --show-status liest Statusfeld case-insensitiv ([#226](https://github.com/TheRealKoller/photosort/issues/226)) ([793c033](https://github.com/TheRealKoller/photosort/commit/793c033224b3d50d958f416632dfb09abc88d6c5))

## [0.17.0](https://github.com/TheRealKoller/photosort/compare/v0.16.0...v0.17.0) (2026-08-26)


### Features

* Story-Lebenszyklus über GitHub-Issues (Capture/Refinement/Spec trennen) ([#220](https://github.com/TheRealKoller/photosort/issues/220)) ([2d827ee](https://github.com/TheRealKoller/photosort/commit/2d827eee2779b22918fe4c26e29b0a99c7b9c3fb))

## [0.16.0](https://github.com/TheRealKoller/photosort/compare/v0.15.0...v0.16.0) (2026-08-24)


### Features

* **spec-0055:** Remote-Kategorie-Klassifizierung mit Kostenschätzung ([#201](https://github.com/TheRealKoller/photosort/issues/201)) ([0ad636a](https://github.com/TheRealKoller/photosort/commit/0ad636a0380b98b13f6670d1b88ab87bef673059))

## [0.15.0](https://github.com/TheRealKoller/photosort/compare/v0.14.0...v0.15.0) (2026-08-23)


### Features

* **landmark:** Mistral als wählbare Cloud-Provider-Alternative für landmark-Kriterium ([#195](https://github.com/TheRealKoller/photosort/issues/195)) ([b8073fc](https://github.com/TheRealKoller/photosort/commit/b8073fc5fd942fb8d29c4d76195d6ef21c84c854))

## [0.14.0](https://github.com/TheRealKoller/photosort/compare/v0.13.0...v0.14.0) (2026-08-21)


### Features

* **landmark:** Sehenswürdigkeit-Erkennung via Cloud-Vision-API (Spec 0047) ([#181](https://github.com/TheRealKoller/photosort/issues/181)) ([9a8e162](https://github.com/TheRealKoller/photosort/commit/9a8e162a7baf36a36d713710189807f1af6f18ab))


### Bug Fixes

* **frontend:** allow the settings row to wrap on very narrow viewports (review finding) ([9a8e162](https://github.com/TheRealKoller/photosort/commit/9a8e162a7baf36a36d713710189807f1af6f18ab))

## [0.13.0](https://github.com/TheRealKoller/photosort/compare/v0.12.0...v0.13.0) (2026-08-21)


### Features

* **github-project-sync:** natives Status-Feld statt Custom-Field, Inbox-Einbindung ([#173](https://github.com/TheRealKoller/photosort/issues/173)) ([fb09996](https://github.com/TheRealKoller/photosort/commit/fb09996dd1a3eaee2d26252ebccc86a8871bbcfe))
* **github-project-sync:** Zwei-Wege-Sync Feature-Specs ↔ GitHub-Projekt (Spec 0031) ([#115](https://github.com/TheRealKoller/photosort/issues/115)) ([c07414e](https://github.com/TheRealKoller/photosort/commit/c07414ea2bdcc9c9fb240fb7971a02703d015493))


### Bug Fixes

* **github-project-sync:** gh issue create liefert kein JSON, plus Status-Feld-Namenskollision ([#117](https://github.com/TheRealKoller/photosort/issues/117)) ([a04c4ce](https://github.com/TheRealKoller/photosort/commit/a04c4ced6b976da9ef531d812d1ad3880c6fe368))
* **github-project-sync:** Status-Extraktion auf Enum-Schluesselwort begrenzen, Lauf-Resilienz ([#120](https://github.com/TheRealKoller/photosort/issues/120)) ([6f9cd04](https://github.com/TheRealKoller/photosort/commit/6f9cd04e9bea783122d38b6d4052e84a0c27faaf))

## [0.12.0](https://github.com/TheRealKoller/photosort/compare/v0.11.0...v0.12.0) (2026-08-20)


### Features

* Automatisierter Flow als Stepper-Übersicht + Detailseiten (Spec 0042) ([#101](https://github.com/TheRealKoller/photosort/issues/101)) ([a8c8919](https://github.com/TheRealKoller/photosort/commit/a8c8919586fb7d88f194a5a3e4404c28560f9506))
* Bewertungsdetails permanent in Detailansicht + Hover-Auto-Close im Popover (Spec 0041) ([#103](https://github.com/TheRealKoller/photosort/issues/103)) ([871f012](https://github.com/TheRealKoller/photosort/commit/871f012810ee910195612b9c0d02f7d948354962))

## [0.11.0](https://github.com/TheRealKoller/photosort/compare/v0.10.0...v0.11.0) (2026-08-16)


### Features

* Kuratierungs-Tage einzeln und global auf-/zuklappbar ([#100](https://github.com/TheRealKoller/photosort/issues/100)) ([430d757](https://github.com/TheRealKoller/photosort/commit/430d757cef7d62b0a6ea12f84aea23ffe4257dcb))
* Sticky Titelleiste mit Projekt-Kontext-Link ([#99](https://github.com/TheRealKoller/photosort/issues/99)) ([d529a59](https://github.com/TheRealKoller/photosort/commit/d529a59fadc624add3246e77d3e8dba15072fd8c))


### Bug Fixes

* Scan-Statistik Grid-Layout und aufklappbarer Hilfetext ([#97](https://github.com/TheRealKoller/photosort/issues/97)) ([c4827a0](https://github.com/TheRealKoller/photosort/commit/c4827a08ff5ea173932aa140823ea280f2f2b916))

## [0.10.0](https://github.com/TheRealKoller/photosort/compare/v0.9.0...v0.10.0) (2026-08-15)


### Features

* Kuratierung nach Tagen gruppieren, Cluster mit Tageszeit-Ueberschrift ([3925595](https://github.com/TheRealKoller/photosort/commit/3925595ccc2baaab73357bccaab54994ffd94001))
* Kuratierung nach Tagen gruppieren, Cluster mit Tageszeit-Ueberschrift ([9436233](https://github.com/TheRealKoller/photosort/commit/9436233ee4faec4c234a823807d7ba5a72951456))
* timeOfDay-Utility fuer Tag-/Tageszeit-Ableitung aus taken_at ([b8586c7](https://github.com/TheRealKoller/photosort/commit/b8586c7980022c64d13ce37b3d6853b9bb816402))


### Bug Fixes

* Copilot-Review-Findings beheben (PR [#91](https://github.com/TheRealKoller/photosort/issues/91)) ([7ac84c2](https://github.com/TheRealKoller/photosort/commit/7ac84c29a420410057bd49875b61272db600a492))
* Review-Findings zu Spec 0039 beheben ([1bce61b](https://github.com/TheRealKoller/photosort/commit/1bce61bf44902e286c2ab2b1473ace652f9578e9))

## [0.9.0](https://github.com/TheRealKoller/photosort/compare/v0.8.0...v0.9.0) (2026-08-15)


### Features

* Aesthetik-Kriterium (NIMA/MobileNet ueber tensorflow) ([b57f776](https://github.com/TheRealKoller/photosort/commit/b57f7762a3f34eb7f7fba0eb56ca5d6e4b4584ce))
* Gebaeude-Kriterium (classify_scene, EfficientNet-Lite0) ([8006135](https://github.com/TheRealKoller/photosort/commit/8006135b115b1ce4e151bab1fb8ceaa3ae3ea810))
* Goldener-Schnitt-Kriterium (compute_golden_ratio_score) ([995f082](https://github.com/TheRealKoller/photosort/commit/995f0822934d58bf878b3414e209d201b0ebc023))
* Tier-Kriterium (detect_animals, EfficientDet-Lite0) + Goldener-Schnitt-Verdrahtung ([dbecb44](https://github.com/TheRealKoller/photosort/commit/dbecb442401557edab6ac7a10603b96984f7b448))
* Vier zusätzliche Kriterien (Tier, Gebäude, Goldener Schnitt, Ästhetik) ([5e1490f](https://github.com/TheRealKoller/photosort/commit/5e1490f5b7acfd937a16e703a6dd3d065646637b))


### Bug Fixes

* Copilot-Review-Findings beheben (PR [#88](https://github.com/TheRealKoller/photosort/issues/88)) ([95f3ed6](https://github.com/TheRealKoller/photosort/commit/95f3ed609351cb7a536f5069e40d08cbd86ff292))

## [0.8.0](https://github.com/TheRealKoller/photosort/compare/v0.7.0...v0.8.0) (2026-08-15)


### Features

* **api:** criterion_scores und RankingOut.partition_size exponieren ([260672b](https://github.com/TheRealKoller/photosort/commit/260672bf7b79b3fa1ad12a77e2df93c9dbeb15bd))
* **frontend:** api/types.ts um CriterionScoreOut/partition_size erweitern ([79f2cfd](https://github.com/TheRealKoller/photosort/commit/79f2cfd3e4add0bdbb8f12f8c5a9675b343fb7b5))
* **frontend:** CriterionDetailsPopover-Komponente ([3b33e1b](https://github.com/TheRealKoller/photosort/commit/3b33e1b628a93c8deed86e3695a801b34a83951f))
* **frontend:** duennen Radix-Popover-Wrapper ui/popover.tsx ergaenzen ([ddc14fe](https://github.com/TheRealKoller/photosort/commit/ddc14fe8a61beeef5a11cb2e37bdacd301ab8999))
* **frontend:** Info-Popover in CurateCategoriesPage.tsx einbinden ([80e6848](https://github.com/TheRealKoller/photosort/commit/80e68489aab53361dde5289c6052adda4a28ef88))
* **frontend:** Info-Popover in PhotoDetailPage.tsx einbinden ([d539549](https://github.com/TheRealKoller/photosort/commit/d539549f6e957ca0cc13e0ca71b263e7c129e5ae))
* **frontend:** Info-Popover in PhotoGridPage.tsx einbinden ([50f77a6](https://github.com/TheRealKoller/photosort/commit/50f77a6e6061e61344b412c2694bc31d2125c974))


### Bug Fixes

* **frontend:** pointer-events-none auf dem Badge-Overlay, damit die Kachel klickbar bleibt ([5c44016](https://github.com/TheRealKoller/photosort/commit/5c440163090d0a0f6c04f846d20eb046ef7b368b))
* Review-Findings der Runde 0040 beheben ([912e560](https://github.com/TheRealKoller/photosort/commit/912e560df715acd3c53fcd5651669ce60d2fe96c))

## [0.7.0](https://github.com/TheRealKoller/photosort/compare/v0.6.1...v0.7.0) (2026-08-15)


### Features

* frontend anpassung an gateführte pipeline (spec 0037, teil 3/4) ([587d9f2](https://github.com/TheRealKoller/photosort/commit/587d9f2ce1c802c8064ae4ba652bc20d7d5d0bfc))
* gateführte Bewertungs-Pipeline mit Kriterien-Scoring und Kategorie-Kuratierung ([770ea9e](https://github.com/TheRealKoller/photosort/commit/770ea9e0865ce2ed4d10fca72a10fa84903a84f3))
* kategorie-kuratierungs-ansicht /curate mit backfill (spec 0037, teil 4/4) ([495eb67](https://github.com/TheRealKoller/photosort/commit/495eb6716f4ccead8a4afe744828ec5e2f65488e))
* kriterien-datenmodell und rangfolgen-pipeline (spec 0037, teil 1/3) ([2b952ae](https://github.com/TheRealKoller/photosort/commit/2b952ae374040bc2cef5c456764d789d4c9ffe05))


### Bug Fixes

* review-findings aus schritt 4 beheben (spec 0037) ([024d98d](https://github.com/TheRealKoller/photosort/commit/024d98d73a47468d9d921e7784798cd1d1079853))
* stale ALBUM_WORTHY-Vorschläge in Migration bereinigen (Copilot-Review PR [#80](https://github.com/TheRealKoller/photosort/issues/80)) ([e55b83a](https://github.com/TheRealKoller/photosort/commit/e55b83ad5a3d2fbee32216cc137ee0839ea6c0cf))

## [0.6.1](https://github.com/TheRealKoller/photosort/compare/v0.6.0...v0.6.1) (2026-08-14)


### Bug Fixes

* also install libgles2 for mediapipe FaceDetector ([850a431](https://github.com/TheRealKoller/photosort/commit/850a431c73b5bbe9e8a8d7d2ec65685b7124c9ee))
* install libegl1 for mediapipe FaceDetector in CI and Docker image ([8c806b8](https://github.com/TheRealKoller/photosort/commit/8c806b8ef1b5f8d68f45335ac4c9735043aec382))
* libegl1 fehlt für mediapipe FaceDetector in CI/Docker ([5911f9f](https://github.com/TheRealKoller/photosort/commit/5911f9f8f8409f3b6cd218c295a9f4d2d085c1bd))

## [0.6.0](https://github.com/TheRealKoller/photosort/compare/v0.5.0...v0.6.0) (2026-08-13)


### Features

* reine Phase-2a-Klassifikationsfunktion fuer den Scan extrahieren ([fdfb3f5](https://github.com/TheRealKoller/photosort/commit/fdfb3f518dc1a06e20bcd2dd1e87440ffb5c1154))
* scan_download_concurrency-Einstellung hinzufuegen ([70dc2ff](https://github.com/TheRealKoller/photosort/commit/70dc2ff66b36a5ef1522497f795845462b01ef4e))
* Scan-Performance — Enumerationsphase, begrenzte Parallelisierung, echter Prozent-Fortschritt (Spec 0036) ([294295c](https://github.com/TheRealKoller/photosort/commit/294295c65096eadfd840c7eb6c239e4c1b579ad7))
* Scan-Worker auf Zwei-Phasen-Ablauf mit begrenzter Parallelisierung umstellen ([6953490](https://github.com/TheRealKoller/photosort/commit/69534905ada3e3f8a7a77912153c3152fb303f62))
* ScanRun.total_files-Spalte fuer Spec 0036 hinzufuegen ([ca087eb](https://github.com/TheRealKoller/photosort/commit/ca087ebb6e18dd8d99c87f70cce9a316b14ea758))
* ScanSummary.total_files in der Projekt-API exponieren ([c2ee684](https://github.com/TheRealKoller/photosort/commit/c2ee6844fcd653e4b4423a044531b67525531c02))
* zweiphasigen Scan-Fortschritt im Frontend anzeigen ([e841d74](https://github.com/TheRealKoller/photosort/commit/e841d746687c33a9594d57474d8ace0db4e516d4))


### Bug Fixes

* Review-Findings aus Schritt 4 beheben (Spec 0036) ([b99f16c](https://github.com/TheRealKoller/photosort/commit/b99f16ce2f17ad7055456494fa137717ebf014ed))

## [0.5.0](https://github.com/TheRealKoller/photosort/compare/v0.4.0...v0.5.0) (2026-08-09)


### Features

* arq-Registrierung mit grosszuegigem Not-Anker + deaktiviertem Retry (Spec 0034, Schritt 4) ([775b292](https://github.com/TheRealKoller/photosort/commit/775b292c869426808dc9a3d59f6ae4eff796c3fc))
* last_progress_at Pflege an bestehenden Checkpoint-Stellen (Spec 0034, Schritt 3) ([e250108](https://github.com/TheRealKoller/photosort/commit/e2501081096d8a656fc99dab60dc9a239f5c686f))
* last_progress_at Spalte fuer Fortschritts-Watchdog (Spec 0034, Schritt 1) ([b5a209f](https://github.com/TheRealKoller/photosort/commit/b5a209f6214cabdf2cbadf6057a296f8ce6bdd3f))
* reap_stalled_runs Cron-Job als Schicht 2 des Fortschritts-Watchdogs (Spec 0034, Schritt 5) ([02e3d71](https://github.com/TheRealKoller/photosort/commit/02e3d71a032ce7f497d253c31ba67d5c3e08c5ea))
* Scan-Hänger-Detektion - Fortschritts-Watchdog gegen dauerhaft hängende Job-Läufe ([cab52c2](https://github.com/TheRealKoller/photosort/commit/cab52c2876ad5cadbbdd9d42666f51d7ac9354ee))
* Schicht 1 Fortschritts-Watchdog - CancelledError faengt Job-Laeufe ab (Spec 0034, Schritt 2) ([1c525eb](https://github.com/TheRealKoller/photosort/commit/1c525ebb33e8e98af1073c511ea5412e9b3b2f71))
* Zyklenschutz in OpenCloudClient.walk() (Spec 0034, Schritt 6) ([6bb7a19](https://github.com/TheRealKoller/photosort/commit/6bb7a19d696d241d71d301a4b83dc25ad74a0e54))


### Bug Fixes

* Copilot-Review-Funde in reap_stalled_runs/_fail_run beheben (PR [#67](https://github.com/TheRealKoller/photosort/issues/67)) ([6f342e0](https://github.com/TheRealKoller/photosort/commit/6f342e05d9ddedbcbf5f2916c95e69b8989d791d))
* rollback() nach fehlgeschlagenem SELECT in reap_stalled_runs (Review-Fund) ([c40ae5b](https://github.com/TheRealKoller/photosort/commit/c40ae5bc72936170825e5456c60bd6003fa7d048))

## [0.4.0](https://github.com/TheRealKoller/photosort/compare/v0.3.0...v0.4.0) (2026-08-09)


### Features

* gefilterte "Vorschläge ansehen"-Links auf der Projektseite ([e2dc3c9](https://github.com/TheRealKoller/photosort/commit/e2dc3c9bd5d2ebfaaf4b30b61c77a384dd6b22fb))
* idea-sharpener Modellzuweisung und Skip-Logik kalibrieren ([429374d](https://github.com/TheRealKoller/photosort/commit/429374d68289eb695d6ff5ee78b69ae40a087c9a))
* idea-sharpener Modellzuweisung und Skip-Logik kalibrieren (Spec 0032) ([f2f132e](https://github.com/TheRealKoller/photosort/commit/f2f132e29b8de58f4d79764c30d55c84429f6e9f))
* suggested-Filter im Photos-API-Endpunkt (Backend) ([b567855](https://github.com/TheRealKoller/photosort/commit/b5678558985fdbf96fd0b1d3dbf0dc8fd11adb11))
* suggested-Filter in der Foto-Grid-Ansicht (Frontend) ([7fb9428](https://github.com/TheRealKoller/photosort/commit/7fb9428a0363ec063d563c859e6e619d1532274a))
* Vorgeschlagene Fotos filterbar anzeigen (neuer Filter + Links) ([#61](https://github.com/TheRealKoller/photosort/issues/61)) ([130e520](https://github.com/TheRealKoller/photosort/commit/130e5205d8a3d1802b6fee350bbaacea6e16a1cb))


### Bug Fixes

* Review-Findings zu Spec 0032 beheben ([4b1acae](https://github.com/TheRealKoller/photosort/commit/4b1acae0f05c14f72fea5cd537ed5e246e9e4bc7))

## [0.3.0](https://github.com/TheRealKoller/photosort/compare/v0.2.0...v0.3.0) (2026-08-09)


### Features

* add research-engineer agent for structured web research ([#57](https://github.com/TheRealKoller/photosort/issues/57)) ([3d61068](https://github.com/TheRealKoller/photosort/commit/3d61068caeb9b6436bd1d2ff9a6e776fff72d574))

## [0.2.0](https://github.com/TheRealKoller/photosort/compare/v0.1.0...v0.2.0) (2026-08-08)


### Features

* local top-photo selection with category mix (Spec 0024) ([#51](https://github.com/TheRealKoller/photosort/issues/51)) ([61ccac1](https://github.com/TheRealKoller/photosort/commit/61ccac18465afd38c3aac791482ac21291bcb697))
