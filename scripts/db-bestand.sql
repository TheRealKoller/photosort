-- Bestandsabfrage.
-- Liefert eine vergleichbare Ausgabe des Datenbankbestands: vor und nach einer Sicherung,
-- Wiederherstellung oder dem Umzug auf eine neue Hauptversion muss sie Zeichen fuer Zeichen
-- gleich sein. Vorher in den postgres-Container kopieren (Host-Weg; in Dockhand per Dateiupload
-- an denselben Pfad), dann dort ausfuehren (Unix-Socket, keine Zugangsdaten im Befehl):
--   docker compose cp scripts/db-bestand.sql postgres:/tmp/db-bestand.sql
--   psql -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/db-bestand.sql
-- Die Ausgabe der echten Instanz traegt Projektnamen: nicht in Issues oder Pull Requests kopieren.

-- Ein Fehler in der Abfrage bricht sie ab, statt eine halbe Ausgabe zu liefern, die sich mit der
-- vollstaendigen vergleichen liesse.
\set ON_ERROR_STOP on
\set QUIET 1
-- Feste Sitzung: die Textdarstellung von Zeitstempeln, Intervallen, Gleitkommazahlen und
-- Binaerdaten haengt sonst von Server- bzw. Client-Einstellungen ab.
SET TimeZone = 'UTC';
SET DateStyle = 'ISO, YMD';
SET IntervalStyle = 'postgres';
SET extra_float_digits = 1;
SET bytea_output = 'hex';

-- Je Tabelle: Name, Zeilenzahl, Pruefsumme ueber alle Zeilen (Reihenfolge unter COLLATE "C").
-- Tabellennamen gelangen nur ueber %I in die dynamische Abfrage.
SELECT 'tabelle|' || c.relname || '|' || x.n || '|' || x.h
FROM pg_class AS c
JOIN pg_namespace AS ns ON ns.oid = c.relnamespace
CROSS JOIN LATERAL (
    SELECT
        (xpath('/row/n/text()', r))[1]::text AS n,
        coalesce((xpath('/row/h/text()', r))[1]::text, '-') AS h
    FROM query_to_xml(
        format(
            'SELECT count(*) AS n, md5(string_agg(t::text, %L ORDER BY t::text COLLATE "C")) AS h'
            ' FROM public.%I AS t',
            '|',
            c.relname
        ),
        false, true, ''
    ) AS r
) AS x
WHERE ns.nspname = 'public' AND c.relkind IN ('r', 'p')
ORDER BY c.relname COLLATE "C";

-- Je Sequenz der aktuelle Stand (ohne ihn wuerde eine Wiederherstellung neue IDs doppelt vergeben).
SELECT 'sequenz|' || sequencename || '|' || coalesce(last_value::text, '-')
FROM pg_sequences
WHERE schemaname = 'public'
ORDER BY sequencename COLLATE "C";

-- Fotozahl je Projekt, fuer die Sichtprobe in der Oberflaeche.
SELECT 'projekt|' || p.id || '|' || p.name || '|' || count(ph.id)
FROM public.projects AS p
LEFT JOIN public.photos AS ph ON ph.project_id = p.id
GROUP BY p.id, p.name
ORDER BY p.id;
