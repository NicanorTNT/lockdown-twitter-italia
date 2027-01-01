-- A1. Quanto spazio ha occupato il Covid, ora per ora?
-- Risultato: risultati/a1_quota_oraria.csv
-- $stretto e $largo sono gli elenchi di parole sul Covid in config/, uniti in un'unica espressione.
SELECT
    periodo,
    date_trunc('hour', ora_it) AS ora,
    gruppo,                                                             -- 'scritti' oppure 'retweet'
    count(*) AS n,
    avg(regexp_matches(coalesce(testo, ''), $stretto)::INT) AS stretto, -- quota di tweet che nominano il Covid
    avg(regexp_matches(coalesce(testo, ''), $largo)::INT) AS largo
FROM tweet
GROUP BY ALL
ORDER BY ora, gruppo
