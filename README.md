# L'Italia in lockdown, un tweet alla volta

Quanto spazio ha occupato il Covid nelle conversazioni degli italiani, e quando si è ricominciato a parlare d'altro? Ho provato a rispondere con 29.082.898 tweet in italiano, di qualsiasi argomento, scritti tra il 9 marzo e l'8 aprile 2020.

## The story, in English

In March 2020, as Italy went into lockdown, I collected Italian tweets. Not tweets about Covid: all the Italian tweets I could get, on any topic. That makes it possible to ask how much of the conversation Covid really took up.

At the start of the lockdown, 9.1% of written tweets and 30.3% of retweets mentioned it. Twenty-four days later the shares had fallen to 5.4% and 14.7%. Counting tweets that discuss it without naming it, I estimate the real share of written tweets was roughly twice as high, and it fell just as clearly. People were not tweeting less, they were tweeting about something else: welfare payments, TV series, Easter.

Some moments left a mark you can see minute by minute. Every day at 6 pm, when the daily figures came out, tweets about deaths and recoveries more than doubled within half an hour. It happened on all 14 days I could check.

A keyword filter misses tweets that never name Covid, so I trained a small classifier to look for them. On 400 tweets it had never seen, keywords alone found 49% of the Covid tweets; keywords plus the model found 73%, with 89% of the flagged tweets correct. Those 400 tweets were labelled automatically, not by hand.

I also tested whether an off-the-shelf emotion model could track the mood of the lockdown. It could not. It stayed below the reliability threshold I had set in advance, and the two sets of labels used as a reference (an automatic one and my own) agreed on only 39 tweets out of 100. So I report the failure instead of a chart.

*The repository contains only aggregated results. The tweets themselves are not included, because they belong to the people who wrote them.*

## La pagina

![Su 100 tweet scritti, 9 nominano il Covid il 10 marzo e 5 il 3 aprile](docs/immagini/quota.png)

*Tweet scritti, cioè senza i retweet. In blu quelli che nominano il Covid.*

La pagina è [docs/index.html](docs/index.html): è un unico file, si scarica e si apre nel browser, anche senza connessione. Racconta i risultati principali, ognuno con un solo grafico. Le verifiche più tecniche sono in fondo e si aprono con un clic. I numeri sono quelli veri, in forma aggregata.

## Risultati

- **In 24 giorni il Covid perde quasi metà del suo spazio.** Tra il 10 marzo e il 3 aprile chi lo nomina passa dal 9,1% al 5,4% dei tweet scritti, e dal 30,3% al 14,7% dei retweet. Con un elenco di parole più largo il calo resta: dal 10,6% al 6,2% e dal 34,4% al 16,3%.
- **Si rilancia più di quanto si discuta.** Il 10 marzo nominava il Covid il 30,3% dei retweet e il 20,7% dei tweet originali, ma solo il 3,4% delle risposte. Nelle risposte però se ne parla spesso senza nominarlo, quindi il divario reale è più piccolo.
- **Dalle chiusure alla vita in casa.** A marzo dominano «chiudere», «supermercati», «zona rossa». Ad aprile crescono l'INPS, lo scandalo dei gruppi Telegram, le serie TV, la Pasqua. Il calcio scende dall'1,1% allo 0,6% dei tweet scritti.
- **Si fa un po' più tardi.** I tweet scritti tra mezzanotte e le 6 erano tra il 12,5% e il 14,1% il 10 e 11 marzo, e tra il 14,9% e il 16,7% nei giorni successivi.

## L'effetto delle 18

![Tweet con parole del bollettino, minuto per minuto](docs/immagini/bollettino.png)

Ogni giorno alle 18 la Protezione Civile comunicava i dati. Nella mezz'ora successiva i tweet scritti che citano morti, guariti o contagi passano dall'1,0% al 2,4%: 1,45 punti in più, con un intervallo al 95% tra 1,13 e 1,79. Succede in tutti i 14 giorni osservati: il grafico ne mostra la media. Il 9 marzo però l'aumento è minimo in quella mezz'ora e arriva soprattutto dopo le 18:30.

Per capire se dipende davvero dal bollettino ho ripetuto lo stesso calcolo alle 17:30 e alle 18:30: in entrambi i casi la differenza è molto più piccola.

## La sera del 9 marzo

![Tweet ogni cinque minuti la sera del 9 marzo](docs/immagini/annuncio.png)

[Dopo le 21:30](https://www.quotidiano.net/cronaca/coronavirus-italia-aggiornamenti-5e04c005) il presidente del Consiglio Conte annuncia «Io resto a casa». Alle 21:40 nomina il Covid il 19,5% dei tweet scritti, circa il doppio di dieci minuti prima. Alle 21:55 si arriva a 9.178 tweet scritti in cinque minuti, il massimo della serata.

## Chi rilancia chi?

![Retweet che vanno a un gruppo diverso, il 10 marzo e il 3 aprile](docs/immagini/rete.png)

*Un gruppo è un insieme di account che si ritwittano soprattutto tra loro. Lo trova un algoritmo.*

Ho costruito una rete per ciascuno dei sette giorni completi, sempre con lo stesso numero di retweet estratti a caso.

- **L'attenzione va a pochi.** L'1% di account più ritwittati riceve il 48,3% dei retweet il 10 marzo e il 46,6% il 3 aprile. Il 10 marzo bastano 635 account su 56.830 ritwittati per arrivare a metà del totale.
- **I gruppi si rilanciano sempre meno tra loro.** I retweet tra gruppi diversi scendono dal 20,0% al 14,5%. La separazione (modularità) sale da 0,61 a 0,68, mentre in una rete casuale equivalente resta quasi ferma, da 0,20 a 0,19.
- **Il Covid attraversa i gruppi più degli altri argomenti:** 25,5% contro 12,2% il 10 marzo, 18,4% contro 9,8% il 3 aprile. In parte può dipendere dal fatto che i retweet sul Covid si concentrano su meno account.

**Un errore evitato.** Nella prima versione molti «gruppi» erano solo il pubblico di un singolo tweet virale: migliaia di account con un unico retweet in comune. Gruppi e argomenti sono quindi calcolati sul nucleo più attivo, cioè su chi nella giornata ha ritwittato almeno tre autori diversi. L'andamento è lo stesso anche con tutti gli account.

## Quanti tweet sfuggono al filtro?

Il filtro cerca parole come «coronavirus» o «quarantena», quindi non vede chi parla di Covid senza nominarlo. Per misurare l'errore, 300 tweet scritti sono stati etichettati uno per uno in automatico, senza usare le decisioni del filtro.

| Tweet scritti sul Covid | 10-11 marzo | 2-3 aprile |
|---|---|---|
| Trovati dal filtro | 9,3% | 5,3% |
| Stimati con le etichette | **23%** | **10%** |
| Intervallo al 95% | 19%-29% | 8%-14% |

Secondo queste etichette, tutti i 70 tweet trovati dal filtro parlavano davvero di Covid, ma il filtro vede solo circa la metà dei tweet sul Covid. **Il calo è confermato**, anche contando come «sul Covid» tutti i casi dubbi. Le percentuali di questo progetto vanno quindi lette come un minimo.

**Il mio ricontrollo.** Ho letto 50 di quei tweet senza vedere le etichette automatiche. Una regola fissata prima diceva di tenere la stima solo con un accordo (kappa di Cohen) di almeno 0,60 sui tweet senza dubbi.

| Confronto | Giudizi uguali | Kappa | Intervallo al 95% |
|---|---|---|---|
| Senza i casi dubbi | 36 su 41 | **0,75** | 0,51-0,95 |
| Con tutte e tre le risposte | 37 su 50 | 0,55 | 0,34-0,74 |

L'accordo è buono sui casi chiari e più debole sui dubbi, e con 50 tweet resta incerto. Usando i miei giudizi al posto di quelli automatici, il calo va dal 23% al 12% e resta confermato. Se però tutti i dubbi contano come «sul Covid», resta solo per poco: l'intervallo arriva quasi a zero.

## Un modello trova i tweet che il filtro perde?

Sì. Ho aggiunto al filtro un modello che guarda il significato della frase: i tweet trovati dalle parole restano, e il modello cerca tra gli altri. Metrica, soglie e tweet della prova sono stati decisi prima di vedere i risultati.

| Su 400 tweet mai usati prima | Solo parole | Parole e modello |
|---|---|---|
| Tweet sul Covid trovati | 49% | **73%** |
| Segnalati che sono giusti | **100%** | 89% |
| F1 (unisce le due misure, 1 è perfetto) | 0,66 | **0,80** |
| Intervallo al 95% dell'F1 | 0,60-0,73 | 0,73-0,86 |

Il vantaggio in F1 è di 0,14, con un intervallo al 95% tra 0,07 e 0,20. La regola era: il modello vince se tutto l'intervallo è sopra zero e se almeno 80 segnalati su 100 sono giusti. Contando come «sul Covid» anche i casi dubbi, il vantaggio resta: i tweet trovati passano dal 33% al 52%.

- **Come è fatto.** [MiniLM](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) trasforma ogni tweet in numeri che ne riassumono il significato, e una regressione logistica impara da 1.100 esempi etichettati in automatico. Sugli esempi ha superato un modello più semplice, che guarda solo gruppi di lettere (F1 0,77 contro 0,74). Solo il migliore è arrivato alla prova.
- **Come è stata etichettata la prova.** Con una seconda etichettatura automatica, che non conosceva il filtro né le prime risposte. Per controllarla, tra i suoi tweet ho nascosto i 50 che avevo già letto io. Tolti i dubbi, i nostri giudizi coincidono in 36 su 42 (kappa 0,71, intervallo 0,47-0,90); con tutte e tre le risposte in 37 su 50 (kappa 0,55, intervallo 0,35-0,74).
- **Che cosa non cambia.** Gli altri numeri del progetto usano ancora solo il filtro. Il modello è provato sui tweet scritti, non sui retweet, e non giorno per giorno.

## Ci si può fidare dei modelli automatici?

Due domande su tweet originali dei sette giorni completi: un modello riesce a riconoscere le emozioni? E per trovare gli argomenti serve davvero il metodo più recente?

### Le emozioni: le etichette non concordano, e il modello non basta

![Affidabilità di FEEL-IT per ogni emozione, con due serie di etichette](docs/immagini/emozioni.png)

[FEEL-IT](https://github.com/MilaNLProc/feel-it) è un modello addestrato a riconoscere rabbia, paura, gioia e tristezza nei tweet italiani. L'ho confrontato con [ELIta](https://github.com/elianadipalma/ELIta), un semplice dizionario di parole ed emoji. Per avere un metro, 800 tweet sono stati etichettati uno per uno in automatico, prima di far girare i modelli. Poi io ne ho letti 100 senza vedere quelle etichette.

**Le due serie di etichette concordano poco.** I giudizi coincidono in 39 casi su 100 (kappa 0,21, intervallo al 95% tra 0,12 e 0,30). Io vedo un'emozione in 78 tweet, l'etichettatura automatica in 27. Avevo deciso prima che sotto un kappa di 0,60 i numeri sulle emozioni sarebbero stati presentati come incerti: è il caso di questa tabella.

| F1 (1 è perfetto) | Etichette | Rabbia | Paura | Gioia | Tristezza |
|---|---|---|---|---|---|
| FEEL-IT | Automatiche (800) | 0,41 | 0,07 | 0,41 | 0,15 |
| FEEL-IT | Mie (100) | 0,36 | 0,12 | 0,53 | 0,11 |
| FEEL-IT che può astenersi | Automatiche (800) | 0,48 | 0,00 | 0,45 | 0,12 |
| FEEL-IT che può astenersi | Mie (100) | 0,36 | 0,00 | 0,42 | 0,09 |
| Dizionario ELIta | Automatiche (800) | 0,07 | 0,04 | 0,36 | 0,03 |
| Dizionario ELIta | Mie (100) | 0,00 | 0,00 | 0,49 | 0,00 |

- **La conclusione che regge con entrambe:** nessuna emozione arriva a un F1 di 0,60, il minimo deciso prima per pubblicarne l'andamento nel tempo. Quindi qui non c'è un grafico delle emozioni durante il lockdown. Per la gioia, con le mie letture, il risultato è meno netto: 0,53, con un intervallo che arriva a 0,66.
- **Una conclusione che non regge.** Sui soli tweet con un'emozione, FEEL-IT sembrava riconoscere bene rabbia e gioia: 0,84 per entrambe con le etichette automatiche. Con le mie scende a 0,42 e 0,62.
- **Un limite del modello.** FEEL-IT assegna sempre un'emozione, anche ai 581 tweet su 800 che per l'etichettatura automatica non ne esprimono una chiara (100% di falsi allarmi). Lasciandolo astenere quando è poco sicuro si scende al 46%; con il dizionario si arriva al 52%.

### I temi: più leggibili o più stabili

[BERTopic](https://github.com/MaartenGr/BERTopic) raggruppa i tweet con un modello linguistico, NMF guarda solo quali parole compaiono insieme. Hanno ricevuto gli stessi 35.000 tweet, le stesse parole e lo stesso numero di temi.

| Misura | BERTopic | NMF |
|---|---|---|
| Temi giudicati chiari | **13 su 20** | 8 su 20 |
| Tweet in un tema chiaro | **39%** | 32% |
| Tweet che ricevono un tema qualsiasi | 54% | **98%** |
| Stabilità: temi uguali rifacendo i calcoli (da 0 a 1) | 0,40 | **0,63** |
| Coerenza: le parole compaiono davvero insieme (da −1 a 1) | -0,11 | **0,03** |
| Tempo di calcolo | 40 secondi, più circa un minuto di preparazione | **3 secondi** |

**La complessità in più serve, ma solo per leggere.** BERTopic trova temi riconoscibili che a NMF sfuggono, come cucina, scuola e religione. NMF assegna quasi tutti i tweet, ma il 35% finisce in un unico tema generico («giorni, persone, gente»). BERTopic è adatto a esplorare. Per misurare un andamento nel tempo nessuno dei due è abbastanza stabile: per questo i temi seguiti giorno per giorno sono quelli definiti [a mano](config/famiglie.csv).

**Come sono stati giudicati.** La stabilità confronta cinque prove, ciascuna su un 80% diverso dei tweet. La coerenza è misurata su altri 35.000 tweet. Quali temi sono chiari è stato deciso in automatico, su una lista mescolata senza il nome del metodo. BERTopic è stato usato quasi con le impostazioni di base: regolandolo meglio potrebbe andare meglio.

## Scelte sui dati

- **Raccolta.** I tweet sono stati scaricati tra dicembre 2019 e aprile 2020 con il pacchetto R `rtweet`, cercando tutto ciò che Twitter riconosceva come italiano (`lang:it`).
- **Copie.** Su 30.410.382 righe raccolte, 961.624 erano tweet scaricati due volte. Contano una volta sola.
- **Continuità.** Il programma controlla che dentro ogni periodo non ci siano pause oltre i 5 minuti, e si ferma se ne trova.
- **Confronti.** Usano solo i sette giorni coperti per intero: 10, 11, 19, 23 e 28 marzo, 2 e 3 aprile. Al 2 aprile mancano i primi 15 minuti.
- **Tweet scritti e retweet** sono sempre separati: un solo tweet virale può valere migliaia di retweet.
- **Parole sul Covid.** Ci sono un elenco [stretto](config/covid_stretto.txt), usato per i numeri principali, e uno [largo](config/covid_largo.txt), usato per verificarli. I temi sono definiti in [famiglie.csv](config/famiglie.csv).
- **Parole che distinguono marzo da aprile.** Sono scelte con il metodo di Monroe, Colaresi e Quinn (2008), che evita di dare troppo peso alle parole rare.

## Come funziona

| Passaggio | File | Cosa fa |
|---|---|---|
| 1 | [rdata.py](lockdown/rdata.py) | Legge i file di R senza bisogno di R, una colonna alla volta |
| 2 | [converti.py](lockdown/converti.py) | Salva i tweet in Parquet e sostituisce gli utenti con un codice |
| 3 | [pulisci.py](lockdown/pulisci.py) | Toglie le copie e controlla che non ci siano buchi |
| 4 | [analisi.py](lockdown/analisi.py) | Esegue le query di [sql](sql) con DuckDB e calcola le tabelle in [risultati](risultati) |
| 5 | [rete.py](lockdown/rete.py) | Costruisce la rete dei retweet e ne salva solo le misure |
| 6 | [testi.py](lockdown/testi.py) | Scrive le conclusioni e si ferma se i dati non le confermano più |
| 7 | [dashboard.py](lockdown/dashboard.py) | Crea la pagina HTML dai file in [web](web) |
| 8 | [validazione.py](lockdown/validazione.py) | Sceglie i tweet da rileggere e misura gli errori del filtro |
| 9 | [classificatore.py](lockdown/classificatore.py) | Addestra il modello che cerca i tweet sul Covid sfuggiti al filtro e lo mette alla prova |
| 10 | [temi.py](lockdown/temi.py) | Confronta due metodi che trovano i temi da soli |
| 11 | [emozioni.py](lockdown/emozioni.py) | Misura quanto sono affidabili i metodi che riconoscono le emozioni |
| 12 | [privacy.py](lockdown/privacy.py) | Controlla che non ci siano dati personali da pubblicare |
| 13 | [archivia.py](lockdown/archivia.py) | Riunisce i file originali in un solo archivio privato e lo verifica valore per valore |

## Le query SQL

I conteggi sui 29 milioni di tweet sono in SQL, con DuckDB. Ogni query sta in un file della cartella [sql](sql) e comincia con la domanda a cui risponde. [analisi.py](lockdown/analisi.py) le legge da lì e aggiunge i calcoli successivi, come gli intervalli di confidenza. I nomi con il `$` sono i valori passati da Python, `tweet` è la vista definita in [db.py](lockdown/db.py).

Una query con una funzione finestra, che calcola come si distribuiscono i tweet nella giornata:

```sql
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
```

E una in due passaggi, che conta le parole una sola volta per tweet su un campione sempre uguale:

```sql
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
```

## Il report Power BI

![Pagina del report: quota di tweet che nominano il Covid](docs/immagini/powerbi.jpg)

In [powerbi](powerbi) c'è un report con tre pagine: il calo, l'effetto delle 18 e i temi giorno per giorno. Usa solo le tabelle aggregate di [risultati](risultati).

- **Modello a stella.** Tre tabelle di dati ([quote](powerbi/Lockdown.SemanticModel/definition/tables/Quote.tmdl), [minuti](powerbi/Lockdown.SemanticModel/definition/tables/Minuti.tmdl) e [temi](powerbi/Lockdown.SemanticModel/definition/tables/Temi.tmdl)) si collegano a una tabella dei giorni. Le prime due anche a una che distingue tweet scritti e retweet.
- **Misure DAX.** Le quote sono medie pesate sul numero di tweet. Nella media dei 14 giorni ogni giorno pesa uguale, come nel calcolo in Python.
- **Titoli che seguono i filtri.** Scegliendo i retweet o un altro tema, la frase in alto si aggiorna con i numeri giusti.

Per aprirlo serve Power BI Desktop, che è gratuito e solo per Windows. Si apre `powerbi/Lockdown.pbip`, si scrive nel parametro `Cartella` il percorso di `risultati` sul proprio computer (con la barra finale) e si aggiornano i dati.

## Provarlo

Serve Python 3.11 o successivo. I tweet veri non sono inclusi, quindi l'esempio usa tweet, utenti e quantità **inventati**:

```
pip install -r requirements.txt
python esempio/genera_dati.py
python -m lockdown.analisi --esempio
python -m lockdown.rete --esempio
python -m lockdown.dashboard --esempio
python -m pytest
```

La pagina di esempio viene creata in `dati/dashboard_esempio.html`. Per ricreare quella vera dalle tabelle pubblicate basta `python -m lockdown.dashboard`. I confronti tra modelli richiedono in più [requirements-modelli.txt](requirements-modelli.txt), circa 2,2 GB, e i modelli scaricati da Hugging Face: qui non sono inclusi.

## Perché questi grafici

La prima versione era un cruscotto con filtri e 17 riquadri tutti uguali: completo, ma difficile da capire. L'ho rifatta con tre regole.

- **Un grafico per ogni risposta.** Il titolo dice la conclusione, il grafico la dimostra. Il resto è in fondo, per chi vuole controllare.
- **Unità che si capiscono subito.** «9 tweet su 100» invece di una percentuale su un asse, «10 volte più usata» invece di una scala logaritmica.
- **Ogni colore ha un compito.** Blu per il dato, grigio per il confronto, giallo solo per il momento in cui succede qualcosa.

I giorni sono alla loro distanza reale, perché quelli completi sono solo sette. I gruppi della rete sono in tabelle colorate e non in una rete di cerchi: in [uno studio su reti molto più grandi](https://arxiv.org/abs/2208.04458) le griglie sono risultate le più affidabili da leggere. Le regole generali vengono da *Fundamentals of Data Visualization* di [Claus Wilke](https://clauswilke.com/dataviz/) e dagli errori comuni raccolti da [Data to Viz](https://github.com/holtzy/dataviz-caveat-flashcards).

## Dati, diritti e privacy

- Nel repository non ci sono tweet, nomi utente, ID o codici degli utenti: solo conteggi e percentuali.
- Ogni valore è calcolato su almeno 100 tweet, tranne i conteggi della [verifica del filtro](risultati/a1_verifica_strati.csv), del [classificatore](risultati/a5_classificatore_strati.csv) e delle emozioni ([prima lettura](risultati/b2_misure.csv) e [ricontrollo](risultati/b2_misure_ricontrollate.csv)), e ogni parola pubblicata è usata da almeno 50 account diversi.
- I nomi propri di persona sono stati tolti dall'elenco delle parole, tranne quelli di chi aveva un ruolo pubblico nell'emergenza.
- Della rete dei retweet si pubblicano solo misure complessive e gruppi di almeno 1.000 account, descritti dai temi. Non ci sono nomi, classifiche o etichette politiche, e sono esclusi i gruppi che ruotano intorno a una sola persona.
- Le analisi non usano mai nomi, biografie e località degli utenti. Restano solo nei file originali e nel loro archivio, che è privato.

## Limiti

- Il filtro vede solo chi nomina il Covid, cioè circa la metà dei tweet che ne parlano. La stima viene da 300 tweet etichettati in automatico, non alla cieca rispetto ai risultati del progetto: ne ho ricontrollati io 50, e i retweet non sono stati verificati.
- Anche la prova del classificatore è stata etichettata in automatico. L'unico controllo a mano sono i 50 tweet letti da me, e tra i tweet senza parole sospette quelli sul Covid sono pochi (14 su 250).
- Manca un vero «prima»: di dicembre 2019 ci sono solo circa 10 ore, quasi tutte notturne. Si vede come la conversazione è cambiata *durante* il lockdown, non *a causa* del lockdown.
- Non esistono giorni senza bollettino con cui confrontare l'effetto delle 18.
- Il 28 marzo è un sabato, gli altri giorni completi sono feriali.
- Chi twitta non rappresenta tutta la popolazione, e pochi account molto attivi possono pesare parecchio.
- Un retweet non è un'approvazione, e un gruppo nella rete non è per forza una comunità reale. I gruppi dipendono anche dall'algoritmo di Leiden: ripetendolo si ottengono divisioni simili, non identiche.
- Gli 800 tweet delle emozioni sono stati etichettati in automatico. Io ne ho letti 100 e spesso ho dato un giudizio diverso, quindi quei numeri sono incerti. Paura (13 tweet) e tristezza (25) sono rare, quindi i loro valori sono molto incerti.
- La lingua è riconosciuta da Twitter, che a volte sbaglia: tra le parole di aprile ce ne sono alcune straniere.

## Licenza

Il codice è distribuito con [licenza MIT](LICENSE). La licenza non riguarda i contenuti di Twitter.
