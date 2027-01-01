-- A3. Come hanno reagito i tweet all'annuncio di «Io resto a casa», la sera del 9 marzo?
-- Risultato: risultati/a3_annuncio_9_marzo.csv
-- $inizio e $fine delimitano la serata (ora italiana), $stretto è l'elenco di parole sul Covid.
SELECT
    time_bucket(INTERVAL 5 MINUTE, ora_it) AS ora,
    gruppo,
    count(*) AS n,
    avg(regexp_matches(coalesce(testo, ''), $stretto)::INT) AS covid
FROM tweet
WHERE ora_it >= $inizio
    AND ora_it < $fine
GROUP BY ALL
ORDER BY ora, gruppo
