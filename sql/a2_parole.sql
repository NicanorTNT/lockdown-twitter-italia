-- A2. Quali parole si usano nei giorni scelti, in quanti tweet e da quanti account?
-- Si esegue due volte, per marzo e per aprile: il confronto tra le due (log-odds) è in lockdown/analisi.py.
-- Risultato: risultati/a2_parole.csv
-- $giorni sono i giorni da leggere, $quanti i tweet del campione, $parola che cosa conta come parola.
WITH campione AS (
    -- L'ordine per hash sceglie tweet a caso, ma sempre gli stessi. Link, menzioni e hashtag si tolgono.
    SELECT
        id_tweet,
        utente,
        lower(regexp_replace(testo, 'https?://\S+|[@#]\w+', ' ', 'g')) AS testo
    FROM tweet
    WHERE gruppo = 'scritti'
        AND testo IS NOT NULL
        AND list_contains($giorni, ora_it::DATE)
    ORDER BY hash(id_tweet)
    LIMIT $quanti
),

parole AS (
    -- Una riga per parola: se è ripetuta nello stesso tweet conta una volta sola.
    SELECT
        utente,
        unnest(list_distinct(regexp_extract_all(testo, $parola))) AS termine
    FROM campione
)

SELECT
    termine,
    count(*) AS n,
    count(DISTINCT utente) AS account
FROM parole
GROUP BY termine
