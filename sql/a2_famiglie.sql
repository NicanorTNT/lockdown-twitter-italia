-- A2. Quanto si è parlato di un tema (calcio, scuola, spesa...) in ciascun giorno?
-- Si esegue una volta per ogni tema di config/famiglie.csv.
-- Risultato: risultati/a2_famiglie.csv
-- $famiglia è il nome del tema, $espressione le sue parole, $giorni i sette giorni coperti per intero.
SELECT
    ora_it::DATE AS giorno,
    $famiglia AS famiglia,
    count(*) AS n,
    avg(regexp_matches(lower(coalesce(testo, '')), $espressione)::INT) AS quota
FROM tweet
WHERE gruppo = 'scritti'
    AND list_contains($giorni, ora_it::DATE)
GROUP BY giorno
ORDER BY giorno
