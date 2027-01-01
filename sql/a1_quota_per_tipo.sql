-- A1. Il Covid compare di più nei tweet originali, nelle risposte o nei retweet?
-- Risultato: risultati/a1_quota_per_tipo.csv
-- $giorni sono i sette giorni coperti per intero, $stretto e $largo gli elenchi di parole sul Covid.
SELECT
    ora_it::DATE AS giorno,
    tipo,
    count(*) AS n,
    avg(regexp_matches(coalesce(testo, ''), $stretto)::INT) AS stretto,
    avg(regexp_matches(coalesce(testo, ''), $largo)::INT) AS largo
FROM tweet
WHERE list_contains($giorni, ora_it::DATE)
GROUP BY 1, 2
ORDER BY 1, 2
