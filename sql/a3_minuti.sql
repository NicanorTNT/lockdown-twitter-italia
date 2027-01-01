-- A3. Che cosa succede, minuto per minuto, quando alle 18 arriva il bollettino?
-- Risultato: risultati/a3_minuti.csv, da cui lockdown/analisi.py calcola anche a3_effetto.csv
-- $giorni sono i giorni osservati alle 18, $stretto le parole sul Covid, $bollettino quelle del bollettino.
SELECT
    ora_it::DATE AS giorno,
    strftime(ora_it, '%H:%M') AS minuto,
    gruppo,
    count(*) AS n,
    avg(regexp_matches(coalesce(testo, ''), $stretto)::INT) AS covid,
    avg(regexp_matches(coalesce(testo, ''), $bollettino)::INT) AS bollettino
FROM tweet
WHERE list_contains($giorni, ora_it::DATE)
    AND strftime(ora_it, '%H:%M') BETWEEN '17:00' AND '19:29'
GROUP BY ALL
ORDER BY giorno, minuto, gruppo
