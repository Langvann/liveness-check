# Liveness-sjekk før domeneinnhøsting

`liveness_check.py` sjekker om domener kan slås opp i DNS og gir et HTTP-svar,
slik at tilgjengeligheten kan vurderes før en innhøsting. Skriptet bruker bare
Pythons standardbibliotek og krever Python 3. Ingen pakker må installeres.

## Kjør eksemplet

Kjør fra denne mappen:

```bash
python3 liveness_check.py eksempel_domener.txt --output eksempel_resultater.tsv
```

`eksempel_domener.txt` inneholder 10 domener: sju vanlige nettsteder og tre
negative eksempler under det reserverte toppdomenet `.invalid`. De tre siste
skal gi `DNS-feil` ved normal DNS-oppløsning. Tilgjengeligheten til de øvrige
avhenger av nettverk og nettstedene ved kjøring; listen er ikke en fasit for
hvilke nettsteder som svarer.

Fremdrift og en oppsummering vises i terminalen. Resultatene lagres fortløpende
i `eksempel_resultater.tsv`. En eksisterende resultatfil overskrives.

## Inputformat

Bruk en UTF-8-tekstfil med ett domenenavn eller én HTTP(S)-URL per linje.
Du kan også oppgi en ID foran adressen, skilt med mellomrom eller tabulator:

```text
# Kommentarer og tomme linjer ignoreres
nb.no
https://www.nb.no/
123 https://www.nb.no/
```

Adresser uten protokoll sjekkes med HTTPS. Skriptet prøver ikke automatisk
HTTP hvis HTTPS feiler. HTTP kan angis eksplisitt med `http://`.

## Innstillinger

```bash
python3 liveness_check.py eksempel_domener.txt --timeout 5 --workers 5 --limit 10 --output eksempel_resultater.tsv
```

| Argument | Betydning | Standard |
| --- | --- | --- |
| `input` | Fil med domener/URL-er, eventuelt med ID | `unknown_errors_seeds.txt` ved siden av skriptet |
| `--output` | TSV-fil med resultater | `liveness_results.tsv` ved siden av skriptet |
| `--timeout` | HTTP-timeout i sekunder | `10` |
| `--workers` | Antall parallelle sjekker | `10` |
| `--limit` | Sjekk bare de første N oppføringene; kommentarer og tomme linjer teller ikke | Alle |

Standard-inputfilen følger ikke med. Oppgi derfor `eksempel_domener.txt` eller
en egen fil når du kjører skriptet. `--timeout`, `--workers` og `--limit` må
være positive heltall. DNS-oppslag bruker operativsystemets tidsgrenser, så
`--timeout` setter ingen samlet tidsgrense for en sjekk.

Se også `python3 liveness_check.py --help`.

## Tolk resultatene

| Kategori | Betydning |
| --- | --- |
| `Svarer` | Et HTTP-svar ble mottatt, også ved status som 403, 404 eller 500. |
| `DNS-feil` | Domenet kunne ikke slås opp i DNS. |
| `Svarer ikke` | DNS-oppslaget lyktes, men HTTP(S)-forespørselen feilet, for eksempel ved timeout, tilkoblingsfeil eller sertifikatfeil. |
| `Ugyldig adresse` | Adressen kunne ikke tolkes som et domenenavn eller en HTTP(S)-URL. |

TSV-filen har kolonnene `id`, `url`, `kategori`, `http_status`, `svar_url` og
`melding`. `svar_url` viser URL-en som svarte etter eventuelle omdirigeringer.
Resultatene kommer i den rekkefølgen sjekkene fullføres, som kan avvike fra
rekkefølgen i inputfilen.

Sjekken følger omdirigeringer og sender forespørsler direkte uten miljøets
proxyinnstillinger. Den tester tilgjengelighet, ikke innhold, JavaScript eller
om nettstedet kan høstes fullstendig. Et HTTP-svar alene betyr derfor ikke at
innhøstingen vil lykkes. Nettverksfeil kan være midlertidige.
