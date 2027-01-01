-- A4. A che ora si twitta, e come cambia la giornata durante il lockdown?
-- Risultato: risultati/a4_orario.csv, da cui lockdown/analisi.py calcola anche a4_giornate.csv
-- $giorni sono i sette giorni coperti per intero.
SELECT
    ora_it::DATE AS giorno,
    hour(ora_it) AS ora,
    gruppo,
    count(*) AS n,
    count(*) / sum(count(*)) OVER (PARTITION BY giorno, gruppo) AS quota -- parte dei tweet di quel giorno
FROM tweet
WHERE list_contains($giorni, ora_it::DATE)
GROUP BY 1, 2, 3
ORDER BY giorno, gruppo, ora
