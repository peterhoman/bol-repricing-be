# CLAUDE.md — Bol.com BE Repricing (Dreamhouse&Garden)

Complete projectcontext voor elke nieuwe chat/sessie. Dit bestand is zelfstandig:
alles wat je nodig hebt om direct aan het werk te kunnen staat hierin.

## Scope — lees dit eerst

**Dit project werkt UITSLUITEND voor het Bol.com BELGIË-account, verkoper
"Dreamhouse&Garden".** Er bestaat een apart zusterproject `bol-repricing`
(NL/Tiptopshop) met een eigen chat, eigen repo, eigen formules en eigen
Channable-feed. **Raak dat NL-project nooit aan vanuit deze chat** — ook niet
voor een "identieke" bugfix; meld het alleen aan Peter zodat de NL-chat het
oppakt.

## Kernfeiten

- Marketplace: **bol.com/be/nl** (alle URLs `/be/nl/`, nooit `/nl/nl/`)
- Verkoper (buybox-detectie): exact `Dreamhouse&Garden` (geen spaties; zo
  staat het in bol.com's JSON-LD `offers.seller.name`; vergelijking is
  case-insensitive)
- GitHub-repo (bron van waarheid): `peterhoman/bol-repricing-be` (public)
- Channable-project: "B-living feeds -dreamhouse&garden" (ID 138815), import
  "B-living feed met korting", leest de vaste URL:
  `https://raw.githubusercontent.com/peterhoman/bol-repricing-be/main/repricing_current.xml`
- B-Living leveranciersfeed (zelfde als NL-project):
  `https://www.b-living.eu/feeds/product-feed-15003253-bbed70ea1f95308232732fe3b662e36f2fab51359cce3fc9ff7e33cac2ef9b07.xml`
- **NIEUW FEEDADRES VANAF 4 JANUARI 2027 ('s ochtends):** B-Living is
  gefuseerd en krijgt een nieuwe website (Bas belde Peter 9/12; inhoud
  zou gelijk blijven). Stappenplan komt van de centrale chat "AI werkplek
  bouwplan-nieuw". Het adres staat op één plek: `feed_url` in
  `load_bliving_feed` (`src/phase2_repricing.py`); wisselen = die regel +
  pushen = meteen live (Peters ja). Advies BE (9/12): eerst oud en nieuw
  vergelijken met een leesscript (aantal, veldnamen, EAN-overlap, prijs per
  EAN), geen "oud als reserve" (oud adres kan verouderde voorraad blijven
  geven → oververkoop). Grootste risico: `klantprijs` met andere betekenis
  (bv. incl. btw) — dat merkt het script niet. Optioneel idee, niet
  besloten: veiligheidscheck die bij grote afwijking t.o.v. de bewaarde
  kopie de kopie gebruikt. Let ook op de foto-links (b-living.eu/media)
  die via onze XML naar Channable gaan.
  **Antwoorden van Bas (via centrale chat, 14/12):** veldnamen blijven
  gelijk (product, sku, ean, titel, merk, klantprijs, voorraad,
  category_path); klantprijs blijft inkoop zonder btw met een punt (12.50);
  EAN's, SKU's en merken blijven gelijk; even vaak ververst; **foto-adressen
  gaan naar het domein www.duifliving.com.** Gevolg voor BE (nagekeken
  14/12, alleen gelezen): geen foto-domein in onze code — het veld `image`
  gaat ongewijzigd uit de feed door naar Channable, dus nieuwe foto-links
  komen vanzelf mee. Let op: onze feed heeft 21 velden per product, Bas
  noemde er 8. Niet genoemd maar wél doorgegeven aan Channable o.a. `image`,
  `prijs`, `kortingpercentage`, `beschikbaar`, `afmeting`, `gewicht`,
  `kleur`, `materiaal`. Ons script zelf gebruikt alleen `ean`, `klantprijs`
  en `titel`. Bij de vergelijking op 4/1 dus álle velden naast elkaar
  leggen. Plan: `ai-commandocentrum\PLAN-B-Living-feedwissel-4-januari-2027.md`
  (map van de centrale chat).
  **Veiligheidsremmen gebouwd 14/12 (fase 1 stap 2 van dat plan; opdracht
  via de centrale chat, live alleen na Peters ja in DEZE chat):** zie het
  commentaarblok boven `load_bliving_feed`. (1) Klantprijs ontbreekt/leeg/
  ongeldig/≤0 → artikel overslaan (tot 14/12 werd "ontbreekt" 0.0!);
  producten zonder EAN tellen niet meer mee (gaf een `''`-sleutel). (2)
  `_keur_feed`: afkeuren → bewaarde kopie, logregel `[FEED] Feed
  AFGEKEURD: <reden>`, bij: verplicht veld (sku, ean, titel, merk,
  klantprijs, voorraad, category_path) leeg bij >5% van de producten;
  <85% van het aantal klantprijzen in de kopie; <85% van de EAN's uit de
  kopie nog aanwezig; >10% van de gemeenschappelijke EAN's met een
  klantprijs die >15% afwijkt. Grenzen gekozen na meting over 161 kopieën
  (21/10-14/12): aantal 5194-5397, stap ≤0,4%, overlap ≥99,1%, en in 8
  weken géén enkele klantprijs gewijzigd. Btw erbij (×1,21) of een halve
  feed valt er dus ruim uit; een gewone prijswijziging niet. Geen kopie →
  alleen de veldcontrole. Keerzijde: een echte grote prijsronde van
  B-Living wordt ook afgekeurd en na 72 uur stopt de run → dan de grens
  bewust aanpassen. (3) Lege of afgekeurde feed wordt nooit als kopie
  bewaard. (4) Adres uit `BLIVING_FEED_URL` (.env op de pc, GitHub-geheim
  `BLIVING_FEED_URL` in `reprice.yml`); niet ingesteld → vaste oude adres
  + logregel. Foutmeldingen worden geschoond (`_verberg_feedadres`), want
  Actions-logs en `automation_log.json` zijn openbaar. Getest 14/12: 15/15
  remmen-gevallen zonder netwerk, 13/13 van de test van 7/12, en de echte
  feed (5284 klantprijzen) wordt geaccepteerd met dezelfde prijzen als de
  oude inlezing (enige verschil: de `''`-sleutel).
  Daarna van NL overgenomen (hun commit be139f81, zelfde dag): minimaal
  1000 artikelen, afkeuren bij >10% zonder geldige klantprijs (beide vooral
  voor als er geen kopie is), klantprijs >100000 overslaan, en
  `_load_bliving_cache` zet zelf `bliving_feed_bytes = None`. NL's
  prijsgrens (>10% van de prijzen >50% anders) NIET overgenomen: die laat
  een feed met btw erbij (×1,21) door; onze 15% vangt die wél. Tests 19/19.
  **LIVE sinds 14/12 ~18:25 (commit 1031ef66, Peters ja).** Eerste run
  49350570243 (18:40): groen, "BLIVING_FEED_URL niet ingesteld - vaste
  adres" (klopt: BE-geheim nog niet gezet, hoeft vóór 4/1), 5284
  klantprijzen, audit schoon, XML geüpload.
  **Geheim + .env gezet 14/12 ~19:00** (met Peter; waarde = huidige
  adres). Run 49356807925 (19:10): env toont "***", geen "niet
  ingesteld"-regel meer, 5284 klantprijzen, adres 0× in het log. Op 4/1
  dus alleen geheim én .env-regel aanpassen, geen code.
  **Rode run bij een onbruikbare feed (gebouwd 14/12, opdracht via de
  centrale chat; live alleen na Peters ja in deze chat):** tot dan gaf een
  afgekeurde feed GEEN mislukte run en dus geen mail. Nu zet
  `load_bliving_feed` `self.feed_probleem` bij: afgekeurd, feed zonder
  klantprijzen, geen geldige XML (bv. webpagina), of HTTP 4xx behalve
  408/429 (adres weg). De cloud-run uploadt dan nog gewoon (prijzen uit de
  kopie) en eindigt daarna met exit 1 + `::error::`-regel "B-Living-feed
  onbruikbaar ... voorraad wordt NIET ververst" → GitHub mailt, elke run
  zolang het duurt. NIET bij verbindingsfout/timeout/5xx/429 (bijna
  dagelijkse korte haperingen). Waarom: op de kopie ververst de VOORRAAD
  in onze XML niet (Channable krijgt de vorige XML) → tot 72 uur
  oververkoop mogelijk. Pc-taken veranderen niet (exitcode gelijk; de
  `[FEED]`-regels staan wel in `automation_log.json`). Tests 16/16.
  **LIVE sinds 17/12 07:45 (commit 1c959f6c, Peters ja).** Eerste run
  49998261791 (08:10): groen, 5275 klantprijzen, kopie bewaard, audit
  schoon.
  Bij "B-Living onbereikbaar" blijft de run groen: daar in de
  ochtendcontrole naar zoeken als het lang lijkt te duren.
  **DRAAIBOEK 4/1 (opgesteld 18/12, na nieuw bericht van Bas via de
  centrale chat):** Bas stuurt de nieuwe link ma 4/1 rond 11:00 (tijd
  onzeker); de oude link werkt niet meer zodra de nieuwe actief is. Eerst
  vergelijkt de B-living-feedchat oud en nieuw; pas als dat goed is geeft
  Peter de link door. **De nieuwe link NOOIT in code, CLAUDE.md, logs of
  berichten** (repo is openbaar).
  *Wat er in het gat gebeurt (oude link dood, nieuwe nog niet ingesteld),
  nagekeken in de code 18/12:*
  - Pc-taken 09:00 en 10:45 lopen normaal áls het gat pas na ~11:00 begint.
  - Cloud-runs (wekker, elke ~30 min): 404/410/andere 4xx, omleiding naar
    een webpagina (geen geldige XML) of een lege feed → bewaarde kopie
    (prijzen kloppen), XML opgebouwd uit de vorige `repricing_current.xml`
    (voorraad dus bevroren op de laatste goede run), upload, dan RODE run
    → per run een "Run failed"-mail. Verwacht; stopt vanzelf na de wissel.
  - Verdwijnt het oude DOMEIN helemaal (DNS-fout/geen verbinding) dan
    telt het als tijdelijke storing: 6 pogingen, kopie, upload, GROENE run,
    géén mail. Ook veilig, alleen stil.
  - Bewaarde kopie is hooguit ~6 uur oud (wordt bij elke goede run elke
    6 uur ververst), grens 72 uur → ruim genoeg.
  - Pc-taak 14:15 (sync) tijdens het gat: kopie, uploadt zelf een XML
    (basis = vorige XML), exitcode normaal, geen FAILED; `[FEED]`-regels
    in `automation_log.json`. **Daarom .env tegelijk met het geheim
    aanpassen**, anders blijven de pc-taken op de dode link draaien.
  - Een omleiding van de oude link naar de nieuwe feed zou gewoon werken
    (de remmen keuren hem tegen de kopie).
  *Peters stappen (één per bericht, wachten op schermafbeelding):*
  1. Geheim: https://github.com/peterhoman/bol-repricing-be/settings/secrets/actions
     → potloodje naast `BLIVING_FEED_URL` → nieuwe link plakken →
     groene knop "Geheim bijwerken".
  2. .env: `sleutel_invullen.bat` dubbelklikken (opent `.env` in
     Kladblok) → op de regel `BLIVING_FEED_URL=` alles ná het `=`
     vervangen door de nieuwe link → Ctrl+S → Kladblok dicht. De
     GITHUB_TOKEN-regel niet aanraken.
  3. Claude controleert: .env (alleen of de waarde veranderd is + een
     leesproef met aantallen, adres nooit tonen), dan zelf een run
     dispatchen of de eerstvolgende wekker-run afwachten: groen, geen
     `[FEED]`-afkeuring, ~5200-5400 klantprijzen, adres 0× in het log.
  Geen codewijziging nodig. Oude adres staat nog in de code
  (`BLIVING_FEED_URL_VAST`, terugval als het geheim leeg is), in dit
  bestand (Kernfeiten) en sinds 20/7 in de git-geschiedenis; na 4/1 is
  het dood. Opruimen ná de wissel (terugval → bewaarde kopie i.p.v. vast
  adres) = codewijziging = live = Peters ja; niet urgent.
- **B-Living-feed filtert zelf op voorraad ≥ 6 (gemeten 10/9):** van 5438
  artikelen is de laagste voorraad 6, geen enkel artikel op 1-5. Een artikel
  dat "uit de feed verdwijnt" is dus meestal NIET uit het assortiment, maar
  tijdelijk op voorraad ≤ 5 (voorbeeld 8716522062021, website: 5 stuks).
  Gevolg: ons aanbod verdwijnt bij bol.com, koopblok gaat naar een ander
  (vaak Bohemian), sync ontdooit → komt vanzelf terug zodra de voorraad
  weer ≥ 6 is. Peters Channable-regel "voorraad < 4 → eruit" komt daardoor
  nooit aan de beurt. B-Living (Bas) bevestigde 10/9: filter "minimale
  voorraad 6"; **sinds 10/9 11:27 op 4 gezet** (Bas), gelijk aan Peters
  Channable-regel. Artikelen met voorraad 4-5 komen nu vanzelf terug in de
  feed en in onze XML. Ons systeem is niet aangepast.
- **Channable-runs NIET verminderen (27/10):** Peter wilde de
  Channable-kosten omlaag (bedrijfsaccount 24262, pakket Core Pro, tot 24
  runs/dag). Op vraag van de Google-campagne-chat uitgelegd waarom BE het
  huidige ritme nodig heeft: prijsstappen bereiken bol alleen via een
  import, de sync van 14:15 meet live en bevriest op de feedprijs (loopt
  bol uren achter → verkeerde metingen), en voorraad < 4 blijft anders tot
  de volgende import staan (oververkoop). 1 run/dag werkt niet, 3/dag
  alleen traag. Besluit: pakket en runs blijven; ook de module
  "Marketplaces Standard" blijft (of BE hem nodig heeft is onbekend).
  Alles loopt via Channable, niets via de bol-API.
- **Inkoopprijzen zichtbaar in de openbare feed — bewust zo gelaten
  (Peter, 27/10):** `repricing_current.xml` staat op de openbare GitHub-repo
  (Channable leest hem daar), en het veld `klantprijs` is voor de meeste
  artikelen gewoon B-Livings inkoopprijs. NL signaleerde dit en zette
  "omrekenen naar verkoopprijzen" op de lijst voor later. Voor de werking is
  het niet nodig. **Peters besluit: we laten het zo.** Niet opnieuw
  voorstellen tenzij Peter er zelf over begint.
- `.env` in deze map: `GITHUB_TOKEN` (fine-grained PAT, alleen deze repo,
  Contents/Workflows/Actions R&W) + `GITHUB_REPO`. **Sleutel verloopt
  1-12-2027** (op 3/12/2026 met Peter vernieuwd via "Token opnieuw
  genereren", rechten ongewijzigd; daarvóór had hij geen vervaldatum).
  Vernieuwen: GitHub → Settings → Fine-grained tokens → bol-repricing-be →
  "Token opnieuw genereren" (oude stopt direct!) → kopiëren →
  `sleutel_invullen.bat` dubbelklikken → na `GITHUB_TOKEN=` plakken →
  opslaan. Doen buiten de taaktijden (niet rond 09:00/10:45/12:15/14:15).
  Peter nooit een schermafbeelding van de sleutel laten sturen (gebeurde
  3/12, sleutel daarom direct nog een keer vernieuwd). De cloud gebruikt
  deze sleutel niet (die heeft de ingebouwde Actions-sleutel); de wekker
  heeft zijn eigen sleutel "github-wekker".

## Prijsformules (ALLEEN voor dit BE-account!)

Channable berekent de verkoopprijs uit de `klantprijs` die wij in de XML
publiceren. Onze code moet daar exact mee sporen:

- **Normale verkoopprijs (sinds 6/10/2026):** klantprijs < 10 →
  `(klantprijs + 1) × 2.4 + 9.25`; anders → `klantprijs × 2.4 + 9.25`
  (9,25 = verzendkosten). Tot 6/10 was dit `× 2.6 + 8.5`; Peter heeft de
  Channable-regel "Verkoopprijs" op 6/10 aangepast en de code is dezelfde
  ochtend meegegaan (`calculate_normal_price`, `calculate_minimum_price`,
  `calculate_klantprijs_for_target_price`). Documentatie die 2,6/8,5 noemt
  is verouderd.
- **Bodemprijs (absoluut minimum, NOOIT eronder):** klantprijs < 10 →
  `(klantprijs + 1) × 2.2 + 8.5`; anders → `klantprijs × 2.2 + 8.5`.
  Van 6/10 t/m 10/10 stond hij kort op `+ 9.25` (Peters keuze 6/10, zelfde
  verzendkosten als de verkoopprijs); **op 10/10 door Peter teruggezet naar
  `+ 8.5`** nadat bleek dat de hogere bodem ~20 artikelen net boven hun
  concurrent zette (steekproef 10/10: 1 van 10 artikelen zonder koopblok
  zat precies in dat strookje van €0,75; de andere 9 hadden een concurrent
  ver onder beide bodems). De 28 bevroren artikelen die op 6/10 naar de
  hogere bodem waren opgetild zijn op 10/10 teruggezet op hun prijs van
  vóór 6/10 (snapshot `logs/frozen_voor_omschakeling_2026-10-06.json`).
- **Omschakeling 6/10 11:09:** `frozen.json` is via de API omgerekend zodat
  de live verkoopprijzen gelijk bleven (oude formule → verkoopprijs →
  inverse nieuwe formule), daarna geklemd op de nieuwe band: 151 bevroren,
  19 exact gelijk, **100 omlaag naar de nieuwe volle prijs** (die ligt
  ~6,6% lager — de bedoeling van de wijziging), **28 omhoog naar de nieuwe
  bodem** (+€0,75 door de hogere verzendkosten; kan een enkel koopblok
  kosten), 4 niet in de feed. Totaal −4,0% op de bevroren omzetprijs. Cloud
  direct via `workflow_dispatch` gestart; XML 09:10Z bevatte de nieuwe
  klantprijzen, audit 0 issues. Volgorde was: code pushen → frozen
  omrekenen → cloud-run → dán Channable "Uitvoeren" (de regel stond al
  opgeslagen, dus elke tussentijdse Channable-run was hooguit te láág =
  veilige kant).
  - LET OP: tot 23 juli stond hier fout `× 2.1` zonder +1-regel — daardoor is
    één artikel te goedkoop verkocht (€17,05 i.p.v. bodem €19,65). Peter heeft
    ×2,2 mét +1-regel expliciet bevestigd. Documentatie die ×2,1 noemt is
    verouderd.
- **Inverse** (gewenste verkoopprijs → klantprijs):
  `calculate_klantprijs_for_target_price()` in `src/phase2_repricing.py`.
  In de overlapzone rond de €10-grens zijn twee klantprijzen mogelijk; de
  functie kiest er één — dat is correct zolang de verkoopprijs klopt.

## Architectuur

1. **Cloud (stateless):** GitHub Actions (`.github/workflows/reprice.yml`)
   draait `src/github_action_reprice.py`.
   **SINDS 7/12/2026 GEEN CRON MEER in `reprice.yml` (Peters ja).** De
   runs komen alleen nog via workflow_dispatch: de Railway-wekker
   ("github-wekker", 24 vaste Amsterdamse tijden 08:10-21:25) en de
   pc-taken (optimize 10:45, sync 14:15). Wekker-proef 2-7/12: 107 van
   107 op tijd. Reden: GitHub startte de geplande runs 8-21 uur te laat,
   en cron + wekker samen gaven dubbele €0,50-stappen. Gevolg: de
   zomer/wintertijd-omzetting van de cron (hieronder) vervalt; de wekker
   rekent zelf in Amsterdamse tijd. Komen er overdag geen runs meer: eerst
   de wekker nakijken (Railway-logs, centrale chat "AI werkplek
   bouwplan-nieuw"), dan pas zelf dispatchen. Hieronder de oude situatie —
   24 cron-runs per dag, elk ~5 min ná
   een Channable-importslot (sloten: 07:45–21:15 Amsterdam, elke ~30 min,
   identiek aan het NL-project). Leest CSV/state/frozen van GitHub, doet één
   verlaagstap van €0,50 (of €10 bij big-gap), klemt op de bodem, genereert en
   uploadt `repricing_current.xml`.
   - Cron staat in UTC. **Sinds 26/10/2026 omgezet naar WINTERTIJD
     (CET = UTC+1).** Regel: Amsterdam = UTC + offset (zomer 2, winter 1),
     dus naar de wintertijd elk UTC-uur +1, naar de zomertijd elk UTC-uur
     −1. **Volgende omzetting: zondag 28 maart 2027 → elk UTC-uur −1.** De
     Amsterdamse labels achter de regels veranderen nooit; controle per
     regel: `(UTC-uur + offset) % 24 == uur in het label`, minuut gelijk.
     (Tot 26/10 stond hier "in de herfst 1 verlagen" — dat was verkeerd om;
     NL had dezelfde fout.) De taakplanner op de pc draait in lokale tijd
     en schuift vanzelf mee.
   - `concurrency: group: reprice` voorkomt botsende cloud-runs onderling,
     maar weet niets van de lokale scripts. Valt `match_prices.py` samen met
     een cron-slot, dan uploadt de lokale run de XML eerst en faalt de
     cloud-run met **409: is at ... but expected ...** (gezien 9/8, 09:37).
     Dat is correct gedrag: de cloud-run had juist de OUDERE prijzen en werd
     geblokkeerd. De eerstvolgende run herstelt het vanzelf.
     Bij een rode "workflow failed"-mail dus eerst het tijdstip vergelijken
     met de ochtendrun. Alleen echt onderzoeken als meerdere runs achter
     elkaar falen, of als er níéts van ons tegelijk draaide.
   - Draait ook door zonder CSV-artikelen (verse-start-modus: alleen
     feed-verversing + gevolgde EANs).
   - **B-Living-feed onbereikbaar vanaf GitHub (sinds ~10/9, bijna dagelijks
     1-2× 's middags, tot 8 min lang):** de run meldt "Attempt n/6 failed
     ... www.b-living.eu" en stopt bewust zonder upload; de run erna is
     groen en Channable houdt de laatste goede feed. Vanaf Peters pc is de
     feed op hetzelfde moment gewoon bereikbaar → B-Living begrenst of
     weigert waarschijnlijk datacenter-verkeer op drukke momenten. Retry is
     op 12/9 al verruimd (3×10s → 6× oplopend); meer wachten helpt niet.
     NL ziet exact hetzelfde (zelfde feed). Peter heeft Bas (B-Living) op
     16/9 gemaild. Rode mails met deze fout: negeren zolang de volgende run
     groen is; ochtendcontrole telt de mislukte cloud-runs.
   - **B-Living helemaal plat (21/10, ~14:45-16:45, HTTP 503 "urgent
     maintenance", ook vanaf Peters pc):** 6 cloud-runs mislukt met
     `Error: 503` + `No klantprijzen loaded`; NL identiek. Geen schade
     (Channable hield de feed van 14:22). Twee dingen gebouwd die middag
     (NL-instructies `instructie-BE-retry-op-503.md` en
     `instructie-BE-bewaarde-feed.md` in de NL-map):
     (1) `_get_with_retries` probeert nu ook bij HTTP 429/500/502/503/504
     opnieuw (zelfde wachttijden als bij een verbindingsfout; 404 e.d. komt
     direct terug); (2) **bewaarde feed:** na elke geslaagde feed-download
     schrijft `_save_bliving_cache()` hooguit elke 6 uur `bliving_cache.json`
     op GitHub (`{"bewaard", "aantal", "klantprijzen", "titels"}`); is de
     feed onbereikbaar (status != 200, exception of lege feed), dan gebruikt
     `_load_bliving_cache()` die kopie als hij jonger is dan 72 uur, met
     logregel `[FEED] B-Living onbereikbaar (...) - bewaarde feed van ...
     gebruikt`. Veilig omdat B-Living's inkoopprijzen niet kunnen veranderen
     terwijl hun site plat ligt. Geen kopie of te oud → stoppen zoals
     voorheen. **Nooit handmatig vullen** (de echte inkoopprijzen staan
     nergens anders; frozen/XML bevatten omgerekende doelprijzen). Getest
     zonder netwerk op 21/10: 4 retry-reeksen + 6 cache-gevallen allemaal
     goed. `[FEED]`/`[CACHE]` staan in de prefix-lijst van
     `scheduled_run.py`, dus de regel is in `automation_log.json` te zien.
   - **Geen tweede feed-download meer (7/12, van NL, Peters ja in deze
     chat):** `generate_reprice_xml` haalde de feed tot 7/12 nóg een keer
     op (zonder retry, zonder kopie), waardoor de bewaarde feed hierboven
     in de praktijk niet hielp. Nu bewaart `load_bliving_feed` de bytes
     (`self.bliving_feed_bytes`) en bouwt de XML daaruit. Draait de run op
     de kopie, dan is de basis de vorige `repricing_current.xml`
     (Contents-API) met elk niet-aangepast artikel terug op zijn
     ORIGINELE klantprijs uit de kopie (anders blijft een oude verlaging
     hangen); producten zonder EAN (~30) blijven ongemoeid. Logregel
     `[XML] B-Living onbereikbaar: opgebouwd uit ...` (staat in de
     prefix-lijst). Lukt ook dat niet → `False`, en dan uploaden
     `match_competitor_prices` (ochtendrun) en `run_repricing_loop` NIETS
     meer (tot 7/12 zetten ze dan het oude bestand uit `output/` online
     → prijzen terug). Getest 7/12: 13/13 zonder netwerk; met echte
     gegevens (5240 producten, 287 aanpassingen) zijn oude manier, nieuwe
     manier en noodversie met de echte kopie byte-voor-byte gelijk.
   - **Geplande cloud-runs komen structureel 2,5-5 uur te laat (gemeten
     20/10 over 8/9 t/m 19/10):** GitHub start de cron van 08:05 pas rond
     13:00-15:00 en de laatste van 21:20 rond middernacht; alle ~24 runs
     komen wél, alleen verschoven. De "cron stil"-melding van 6/10 (niets
     tussen 02:51 en 11:09) was dus géén storing maar deze normale
     vertraging. Gevolg is klein: de ochtendrun op Peters pc zet en uploadt
     de prijzen zelf, optimize (10:47) en sync (14:22) dispatchen elk een
     cloud-run, en de €0,50-stappen gebeuren 's middags/'s avonds. Artikelen
     die 's ochtends uit de export ontdooid worden staan daardoor tot ~13:00
     op volle prijs. **Niet dispatchen omdat er 's ochtends geen geplande
     run is** — dat is normaal. Wel dispatchen (POST
     `actions/workflows/reprice.yml/dispatches`, `{"ref":"main"}`) als er
     ook ná 15:00 niets komt. Idee (nog niet gedaan, Peters keuze): bij de
     wintertijd-aanpassing de minuten :05/:35 verschuiven naar minder
     drukke minuten en meten of de vertraging kleiner wordt.
     **Update 2/12 (gemeten op verzoek van NL, 2208 geplande runs 1/9-2/12,
     `created_at` via de Actions-API):** de vertraging groeit gestaag.
     September ~4 uur (mediaan), oktober 4-6, half november 7, eind
     november 8-10. Geplande runs tussen 08:00 en 22:00: ~20 per dag in
     september, 8-13 eind november, op 30/11 maar 3 (niets geplands
     tussen 02:55 en 21:07). De runs van 1/12 liepen pas op 2/12 van 05:14
     tot 17:07; die van 2/12 waren om 18:52 nog niet begonnen. Alles
     geslaagd, geen verkeerde prijzen. NL ziet exact hetzelfde. Overdag
     draaien bij BE dan alleen de eigen pc-taken: ochtendrun 09:00
     (uploadt zelf), optimize 10:47 en sync 14:22 (dispatchen elk een
     run). "Wel dispatchen na 15:00" hierboven geldt dus niet meer als
     vuistregel: het is nu de normale toestand. NL stelde Peter op 2/12
     `src/cron_vangnet.py` voor (taak op de pc, start zelf een run na
     45 min stilte, alleen 08:00-22:00, eerst een proefdag); voor BE
     nog niets besloten.
     **Wekker LIVE sinds 2/12 20:01 (gebouwd door de centrale chat "AI
     werkplek bouwplan-nieuw", Peters ja):** Railway-dienst
     artistic-motivation > github-wekker tikt elke 5 min en stuurt op 24
     vaste Amsterdamse tijden een workflow_dispatch naar `reprice.yml`
     (ref main), alleen als er geen run queued/in_progress is. BE-tijden =
     NL + 5 min: 08:10 08:40 09:10 09:40 10:10 10:40 11:10 11:40 12:10
     12:40 13:10 13:40 14:10 15:10 15:40 16:10 17:10 17:40 18:40 19:10
     19:40 20:25 20:55 21:25 (Channable importeert 07:45-21:15 elke ~30
     min; een run duurt < 1 min). Eerste BE-start 20:25:23, run
     46951656672, geslaagd (gecontroleerd). Eigen sleutel "github-wekker"
     (Peter, alleen Actions R/W op beide repo's, geldig tot 1-12-2027);
     de `.env`-sleutel van deze map wordt er niet voor gebruikt. Logregels
     in Railway: "[BE hh:mm] gestart: HTTP 204" / "al gestart" / "er loopt
     nog een run" / "FOUT". De cron in `reprice.yml` draait voorlopig
     naast de wekker; **eruit halen pas na de proef (bordtaak 7/12) en
     met Peters ja (gaat live).** De concurrency-regel staat er al.
     NB: de Actions-API-filter `created=>=...` liep op 2/12 achter (gaf 0
     runs terwijl de run al bestond); bij twijfel de run op id opvragen.
   - **Rode mail zónder log (gezien 5/10 21:43):** de run staat op
     "failure", de job op "cancelled", er zijn geen stappen en geen
     logbestanden, en de volgende run blijft op "queued" hangen. Dan heeft
     GitHub Actions zelf een storing (runner nooit toegewezen, na ~15 min
     afgebroken). Controle: `https://www.githubstatus.com/api/v2/summary.json`
     → component "Actions". NL krijgt op hetzelfde moment dezelfde mail.
     Niets aan te doen en niets verloren: Channable houdt de laatste goede
     feed, en de lokale taken uploaden hun XML zelf via de API (los van
     Actions).
2. **Lokaal (alleen vanaf Peters eigen internetverbinding!):** bol.com geeft
   403 op datacenter-IP's, dus alles met live buybox-checks draait op deze
   machine: `match_prices.py`, `sync_buybox.py`, `probe_recovery.py`.
   Tussen checks zit 0,3s pauze; draai NOOIT twee scrape-scripts tegelijk
   (ook niet NL+BE parallel — geeft rate-limiting, ~26% mislukte checks).
   - **bol.com blokkeert het thuis-IP soms een hele dag (gezien 18/9 één
     run, 6/10 vanaf vóór 09:00 tot zeker 13:50):** elke zoekopdracht geeft
     403 met een bol-opgemaakte blokkadepagina, ook met een browser-UA.
     Herkenbaar aan `Check failed: <alles>` in de ochtendrun en
     `check mislukt: <alles>` bij optimize, allebei met een korte looptijd.
     **Schade: geen.** Gecontroleerd in de code: de ochtendrun houdt bij een
     mislukte check de laatst gepubliceerde klantprijs vast (valkuil 4),
     optimize verhoogt niets, en de sync ontdooit alleen bij
     `found and not has_buybox` — een mislukte check ontdooit dus nooit.
     Wat te doen: NIETS extra scrapen (elke poging verlengt de blokkade),
     geen handmatige runs, de taken gewoon laten draaien; de dag erna is
     het meestal over. Wel melden aan Peter dat de dag "verloren" is voor
     verhogingen en nieuwe winnaars.

## Databestanden op GitHub (vaste namen, nooit hernoemen)

- `bolcom_productinformatie.csv` — Peters dagelijkse "geen koopblok"-export
  uit het BE-verkoopaccount (kolommen o.a. Productnaam;Interne referentie;EAN,
  scheidingsteken `;`, velden kunnen quotes + newlines bevatten).
  **Twee formaten, allebei goed (sinds 5/8):** de brede bol.com-export (~225
  kolommen) én een smal bestand met alleen `Productnaam;EAN`. Dat laatste maakt
  Peter zelf, want de download bij bol.com faalt bijna elke ochtend — dan plakt
  hij die twee kolommen in een CSV onder dezelfde naam. Soms uploadt hij een
  `.xlsx`; die leest de pijplijn NIET, zet hem dan eerst om (kolommen op naam
  lezen, niet op positie). Alle code zoekt kolommen sinds 5/8 op naam, dus
  omzetten naar het brede formaat is niet meer nodig.
- `repricing_current.xml` — gegenereerde prijsfeed (Channable leest deze)
- `frozen.json` `{ean: klantprijs}` — bevestigde koopblok-WINNAARS, prijs wordt
  exact vastgehouden (niet zakken, niet stijgen)
- `master_tracked.json` `[ean]` — élke EAN die ooit in een dag-CSV heeft
  gestaan. Groeit alleen; een EAN verlaat actieve tracking UITSLUITEND via een
  bevestigde win (→ frozen). "Niet in de CSV van vandaag" is GEEN bewijs van
  winst (bol's momentopname flipt) — daarom bestaat deze lijst.
- `big_gap.json` `{ean: resterende_€10_stappen}` — artikelen ≥€10 achter de
  winnaar; vrijgesteld van de dagelijkse reset. Vliegengordijnen (2Lif/Sun
  Arts, herkenbaar aan "vliegengordijn" in de B-Living-titel) worden hier
  nooit aan toegevoegd.
- `state.json` `{date}` — dagteller voor de reset
- `audit_report.json` — automatische consistentie-audit van elke cloud-run.
  Drie controles: (1) geen EAN tegelijk in frozen én big_gap, (2) geen
  verlaagde prijs zonder tracking, (3) niets gepubliceerd onder de actuele
  bodemprijs (toegevoegd 27/7, zie valkuil 7/8).
- `failed_checks.json` — EANs waarvan de laatste check mislukte, met reden.
  ~50 stuks structureel "no product url in search results". Betekenis is nu
  bekend (27/7): er is geen enkele andere verkoper, dus bol.com toont geen
  productpagina met JSON-LD. Zie `no_competitor.json`.
- `no_competitor.json` `[ean]` — EANs zonder enige zichtbare verkoper.
  Vrijgesteld van de dagelijkse reset (fix 26/7), zodat ze doorzakken naar de
  bodem in plaats van elke ochtend terug te springen naar volle prijs.
  **Zaak gesloten op 28/7 — niet heropenen.** Bol.com geeft in het
  verkoopaccount zelf de reden: *"Slecht geprijsd, de afstand tot de
  marktprijs is te groot. Het artikel wordt niet meer op het platform getoond
  totdat de prijs is verlaagd."* Het is dus wél een prijskwestie, maar
  gemeten tegen de marktprijs van vergelijkbare varianten, niet tegen een
  vast maximum. Uitgerekend op 8718483114405 (2Lif folie geel): volle prijs
  €28,36, onze bodem €25,31, wij publiceren €25,32, bol.com wil €23,94 — dat
  is €1,37 ónder de bodem, ofwel een bodemfactor van ×2,02 in plaats van
  ×2,2. **Peters beslissing (28/7): bodem blijft ×2,2, deze artikelen krijgen
  dan maar geen koopblok.** Ze blijven op de bodem staan en worden verder met
  rust gelaten. Geen skip-lijst, geen bodemverlaging, geen nieuwe voorstellen
  hierover.

## Git: wat WEL en NIET vanuit deze map vastgelegd mag worden (12/9)

De map is sinds 12/9 weer netjes aan de tak `main` van
`peterhoman/bol-repricing-be` gekoppeld (daarvoor stond hij op een lege tak
`master`, waardoor alles als "nieuw" telde). Werkwijze voortaan:

- **Nooit `git add -A` of `git add .` — altijd bestanden bij naam.**
- **De databestanden worden door de scripts en de GitHub-robot rechtstreeks
  op GitHub bijgewerkt (via de API, tot 24× per dag).** De kopie in deze map
  is daardoor per definitie verouderd, soms met weken. Wie zo'n bestand
  vanuit deze map commit en pusht, overschrijft de echte data met een oude
  versie — op 12/9 was de lokale `frozen.json` 3 bytes (`{}`) tegen 3754 op
  GitHub: één `git add -A` en de hele bevroren-lijst was weg geweest.
  Dit zijn ze (16 stuks): `frozen.json`, `master_tracked.json`,
  `big_gap.json`, `state.json`, `no_competitor.json`, `failed_checks.json`,
  `audit_report.json`, `automation_log.json`, `probe_history.json`,
  `probe_started.json`, `frozen_probe_backup.json`, `bliving_cache.json` (sinds 21/10),
  `artikel_geheugen.json` (sinds 30/12), `verborgen_vast.json` (sinds 31/12),
  `bolcom_productinformatie.csv`, `repricing_current.xml`. Plus Peters
  handmatige uploads `Export.xlsx` en `bolcom_productinformatie.xlsx`.
  **Ze staan bewust NIET in `.gitignore`** — de scripts hebben ze juist op
  GitHub nodig. Ze horen alleen nooit vanuit deze map gecommit te worden.
- Wél committen: `src/*.py`, `.github/`, `CLAUDE.md`, `README.md`,
  `requirements.txt`, `taken_aanmaken.ps1`, de `instructie-NL-*.md` /
  `antwoord-NL-*.md`, en de kleine meetlogs in `logs/` (`optimize-*.txt`,
  `tolerantie-*`). `*.log` en `output/` staan in `.gitignore`.
- Lokale kopieën van de databestanden verversen: `git checkout -- <naam>`
  haalt de GitHub-versie op zonder iets te committen. Bijwerken van de map
  na cloud-commits: gewoon `git pull` (fast-forward), nooit force.
- Vóór elke commit: `git status` moet **0 verwijderd** tonen. Staat er iets
  bij "deleted", stoppen en eerst uitzoeken.
- Geen pull requests, geen force-push, geen extra takken; alles gaat direct
  op `main`, buiten de taakvensters (niet 09:00-14:30).
- Reservekopie van de lokale bestanden van 12/9 staat in
  `..\_backup-bol-repricing-be-2026-09-12` (mag weg na ~26/9).

## Concurrentprijzen zijn ZICHTBAAR (1/9) — de probe is hierdoor vervangen

Lange tijd gold de aanname: zolang wij het koopblok hebben toont bol.com alleen
onze eigen prijs, dus we weten niet wie er achter ons zit. Dat klopt voor de
productpagina, maar niet voor de **prijsoverzichtspagina**:

```
https://www.bol.com/be/nl/prijsoverzicht/<slug>/<product-id>/?sort=price&sortOrder=asc
```

Die staat achter "Bij N partners verkrijgbaar", is gewone server-rendered HTML
(geen browser nodig) en bevat álle verkopers met prijs. Uitgelezen door
`check_all_offers()` in `phase2_repricing.py`; splits op
`data-testid="offer-compare-item"` en lees per blok de voorleeszin
("De prijs van dit product is X euro en Y cent" + "Verkocht door Z"). **Zoek
prijs en verkoper apart** — bij korting staat er tekst tussen ("De adviesprijs
is ... Je bespaart 3%.") en breekt één gecombineerd patroon.

`probe_recovery.py optimize [n]` gebruikt dit en zet elk bevroren artikel op
de juiste prijs in plaats van te gokken:
- geen andere verkoper → stapje van max €5 omhoog (niet ineens naar vol: een
  slecht geparste pagina ziet er hetzelfde uit)
- goedkoopste ander BOVEN ons → naar net eronder (−€0,02), **sinds 3/9 alleen
  als die concurrent trager levert dan wij** (zie openstaand punt 2: 6 van
  7 verloren tegen even snelle of snellere verkopers, 22/22 gehouden tegen
  "1 - 2 weken")
- goedkoopste ander ONDER ons → **niets doen**; we winnen dan op beoordeling
  (8,9 vs 8,1) en levertijd. Gemeten: wij €255,03 vs concurrent €254,95 én
  toch het koopblok. Verlagen geeft marge weg, verhogen riskeert het.
Altijd klemmen op `[bodemprijs, volle prijs]`.

**De marge van €0,02 NIET verhogen naar de NL-waarde.** NL draaide dezelfde
ronde op 1/9 en verloor 47 van de 59 koopblokken op precies deze regel (80%),
wij 0 van 19. Beide kloppen, want de posities verschillen: gemeten 2/9 levert
BE **9 september** waar Izziet en Bohemian Living NL op **14 september** zitten
— wij zijn vijf dagen sneller én hebben 8,9 tegen hun 8,1 of geen beoordeling.
Bij NL is het omgekeerd (3-5 werkdagen tegen concurrenten die morgen leveren),
dus dáár compenseert een fors prijsverschil het levertijdnadeel en is
"net eronder" fataal. Onderliggende regel: hoeveel prijsverschil je nodig hebt
hangt af van je positie op levertijd en beoordeling, niet van een vast bedrag.
Peter heeft op 2/9 bevestigd dat BE blijft zoals het is.

**Gemeten op 2/9 met `src/measure_tolerance.py`** (leest per bevroren artikel
in één run: hebben wij het koopblok NU, alle concurrentprijzen, én levertijd
+ beoordeling per verkoper — die laatste twee staan ook op de
prijsoverzichtspagina). Uitkomst over 127 bevroren artikelen:
- 48 met zichtbare concurrent; bij **20 daarvan (41%) hebben wij het koopblok
  terwijl een ander goedkoper is**. Prijsnadeel min €0,08 (0,03%), mediaan
  €0,77 (0,77%), max €6,56 (3,10%). In alle 20 gevallen: wij "uiterlijk
  9 september in huis", concurrent "1 - 2 weken". NL's levertijdregel dus,
  op onze cijfers: wij verdragen minstens 3% prijsnadeel.
- Levertijdtekst verandert in de loop van de dag (NL, 4/9: "onleesbaar" 3
  van 176 om 10:00, 11 van 166 om 19:20 — besteldeadline verstreken geeft
  een andere formulering). Levertijd-metingen alleen op hetzelfde tijdstip
  vergelijken; in `optimize` is dat onschadelijk (onleesbaar = niet trager =
  laten staan).
- **Weekdag-effect (NL 7/9):** de levertijdtekst hangt van de weekdag af.
  Bij NL lazen Bohemian/Cactula op maandag ineens "3d later" (vr-zo "even
  snel") en verhoogde de regel 24 artikelen, 23 hielden. Bij BE op 7/9
  precies andersom: Cactula "voor 17:00 besteld, donderdag in huis" =
  sneller dan ons "uiterlijk 14 september" → correct overgeslagen. Onze
  bereik-parser vangt beide richtingen; wel elke maandag kijken of
  optimize ineens veel meer verhoogt dan gewoonlijk (1-8 per dag is normaal).
- **Werkhypothese sinds 8/9 (NL-meting): de VERKOPER voorspelt, niet de
  levertijd.** Cactula las bij NL op dinsdag weer "even snel" en de 7
  Cactula-artikelen op 2 cent onder hielden toch (0 van 23 verloren). Bij
  NL: Bohemian/Cactula/Izziet → tot vlak onder houdt; Cammeraat/Bouwkern →
  pakken het koopblok bij elke verhoging, ook bij €3 verschil. Onze 22/22
  tegen "1 - 2 weken" waren óók Cactula/Bohemian/Izziet — de levertijdrem
  werkt bij ons waarschijnlijk omdat die verkopers hier toevallig "trager"
  lezen en Sebic/Boholifestylestore/Woonuden "sneller/gelijk". Goede
  benadering, maar niet de kern. Gevolg voor het lezen van verliezen: eerst
  kijken WELKE verkoper won, dan pas naar levertijd. Systeem blijft zoals
  het staat (besluit 6/9).
- **Verkoper-specifiek gedrag (NL 7/9):** Cammeraat pakt bij NL het koopblok
  bij élke verhoging, ook als NL €3 goedkoper en even snel is. Bij BE zijn
  Sebic en Boholifestylestore de kandidaten; onze rem houdt ze nu al tegen
  via levertijd. Verliest een artikel twee keer na een verhoging aan
  dezelfde verkoper, dan is dat het signaal. **BE-voorbeeld 8/9:**
  8716522110388 (Wandkop Koe) op onze bodem €35,90 verloor het koopblok aan
  Woonuden op €37,50 — duurder, en toch. Peters screenshot verklaart het:
  Woonuden levert donderdag (wij 15 sept), beoordeling 9 tegen onze 8,9, en
  heeft er maar 1 op voorraad → komt vanzelf terug zodra die verkocht is.
  Wij kunnen niet lager (bodem). Parser-detail: bij een "Op voorraad"-label
  staat de echte levertijd ("Voor 17:00 uur besteld, donderdag in huis")
  in het VOLGENDE veld; onze parser leest nu alleen het label → `onbekend`
  → met rust laten. Uitkomst identiek aan `sneller`, dus bewust niet
  aangepast (besluit 6/9: systeem blijft zoals het staat).
  **Boholifestylestore = BE's "Cammeraat" (8/9):** 8716522077254 (Zeegras
  ring) verloor op 3/9 na verhoging naar €19,73 én op 8/9 op €18,04 (4 cent
  boven de bodem) aan Boholifestylestore op €19,95 — duurder, zelfde
  levertijd. Wint dus ongeacht onze prijs. Niets aan te doen; dagroute.
- **Flip-lus-risico:** een artikel dat na een €5-stap verliest komt via de
  dagroute lager terug en stapt na een paar dagen weer omhoog (NL:
  8716522090192, plafond ~€122, twee keer verloren). Bij BE nog niet gezien
  (16/16 gehouden). Als het gebeurt: geheugen na verlies-na-verhoging
  (COOLDOWN-idee), niet de regel zelf aanpassen. **NL heeft dit op 8/9
  gebouwd** (verkoperlijsten VLAK_ONDER/NOOIT, cooldown via
  optimize_history.json op basis van frozen.json-vergelijking — geen
  wijziging in sync nodig —, en "geen concurrent" pas na twee runs op rij).
  Mocht BE ooit omslaan: dat ontwerp is het startpunt, via een
  instructie-MD opvragen bij de NL-chat, niet in hun repo kijken.
- **Twee meetbronnen:** de sync van 14:15 mist nachtelijke verliezen die de
  ochtendrun al hersteld heeft; de ochtend-export (CSV) is de tweede bron.
  Daarom checkt de sessie 's ochtends alle verhoogde EANs tegen de CSV.
- Levertijd als BEREIK meten, niet als getal: "uiterlijk 9 september" is een
  harde bovengrens (7,7), "1 - 2 weken" een schatting (7,14). Plat op één
  getal lijken ze even snel. Een concurrent heet pas trager als zijn vroegste
  dag ná onze laatste valt; anders "onbeslist".
- **Groep A (20 artikelen, €652,34 ruimte tot de volle prijs):** wij zijn al
  duurder dan de concurrent en winnen toch; `optimize` laat ze met rust.
  Alleen te pakken door bewust BOVEN de concurrent te gaan zitten. Niet
  gedaan; Peters beslissing.
- **Groep B (9 artikelen, €18,72/cyclus):** concurrent zit BOVEN ons, de
  bestaande regel mág verhogen — maar geen van de 9 zat in de dagelijkse
  top-40 (rangen 42–92). Zie de sorteerkwestie hieronder.

**Sorteerkwestie in `optimize` (gevonden 2/9, gefixt 3/9: limiet 40 → 200 in `scheduled_run.py`, zodat elke dag álle bevroren artikelen bekeken worden; de sortering zelf staat er nog en is nu onschadelijk):** de
kandidaten worden gesorteerd op headroom (volle prijs op verse inkoop − onze
prijs) en dan afgekapt op `limit`. Die headroom is het grootst waar B-Living
de inkoop verhoogde — dat zijn de dure artikelen waar wij al boven de
concurrent zitten, precies de tak waar de regel niets doet. De top-40 van 2/9
bestond volledig uit zulke artikelen: "0 verhoogd, 37 ongemoeid". Dat zag
eruit als "catalogus klaar", maar is een sorteerartefact dat elke dag
terugkomt. Bij NL nagevraagd of het daar ook zit.

Eerste live ronde 1/9: 40 bekeken, **19 verhoogd, +€66,26 per verkoopcyclus**,
18 met rust gelaten, 3 mislukt; 0 onder de bodem, 0 boven de volle prijs.
Terugkerende concurrenten: Bohemian Living NL, Cactula, Izziet (dropshippers
die net als wij bij de leverancier bestellen).

De dagtaak van 10:45 draait sinds 1/9 `optimize`, sinds 3/9 met limiet 200 (alle bevroren artikelen; tot dan 40, zie sorteerkwestie); `probe_check` blijft in het
schema maar heeft niets meer te doen. De oude probe-modi (`auto`, `step`) staan
er nog voor noodgevallen. Instructie voor NL:
`instructie-NL-concurrentprijzen-zichtbaar.md`.

## Kritieke valkuilen (allemaal in productie ontdekt — niet herintroduceren!)

1. **CDN-vertraging:** `raw.githubusercontent.com` cachet minuten. Na een
   upload (door Peter of een script) kan de raw-URL nog de OUDE versie geven.
   Vergelijk daarom eerst het CSV-regelaantal via de **Contents-API** (altijd
   vers) en wacht tot de raw-URL hetzelfde aantal geeft vóór je scripts start.
   Bestanden >1 MB (zoals de XML) via de blob-API ophalen, niet Contents.
2. **Zelfde-dag auto-unfreeze (fix 21/7):** de cloud-run ontdooit een frozen
   EAN dat nog in de CSV staat. Terecht bij een verse ochtend-CSV, fataal bij
   een zelfde-dag-bevriezing (CSV is ouder dan de win!). Daarom verwijdert
   `remove_eans_from_csv()` nieuwe winnaars direct uit de CSV op GitHub — die
   aanroep nooit weghalen uit `sync_buybox.py`/`match_competitor_prices()`.
3. **Winnaars vóór XML-generatie mergen (fix 21/7):** `frozen.update(newly_won)`
   moet VÓÓR het genereren van de XML — anders komen verse winnaars op volle
   prijs in de feed.
4. **Mislukte checks = positie vasthouden (fix 22/7):** een mislukte
   buybox-check mag een artikel nooit uit `adjustments` laten vallen (dan
   valt het terug naar volle prijs) — het houdt zijn laatst gepubliceerde
   klantprijs.
5. **Sync kijkt verder dan de CSV (fix 21/7):** `sync_buybox.py` checkt
   CSV ∪ master_tracked ∪ big_gap − frozen. Alleen-CSV mist "onzichtbare
   winnaars" die uit de export zijn gevallen.
6. **Probe-checks nooit via een slaap/achtergrondtaak plannen:** een 85-min
   wachttaak overleeft de slaapstand van Peters computer niet (30 artikelen
   stonden daardoor een hele dag op volle prijs). Vraag Peter om na ~1,5-2 uur
   een seintje ("check maar"). **Check bij elke sessiestart of
   `frozen_probe_backup.json` op GitHub leeg is** — zo niet: er hangt nog een
   probe open, draai dan eerst `python src/probe_recovery.py check`.
7. **Klantprijs ALTIJD naar boven afronden (fix 27/7, gevonden door NL):**
   `calculate_klantprijs_for_target_price()` rondde af met `round()`. De
   klantprijs gaat met 2 decimalen de feed in en Channable vermenigvuldigt met
   2,6 — een halve cent naar beneden afgerond werd dus tot 1,3 cent lagere
   verkoopprijs. Bij klemmen op de bodem landde het artikel daardoor één cent
   ONDER de bodem, bij 28,5% van de catalogus, en dat herstelde zich nooit
   want elke run deed dezelfde berekening (85 artikelen stonden 27/7 live een
   cent te laag). Nu wordt naar boven afgerond op de cent. Kost bij onderbieden
   hooguit ~1,3 cent extra — naar boven afwijken is hier altijd de veilige kant.
8. **Marges bij bodemvergelijkingen op 0,005 houden, niet 0,01 (fix 27/7):**
   met een marge van een hele cent glipt precies-een-cent-eronder er ongemerkt
   doorheen. Dat maskeerde valkuil 7 en zorgde ervoor dat een eerste telling
   3 artikelen meldde in plaats van 85. Geldt in `clamp_frozen_to_floor()` en
   in audit-controle 3.
9. **Bevroren winnaars worden nergens vanzelf herberekend (fix 27+29/7):** een
   frozen EAN houdt zijn prijs onbeperkt vast — geen reset, geen dagelijkse
   herberekening. Twee klemmen houden hem daarom binnen de band
   `[bodemprijs, volle prijs]`, elke run, in beide codepaden:
   - `clamp_frozen_to_floor()` (27/7) — tilt omhoog als B-Living de inkoop
     verhóógde, anders verkopen we onbeperkt onder de bodem.
   - `clamp_frozen_to_normal_price()` (29/7, overgenomen uit NL) — zet omlaag
     als B-Living de inkoop verláágde, anders staat het artikel duurder dan
     zijn eigen volle prijs. **Zet daar `frozen[ean] = verse klantprijs`, NOOIT
     via `calculate_klantprijs_for_target_price()`** — die rondt een cent naar
     boven af, waardoor het artikel elke run opnieuw "gecorrigeerd" wordt.
   Gemeten in BE op 29/7: 0 van 88, ook 0 over alle 25 historische snapshots
   (BE bevriest op de concurrentprijs, die ligt vrijwel altijd onder onze
   volle prijs). In NL waren het er 10 van 155. Staat hier als vangnet.
   Gevolg dat Peter kent en accepteert: een optilling kan het koopblok kosten —
   nooit onder de bodem verkopen weegt zwaarder.
11. **Nooit via raw lezen wat we zelf net via de API geschreven hebben
    (fix 18/8):** `add_eans_to_csv()` las de CSV via raw, seconden nadat
    `remove_eans_from_csv()` hem via de API had herschreven. De CDN gaf de
    oude versie, de re-add bouwde daarop verder en zette de 18 zojuist
    verwijderde sync-winnaars ongemerkt terug in de CSV — waarna de
    getriggerde cloud-run ze alle 18 ontdooide, 23 seconden na de sync.
    (Gisteren 17/8 hetzelfde met 4 winnaars; destijds fout gediagnosticeerd
    als normale auto-unfreeze. Slaat alleen toe als een sync én winnaars én
    terugzettingen heeft.) Fix: CSV overal via de Contents-API lezen met
    `Accept: application/vnd.github.raw` (zie `_fresh_headers()`); alle vier
    de `CSV_URL`-constanten wijzen nu naar de API. Nooit terugzetten naar
    raw. Instructie voor NL: `instructie-NL-csv-via-api.md`.
10. **CSV-kolommen ALTIJD op naam zoeken, nooit op positie (fix 5/8):**
    `add_eans_to_csv()` in `sync_buybox.py` schreef naar `row[2]` en crashte
    daardoor op Peters smalle 2-koloms bestand — precies bij het terugzetten
    van een artikel dat zojuist zijn koopblok verloor. Zoek `EAN`,
    `Productnaam` en `Interne referentie` via de header en vul de laatste twee
    alleen als ze bestaan. `remove_eans_from_csv()` deed dit al goed.
    Instructie voor NL: `instructie-NL-csv-kolomnamen.md`.
    **Kop `ean` in kleine letters (fix 24/12, gemeld door NL, Peters ja):**
    kopieert Peter de lijst zelf, dan kan de kop `productinformatie;ean` zijn.
    `load_products()` las dat al goed, maar `remove_eans_from_csv()` en
    `add_eans_to_csv()` zochten exact `EAN` → winnaars bleven in de CSV staan
    en werden de run erna weer ontdooid (valkuil 2). Beide vergelijken nu met
    `.upper()`. Getest zonder netwerk, smal + breed, `EAN` + `ean`: 8/8. Bij
    BE kwam de kleine kop niet voor in de 40 uploads vanaf 13/11.

13. **EANs uit de export normaliseren (fix 19/9):** Peters 2-koloms bestand
    van 17/9 kwam uit Excel met de EAN als getal (`3700837155221,00`). Geen
    van de 163 rijen werd herkend (dag telde als "geen export") en alle 163
    kwamen als onzin in `master_tracked.json` (405 → 569), die alleen maar
    groeit. `normalize_ean()` in `phase2_repricing.py` knipt `,00`/`.0`,
    spaties en quotes weg; gebruikt in `load_products()` én in de vergelijking
    van `remove_eans_from_csv()` (anders blijft een winnaar in de CSV staan →
    valkuil 2). Volglijst op 19/9 via de API opgeschoond: 163 weg, alle 406
    echte EANs behouden. Wetenschappelijke notatie (`8,71652E+12`) is niet te
    herstellen en wordt overgeslagen. Ochtendcontrole: telt de export
    opvallend weinig geldige EANs, dan eerst het formaat bekijken.

14. **Statusbestanden: goed gelezen of helemaal stoppen (fix 25/12, Peters
    ja):** alle `load_*`-functies en `fetch_json()` gaven bij een mislukte
    lezing stilletjes een lege lijst terug. De cloud-run controleerde vooraf
    wel drie bestanden (preflight van 17/8), maar haalde ze daarna nóg een
    keer op; de pc-taken hadden geen controle. Aanleiding: run 51661168188
    (24/12 21:25) stopte op een 503 van GitHub op `frozen.json`; daarbij
    bleek het gat. Nagebootst met echte gegevens deed de oude code: 65 van
    171 bevroren prijzen verkeerd in de feed, `master_tracked.json` van 325
    naar 182, en de ochtendtaak overschreef `frozen.json`. In het echt niet
    gezien in 200 runs (17-25/12). Nu loopt alles via
    `lees_statusbestand()` in `phase2_repricing.py`: 4 pogingen (na 5, 10 en
    20 s), ook bij 404, onleesbare of verkeerde inhoud, daarna `[ABORT]` +
    exit 1 zonder upload (staat in de prefix-lijst van `scheduled_run.py`).
    De aparte preflight is daarmee vervallen. **Nooit terug naar "geef maar
    een lege lijst": leeg en onleesbaar zijn niet hetzelfde.** Een nieuw
    statusbestand moet dus eerst op GitHub bestaan. Getest 25/12: 51/51, en
    zonder storing exact dezelfde uploads als de oude code.

12. **Volle prijs en bodem ALTIJD uit de VERSE feed-klantprijs berekenen,
    nooit uit `frozen[ean]` (analysefout 2/9, door Peter gevangen):**
    `frozen[ean]` is de klantprijs waarop we het koopblok wonnen, niet de
    huidige inkoop. Bij 100 van de 143 bevroren artikelen was de inkoop
    sindsdien gestegen. Een analyse die `calculate_normal_price(frozen[ean])`
    als "volle prijs" nam, concludeerde dat álles al op de volle prijs stond
    en er niets te halen viel — fout; de echte volle prijs lag tot €60 hoger.
    Voorbeeld 8716522104899: feed 12,04 → vol €39,80, wij stonden op €34,99
    (= vol op de oude 10,19, toevallig ook de nieuwe bodem). De
    productiecode (`optimize`, beide clamps) doet dit goed via
    `bliving_klantprijzen[ean]`; de valkuil zit in losse analyses.

## Winkel dicht 23-25 sept + vakantie 25 sept t/m 2 okt 2026

**Beide bol.com-accounts staan sinds 23/9 UIT** (B-Living-bestelling komt
24/9 binnen; met 4-8 dagen levertijd zou een nieuwe order een onhaalbare
leverdatum krijgen — Peter is 2/10 ~23:45 pas thuis). Live gecheckt 23/9
08:30: ons aanbod staat niet op bol.com (0 van 8 bevroren zichtbaar). Dat is
het gevaarlijkste geval voor dit systeem — drie gevaren:
1. **Sync** ziet bij ALLE bevroren artikelen "koopblok kwijt" en ontdooit
   ze in één keer → reset naar vol → stapjes naar de bodem.
2. **Optimize** verhoogt zonder koopblok (vervuilt de meting).
3. **Een export gemaakt terwijl de winkel uit staat** bevat álle artikelen;
   de cloud zou de bevroren artikelen daaruit bij de dagwissel ontdooien.
   Dus: geen export maken/uploaden zolang de winkel uit staat, en na het
   aanzetten minstens een dag wachten (bol.com wijst de koopblokken dan pas
   opnieuw toe). De export van 23/9 07:57 (154 st.) was van vóór het sluiten.

**Gebouwd 23/9 (Peters instructie via NL, `instructie-BE-winkel-dicht-en-
vakantie.md` in de NL-map):** `WINKEL_DICHT_VAN/TOT` (23-25/9) en
`WINKEL_DICHT_TAKEN = ("probe_start", "sync")` in `scheduled_run.py`; in
dat venster schrijft de wrapper `[WINKEL DICHT] <taak> overgeslagen` naar
het lokale log én `automation_log.json` en start het script niet. De
snelstart (morning) draait door: die verlaagt alleen en bevriest niets.
Getest op 22/9 (normaal), 23/9 (probe_start+sync overgeslagen, morning
normaal), 25/9 (overgeslagen), 26/9 (normaal). Gaat de pc aan terwijl de
winkel nog uit staat: `WINKEL_DICHT_TOT` verlengen. Reserve zonder code:
`taken_pauzeren.bat` / `taken_hervatten.bat` in de projectmap zetten de
vier BE-taken uit/aan (schtasks /DISABLE /ENABLE).

**Planning:** winkels gaan waarschijnlijk in het weekend 26-27/9 op afstand
weer aan (tip NL: zondagavond i.p.v. zaterdag = een dag extra speling), pc
blijft uit t/m 2/10, **eerste verse upload za 3/10** als de pc weer aanstaat
en de winkel al een week aan is. Eerste sync daarna: tientallen
ontdooiingen = opruimen, geen verlies van die dag.

**Afloop (3-4/10):** Peter zette bol.com op 25/9 's ochtends al weer aan
(leveren uiterlijk 7/10); live-check 25/9 08:10: 9 van 9 bevroren artikelen
weer zichtbaar mét koopblok op de oude prijs. Pc uit van 25/9 tot 3/10
02:21; cloud draaide de hele week zonder één mislukte run. Bij het
aanzetten haalde de taakplanner **alle vier de taken tegelijk** in
(02:21:35, drie scrapers parallel — tegen de regel, maar het aantal
mislukte checks was normaal: 32 tegen 33-34 op gewone dagen; geen schade).
Opruim-sync: van 155 bevroren **19 verloren**, 7 nieuw; sync 3/10 14:15
nog 3 verloren, 5 nieuw → **148 bevroren op 4/10**. Optimize 3/10: 17
verhoogd (+€72,62), alle 17 houden. Het winkel-dicht-venster en de
vakantiepauze zijn verlopen en doen niets meer; de code mag blijven staan
(datums in het verleden) en is herbruikbaar door de datums aan te passen.

## Levertijd-pauze vanaf 21 dec 2026 (Peters ja 21/12)

Peter zette op 21/12 de levertijd in bol NL+BE van 3-5 naar 4-8 dagen
(B-Living dicht met de feestdagen); "waarschijnlijk over 2 dagen terug".
Met 4-8 dagen pakken snellere verkopers koopblokken; de sync zou die
bevroren artikelen loslaten en ze laten zakken terwijl ze met de trage
levertijd toch niet winnen → marge weg. Daarom het winkel-dicht-venster
hergebruikt in `scheduled_run.py`: `WINKEL_DICHT_VAN` 21/12, `TOT`
voorlopig 31/1/2027, `WINKEL_DICHT_REDEN`; sync (14:15) en optimize
(10:45) worden overgeslagen met een `[WINKEL DICHT]`-regel. Snelstart en
cloud lopen door. Export van 21/12 06:47 bevatte nog maar 1 bevroren
artikel (effect nog niet zichtbaar). **Peter uploadt geen export zolang
de pauze loopt.** **Zodra Peter meldt dat het weer 3-5 is: `TOT` op de
dag DAARNA zetten** (bol wijst koopblokken pas na ~een dag opnieuw toe),
dan weer exports uploaden. Eerste sync daarna ruimt op wat echt verloren
is. Bordtaak 24/12 als geheugensteun.
**Opnieuw 28/12 t/m 31/12 (Peters ja 27/12):** levertijd rond oud en nieuw
weer 4-8 dagen; Peter zet hem wo 30/12 terug op 3-5. Optimize en sync
slaan 28 t/m 31/12 over, geen export uploaden in die dagen, **eerste
nieuwe export vr 1/1/2027**. Meldt hij wo 30/12 dat het later wordt: `TOT`
en de uploaddatum mee opschuiven.
**30/12:** Peter heeft de levertijd weer op 3-5 dagen gezet. Planning
ongewijzigd: pauze t/m 31/12, optimize en sync vanaf 1/1, eerste export 1/1.
**Opgeheven 22/12 (23:45):** Peter meldt levertijd weer 3-5 dagen.
`WINKEL_DICHT_TOT` = 23/12 (t/m), dus 23/12 nog pauze; optimize en sync
lopen weer vanaf 24/12. Eerste nieuwe export ook 24/12 (een export van
23/12 kan bevroren artikelen bevatten die door de 4-8 dagen tijdelijk
verloren zijn; de cloud zou die loslaten).

## Vakantiepauze 25 sept t/m 2 okt 2026 (gebouwd 16/9, zelfde opzet als NL)

Peter is weg van vr 25/9 t/m vr 2/10; de leverbelofte staat dan op 4-8 dagen
in plaats van 3-5 werkdagen, en **de pc thuis gaat uit**. Daarom:
- `VAKANTIE_VAN`/`VAKANTIE_TOT` in `probe_recovery.py`; `optimize` stopt in
  dat venster als eerste stap met een `[VAKANTIE]`-regel, laadt niets en
  verhoogt niets. Verlagen, bevriezen en sync lopen door (die geven geen
  marge weg die er niet was). Na 2/10 gaat het vanzelf weer aan; niets
  terug te draaien. Getest op 24/9, 25/9, 28/9, 2/10, 3/10.
- `[VAKANTIE]` staat in de prefix-lijst van `scheduled_run.py`, dus de regel
  komt in `automation_log.json` en is op afstand te zien.
- Met de pc uit draaien snelstart/optimize/sync sowieso niet; alleen de
  cloud-cron loopt (reset, €0,50-stappen, bevroren vasthouden, klemmen).
  Bevroren artikelen die door de levertijd het koopblok verliezen worden
  NIET ontdooid tot de eerste sync na terugkomst — dat is opruimen, geen
  verlies van die dag. Verwacht dan tientallen ontdooiingen.
- **Peters besluit 16/9: tijdens de vakantie GEEN export uploaden.** Met de
  pc uit leest alleen de cloud zo'n bestand; die zou de bevroren artikelen
  erin ontdooien en per run €0,50 omlaag zetten. Niet uploaden = alle
  bevroren prijzen blijven staan; de eerste sync na terugkomst ruimt in één
  keer op. ~~Laatste upload vóór de vakantie: do 24/9~~ → **vervallen (23/9):
  winkel is al dicht, dus géén upload meer; eerste upload za 3/10.**
- Bij terugkomst: pc aan, taken halen zichzelf in. Eerste ochtendcontrole:
  verliezers per verkoper bekijken — de meeste komen door de levertijd, niet
  door de prijs. Geen regelwijziging op basis van die week.

## AUTOMATISCH SINDS 17/8 — eerst lezen vóór je iets draait!

De dagelijkse routine draait sinds 17/8 via de **Windows-taakplanner** (vier
taken "Bol BE 1-4": 09:00 snelstart, 10:45 probe-start, 12:15 probe-check,
14:15 sync — sinds 18/8, BE ruilde met NL: NL kreeg de vroege sloten omdat
dat Peters belangrijkste winkel is), via `src/scheduled_run.py`. De taken wekken de pc uit de
slaapstand (`-WakeToRun`, wektimers staan aan) en halen gemiste runs in
(`-StartWhenAvailable`). Peter hoeft alleen nog 's ochtends de CSV te uploaden.

**Draai de routinestappen dus NIET meer handmatig** — dat geeft dubbele runs en
rate-limiting. Wat een sessie nog wél doet:

1. Bij sessiestart: `automation_log.json` lezen via de **Contents-API** (niet
   de raw-URL — die cachet én gaf op 17/8 een 429). Laatste 60 runs, per run
   taak/tijd/duur/exitcode/resultaatregels. FAILED-runs, ontbrekende taken of
   rare aantallen: uitzoeken en aan Peter melden. Volledige uitvoer staat
   lokaal in `logs/automation-JJJJ-MM.log`.
2. Handmatig ingrijpen alleen bij een storing of op Peters verzoek.
   NB: taak 2 ("probe starten") draait sinds 1/9 `probe_recovery.py optimize
   200` (limiet 40 tot 3/9), niet meer de oude gok-probe. Taak 3 ("probe controleren") staat nog in
   het schema maar meldt normaal "No probes currently in progress" — dat is
   correct, niet een gemiste run.
3. `taken_aanmaken.ps1` (projectmap) maakt de taken opnieuw aan als dat ooit
   nodig is — Peter moet dat zelf uitvoeren (permissieblokkade voor Claude,
   ook op 26/10 weer geweigerd). **Laat Peter `taken_aanmaken.bat`
   dubbelklikken** (sinds 26/10): rechtsklik "Uitvoeren met PowerShell"
   werkt op deze pc niet (venster gaat direct dicht). De controle onderaan
   toont per taak de starttijd.
   **Wintertijd-fout in de taakplanner (gevonden 26/10, via NL):**
   `New-ScheduledTaskTrigger -At` sloeg de starttijd op MET tijdzone
   (`2026-08-21T08:00:00+01:00`); Windows houdt die op hetzelfde
   wereldtijd-moment vast, dus sinds 25/10 liepen alle vier de taken een
   uur te vroeg (08:00/09:45/11:15/13:15, gezien in
   `logs/automation-2026-10.log`). Fix in het script: StartBoundary zonder
   tijdzone opslaan, en een tijd die vandaag al voorbij is pas morgen laten
   beginnen (anders start `-StartWhenAvailable` meteen een inhaalrun).
   Peter draaide het op 26/10 ~16:30; gecontroleerd: starttijden
   `2026-10-27T09:00:00` enz. zonder tijdzone, WakeToRun en
   StartWhenAvailable aan, geen extra run gestart. Bij zomer/wintertijd
   hoeft er aan de taakplanner nu niets meer te gebeuren (wel aan de
   cloud-cron).
4. **Ontbreekt een taak in `automation_log.json` maar staat hij lokaal in
   `logs/` met exitcode 3221225786 (0xC000013A)?** Dan is het consolevenster
   gesloten (gezien 20/8, probe-start 10:45: Peter klikte het zwarte venster
   weg). Sinds 21/8 draaien de taken via `pythonw.exe` + `CREATE_NO_WINDOW`,
   dus er komt geen venster meer op. Komt de code toch terug: controleren of
   `taken_aanmaken.ps1` opnieuw gedraaid is na die wijziging.

**`getaddrinfo failed` / `NameResolutionError` in een lokale taak (uitgezocht
19/9):** in heel september 1× bij BE (5/9, sync 14:15, poging 1/3 op
api.github.com; poging 2 lukte, run normaal af). Oorzaak: de pc viel om
14:14:54 in slaap, zes seconden vóór de taaktijd; de taak wekte hem, startte
85 s te laat in dezelfde seconde als het ontwaken, en het netwerk was er nog
niet. Normaal wekt Windows de pc ~30 s vóór de taak en gaat het goed (5/9
10:45 en 14/9 09:00). Achtergrond: deze pc (ASUS PRIME B450-PLUS) gaat na
15 min niets doen slapen en wordt in 673 van de 701 gevallen na ~88 s weer
gewekt met als bron "Power Button" — een hardwaresignaal, geen taak en geen
muis/toetsenbord; alleen 9× sliep hij langer dan 10 min. Een taaktijd die in
zo'n slaapje valt geeft deze fout. Onschuldig (retry vangt het op); geen
codewijziging nodig. **Oorzaak gevonden 19/9 (test met Peter):** met de
netwerkkabel eruit sliep de pc 125 minuten door (tot Peter hem zelf wekte),
tegen ~88 s in 673 van 701 eerdere gevallen — ook alle 11 eerdere
handmatige slaapstanden werden binnen 2 min gewekt. De netwerkkaart
(Realtek PCIe GbE, staat in `powercfg /devicequery wake_armed`) wekt de pc
dus op netwerkverkeer; het moederbord meldt dat als "Power Button".
Oplossing is een Windows-instelling (Apparaatbeheer → netwerkkaart →
Energiebeheer → wekken uitzetten of "alleen magic packet"); dat doet Peter
zelf, Claude wijzigt geen systeeminstellingen. **Gedaan door Peter op 19/9
~19:40:** vinkje "Dit apparaat mag de computer uit de slaapstand halen" uit;
`powercfg /devicequery wake_armed` toont de Realtek niet meer (alleen muis
en toetsenbord), netwerk werkt. Terugdraaien = vinkje weer aan. Controle
vanaf 20/9: slaapt de pc door (Power-Troubleshooter-events, slaapduur
>> 2 min) én starten alle taken op tijd (starttijd in
`logs/automation-*.log` binnen ~5 s van het schema). Taken wekken de pc via
wektimers (staan aan) ~30 s vooraf en houden hem wakker tot ze klaar zijn
(gezien 5/9: sync 477 s, pc sliep 2 s na afloop weer in).

**Storing 17/8, relevant voor logs van rond die datum:**
raw.githubusercontent.com gaf 429 op al onze bestanden (Channable kreeg
dezelfde fout op de feeds van NL én BE). Daarom zit er sinds 17/8 een
preflight in `github_action_reprice.py`: kan de cloud-run frozen/state/
master_tracked niet via raw lezen, dan stopt hij zónder upload — anders zou
hij een feed publiceren met alle bevroren prijzen gewist. Rode
workflow-mails tijdens zo'n storing zijn dus bewust en veilig.
(Sinds 25/12 vervangen door `lees_statusbestand()`, zie valkuil 14.)

## Oude handmatige ochtendroutine (alleen nog als noodprocedure bij een taakplanner-storing)

1. Controles: probe-backup leeg? CSV-uploadtijd + artikelaantal via
   Contents-API; wacht tot de raw-URL hetzelfde aantal geeft (zie valkuil 1).
2. `python src/match_prices.py` (in achtergrond, duurt ~10 min bij ~250
   artikelen): bevriest artikelen die al winnen, zet de rest op
   concurrentprijs −€0,02 (geklemd op de bodem), verwijdert winnaars uit de
   CSV, uploadt alles.
3. Rapporteer kort (tabelletje): nieuwe winnaars/totaal bevroren, onderboden,
   op bodem, mislukt. Signaleer daarna zelf verbeterkansen — Peter wil niet
   alleen cijfers horen.
4. ~2 uur later, op Peters seintje: `python src/sync_buybox.py` — verse
   winnaars bevriezen, verliezers ontdooien, big-gaps bijwerken. Rapporteer.
5. **Na een probe-check met terugzettingen: ~90 min GEEN sync draaien.** De
   teruggezette prijs staat wel in onze feed maar is nog niet door Channable
   geïmporteerd, dus bol.com toont nog de probe-prijs. Een sync leest dat live,
   denkt "koopblok kwijt" en ontdooit die artikelen voor niets. NL mat 11 valse
   verliezen van 15 op 17/8; BE had er die dag 0 van 3, dus het bijt niet altijd
   — maar het schaalt mee met het aantal terugzettingen. `probe_recovery.py check`
   waarschuwt hier sinds 17/8 zelf voor.
6. Optioneel (op afspraak): marge-herstel op bevroren artikelen. Sinds 17/8
   automatisch: `probe_recovery.py candidates [n]` toont de beste kandidaten,
   `auto [n]` selecteert én start, `check` (na Peters seintje, ~90 min later)
   houdt winnaars en zet verliezers terug. Selectie = hoogste winst
   (volle prijs bij VERSE inkoop − huidige bevroren prijs), minimaal
   `MIN_GAIN` (€10), met `COOLDOWN_DAYS` (14) via `probe_history.json`
   `{ean: {date, klantprijs}}` — **vlakke termijn, geen uitzonderingen.**
   Op 24/8 is geprobeerd die te versoepelen (7 dagen + vrijstelling zodra de
   bevroren prijs veranderd was, want dat leek een nieuwe cyclus). Uitkomst de
   volgende dag: 15 kandidaten, €768 in het spel, **0 behouden, 15 teruggezet**
   — tegen 12/15, 15/15 en 11/13 bij verse kandidaten. De redenering was
   omgekeerd: een recent VERANDERDE bevroren prijs betekent dat een concurrent
   ons actief onderbood, dus die is er nog. Een ONveranderde prijs is juist het
   gunstige signaal. Niet opnieuw versoepelen zonder nieuwe meting. Winnaars vallen vanzelf af (staan dan op volle prijs).
   Ronde-historie: 21/7 top-15 → 9 behouden (~€597); 22/7 volgende 15 → 1;
   17/8 ronde 1 (15, winst €32-51) → **12 behouden, €521,74**; 17/8 ronde 2
   (20, winst €17-32) → **8 behouden, €200,19**.
   **Vuistregel uit 17/8: onder ~€25 winst zakt het behoud naar ~40%.**
   Verhoog liever de drempel dan dieper in de lijst te graven.
   Selectiecriteria die NIET voorspellen (getest 17/8 met NL): bedrag, dagen
   onafgebroken bevroren, productgroep — onze 3 verliezers waren allemaal
   vliegengordijnen, maar 6 van de 12 winnaars óók. Niet opnieuw onderzoeken
   zonder nieuwe data.

## Werkwijze met Peter

- Nederlands, informeel ("je"), **stap voor stap, niet te veel informatie in
  één keer**. Als Peter zelf iets moet doen (GitHub UI, Channable): één stap
  per bericht, simpel uitgelegd, wachten op "klaar".
- Direct handelen bij de ochtendmelding; bij vragen over cijfers eerst zelf
  verifiëren tegen GitHub (`origin/main` / API), nooit uit het hoofd.
- Afwijkingen (bv. koopblok-teller daalt) eerst zelf verklaren
  (auto-unfreeze? bodem-fluctuatie? zie audit_report) vóór je het als
  probleem meldt.
- Peter accepteert bewust dat sommige artikelen nooit winnen (concurrent
  onder onze bodem) — geen features voorstellen om dat te "fixen".

## Status per 2 september 2026 (verifieer bij sessiestart tegen GitHub!)

- **133 bevroren koopblokken** (4/9 09:00; schommelt 125-145), 40 in `no_competitor`,
  `big_gap` op 0, audit schoon, nul mislukte cloud-runs, 0 onder de bodem
  (live gemeten 2/9). Bevroren schommelt normaal tussen ~120 en
  ~150; dat is auto-unfreeze, geen probleem.
- **Peters besluit 6/9: het systeem blijft zoals het nu staat.** Optimize
  met limiet 200 en levertijdregel (geen concurrent → €5-stapjes; concurrent
  trager → net eronder; even snel/sneller → met rust), niet boven de
  concurrent. Geen nieuwe voorstellen om de prijsregels te veranderen tenzij
  de cijfers omslaan (verliezen in de "geen concurrent"- of "trager"-groep).
- **Alles draait automatisch** via de taakplanner (zie hoofdstuk hierboven).
  Peter uploadt 's ochtends alleen de export. Een sessie doet de
  ochtendcontrole op `automation_log.json` en rapporteert; verder niets
  handmatig draaien.
- **De grote verandering van 1/9:** concurrentprijzen zijn uitleesbaar via de
  prijsoverzichtspagina, waardoor de gok-probe vervangen is door
  `optimize` — zie het hoofdstuk daarover. Eerste ronde 19 verhoogd
  (+€66,26/cyclus), tweede ronde 1 verhoogd. **Alle 19 hielden hun koopblok**,
  gecontroleerd op 2/9.

### Openstaand / in de gaten houden

1. **Is €0,02 onder de concurrent genoeg?** Bij ons wel (19/19 gehouden), bij
   NL niet (47 van 59 verloren). Verklaring gemeten op 2/9: BE levert
   9 september waar de concurrenten op 14 september zitten — wij zijn vijf
   dagen sneller én hebben 8,9 tegen hun 8,1. Toch elke ochtend controleren
   of verhoogde artikelen in de export opduiken; de lijst van 1/9 staat in
   `logs/optimize-2026-09-01.txt`. `UNDERCUT_EUR` in `probe_recovery.py` is
   de knop.
2. **Gemeten op 2/9 — zie het hoofdstuk over concurrentprijzen.** 41% van
   de artikelen met concurrent winnen we terwijl we duurder zijn (tot 3,10%).
   Twee beslissingen: (a) groep A bewust boven de concurrent zetten (€652
   ruimte, koopblokrisico) — **BESLIST DOOR PETER 4/9: NIET DOEN.** Geen
   nieuwe voorstellen hierover; de regel blijft "nooit boven de goedkoopste
   concurrent". Reden: **waarschuwing van NL (4/9):** bij
   8716522090192 verloor NL het koopblok op €5,10 ónder Izziet (5 dagen
   trager) aan toonies-woondeco die €7 DUURDER én 5 dagen trager was; op €10
   eronder wonnen ze wel. Er is dus een derde factor naast prijs en
   levertijd (beoordeling / bol's eigen weging), en "trager" is geen
   vrijbrief. Onze 41% "koopblok ondanks duurder" kan deels die factor
   zijn — die kan zich tegen ons keren zodra we de buffer weghalen. Bij een
   verliezer altijd nakijken wie het koopblok HEEFT, niet alleen dat wij het
   kwijt zijn. (b) GEDAAN 3/9: limiet op 200.
   Eerste brede run 3/9 10:45: 140 bekeken, **43 verhoogd (+€134,76/cyclus)**:
   33 zonder concurrent (€5-stapjes, €114,36) en 10 tegen een concurrent
   boven ons (€20,40). Sync 14:15: **6 verloren, alle 6 uit de
   concurrent-groep, 0 uit de €5-groep.** Lijst: `logs/optimize-2026-09-03.txt`.
   Levertijd verklaart het: de 6 verliezers stonden tegen Sebic (levert
   2 dagen SNELLER dan wij) en Boholifestylestore (even snel); de 4 die
   hielden tegen Cactula/Bohemian ("1 - 2 weken", wij sneller) —
   8716522104899/104905 hielden zelfs bij gelijke levertijd én gelijke prijs.
   Dus: **"net onder de concurrent" werkt alleen als wij sneller leveren;
   bij even snel of sneller kost het het koopblok.** NL mat hetzelfde (20%
   behoud bij "even snel"). **GEBOUWD 3/9 (Peters akkoord):** de
   concurrent-tak in `optimize` verhoogt alleen nog als de concurrent trager
   levert. `check_all_offers()` leest nu ook de levertijd per verkoper (veld
   achter "Inclusief verzendkosten" op de prijsoverzichtspagina);
   `levertijd_naar_dagen()` maakt er een BEREIK van en `vergelijk_levertijd()`
   in `phase2_repricing.py` oordeelt: `trager` (vroegste dag ná onze laatste)
   en `later` ("1 - 2 weken" tegen ons "uiterlijk <datum>": niet vroeger,
   wel later — 22/22 gehouden) → verhogen; `gelijk`, `sneller`, `onbeslist`,
   `onbekend` → laten staan, geteld als "overgeslagen" per oordeel in de
   `[DONE]`-regels. Live-check 3/9: kussen vs Cactula → gelijk (niet), vs
   Bohemian "1 - 2 weken" → later (wel), vs Sebic 8 sept → sneller (niet) —
   exact de drie uitkomsten van de sync. `optimize-dry [n]` = droogloop
   zonder upload; droogloop 3/9 15:00: 8 zou verhogen (allemaal €5-stapjes
   zonder concurrent, €11,07), 96 ongemoeid, 0 overgeslagen, 21 mislukt.
   **Eerste echte run 4/9 10:45:** 131 bekeken, 8 verhoogd (allemaal
   €5-stapjes zonder concurrent, +€11,07), 98 ongemoeid, **6 overgeslagen =
   exact de 6 verliezers van 3/9** (Sebic ×3 en Woonuden → sneller,
   Boholifestylestore ×2 → gelijk), 19 mislukt. De 6 waren die ochtend om
   09:00 via de normale dagroute al weer bevroren op hun oude prijs; export
   4/9: 0 van de 33 €5-stapjes verloren, 19/19 van 1/9 nog steeds goed.
   Nieuwe levertijdzin gezien en goed gelezen: "Voor 23:59 uur besteld,
   woensdag in huis" (weekdag-tak). **Sync 4/9 14:15: alle 8 verhoogde
   hielden**, +2 nieuwe winnaars, 1 gewone dagverliezer (8717266051616,
   €14,71-artikel dat uit de B-Living-feed is verdwenen; koopblok bij
   WOHI-BE €13,95, ons aanbod staat niet meer op de overzichtspagina —
   niets mee te doen). Levertijdzin "Op voorraad" → None → veilige kant.
   Regel na dag 1: 8/8 (geen concurrent), rem 6/6 correct. Stand 6/9: geen
   concurrent 15/15, trager 1/1 (8716522110005 tegen Izziet 17 sept vs wij
   14 sept, +€0,86, gehouden), rem 22/22 correct; 76 verhoogde sinds 1/9
   allemaal nog bevroren.
3. **NL bouwt een levertijd-afhankelijke regel** (concurrent trager → omhoog,
   sneller → niets doen). Wij nemen die niet over zolang onze cijfers goed
   blijven; wel het resultaat volgen.
4. Klein gat: de `last_published`-prijs die na een mislukte check wordt
   vastgehouden, wordt niet actief tegen de bodem geklemd. Audit-controle 3
   signaleert het en de eerstvolgende cloud-run corrigeert het.
5. ~~In de herfst het cron-schema 1 uur schuiven~~ **GEDAAN 26/10** (elk
   UTC-uur +1, 24/24 gecontroleerd tegen de labels; NL-instructie
   `instructie-BE-wintertijd.md`). ~~Volgende keer: 28 maart 2027, elk
   UTC-uur −1.~~ **Vervallen 7/12: er staat geen cron meer in
   `reprice.yml` (wekker neemt het over).**

6. **Levertijd "onbekend" bij optimize (gezien 24/12, niet uitgezocht):**
   sinds ~9/12 krijgen 17-21 artikelen per dag het oordeel `onbekend`
   (daarvoor 0-5), meestal omdat ONZE eigen levertijd als '?' gelezen
   wordt. Onschadelijk: de prijs blijft staan. Mogelijke marge op 24/12
   hooguit €57,30 over 17 artikelen. Aan Peter gevraagd of het uitgezocht
   moet worden; nog geen antwoord.
7. **7 koopblokken kwijt bij de sync van 26/12 (uitgezocht 27/12 00:20,
   alleen gelezen):** 171 -> 164 bevroren. Twee verkopers: Woonuden-Damestas
   (4 theelichthouders) en RC Hellevoet (3x Indi: pannenlap, ovenwant,
   schort; "Op voorraad", in december niet eerder in ons log). Bij 5 van de
   7 zitten zij EUR3,83-4,66 onder onze bodem: niets aan te doen. Bij 2
   zijn wij goedkoper en winnen zij toch: 8717266342493 (wij 15,56, RC
   Hellevoet 16,50) en 8716522113051 (wij 15,73, Woonuden 15,95). Geen
   regelwijziging. Komt RC Hellevoet vaker terug, dan is dat een nieuwe
   snelle verkoper om te volgen.
   **Mislukte cloud-runs door 503 op `frozen.json`: twee**, 24/12 21:25 en
   25/12 11:40 (run 51771975257), allebei voor valkuil 14 live ging.
   Daarna t/m 26/12 21:25 38 van 38 groen.
   Derde mislukte run: 28/12 14:10 (52301865657), GitHub gaf 502 bij het
   uploaden van de XML. De XML was er toch op gekomen (commit 002effa5,
   14:10); alleen `state.json` is die run overgeslagen. Run van 15:10 groen.
   Geen schade.
   **1/1/2027, 14 bevroren artikelen los door de nieuwe export** (165 -> 153, 2
   nieuw): bij 10 heeft Sky Home & Living het koopblok (nieuw in ons
   dossier), EUR1,08-9,17 onder onze bodem; MIEK-België 2, Lily sparkx BE 1,
   ook onder de bodem. Eén is al terug (8716522078350). Geen wijziging.
8. **41 Sun Arts-artikelen zonder EAN in de feed (sinds 29/12, gemeld door
   de B-living-feedchat, gemeten 14:10):** artikelnummer kreeg "-D"
   (440013 -> 440013-D) en het EAN-veld is leeg; titel, prijs en voorraad
   gelijk. Ook poef 7052GGJN01-D (al sinds 24/12). Wij koppelen op EAN, dus
   zij gaan zonder prijsaanpassing en zonder EAN door naar Channable.
   Op bol.com staat ons aanbod er bij geen van de 41 meer (controle: 8 van
   8 gewone artikelen wel). 17 ervan zijn bevroren, 12 gevolgd. Bevroren
   prijzen blijven in `frozen.json` staan (404 = mislukte check, ontdooit
   niet) en gelden weer zodra de EAN terugkomt. Betekenis van "-D" onbekend;
   Peter mailde Bas 29/12.
   **EAN's en foto's aangevuld, live 29/12 (Peters ja in deze chat; hij
   wacht niet op Bas, "de voorraad klopt"):** `_vul_oude_eans` (42 vaste
   nummers, alleen bij leeg EAN-veld en als de EAN nergens anders in de
   feed staat) en `_vul_oude_fotos` (41, alleen zolang de feed het logo
   "placeholder/default" op b-living.eu geeft; na de feedwissel van 4/1
   volgen we vanzelf de feed). Zit in `load_bliving_feed`, dus ook in de
   XML voor Channable. Artikelnummer blijft "-D", voorraad en klantprijs uit
   de feed. Of Channable op EAN of artikelnummer koppelt is niet nagekeken.
   Getest: 19/19. Stoppen de artikelen, dan verdwijnen ze vanzelf zodra ze
   uit de feed zijn; lijsten `OUDE_EANS`/`OUDE_FOTOS` mogen dan weg.
   **Controle op bol.com 29/12 17:47 (ruim 3 uur na live):** 31 van de 42
   terug met ons aanbod, 11 van de 17 bevroren, alle 31 met een echte foto
   (geen logo; 440506-D toont op bol alleen de doos). Prijs: 27 exact goed,
   4 op de prijs van de run ervoor (200,05 i.p.v. 199,57: één
   €0,50-stapje achter, normale vertraging). Nog niet terug: 440023-D,
   440038-D, 440039-D en 440042-D (alleen andere verkopers) en 440579-D,
   440582-D, 440584-D, 440593-D, 440594-D, 440597-D, 440599-D (bol vindt ze
   niet, 404; op 440593-D na bevroren). Ze staan wel goed in onze XML, met
   voorraad; oorzaak nog onbekend.
   **Controle 29/12 20:47:** zelfde 31 terug en dezelfde 11 niet; alle 31
   prijzen nu exact goed. In onze XML is geen verschil te vinden tussen de
   11 en de 31 (alle velden gevuld, voorraad 10-229, zelfde soort prijs), dus
   de oorzaak zit na onze lijst (Channable of bol). De 6 bevroren stonden
   eerder wél bij ons op bol. Volgende controle 30/12 08:47.
   **Oorzaak en naar de bodem (29/12 ~21:10, Peters ja):** 440579-D staat
   in het verkoopaccount wél, met onze prijs en voorraad, maar "Niet te
   koop" met 1 van 5 prijssterren; Peter: allemaal te duur. Vijf ervan
   stonden sinds 16/10 bevroren op de volle prijs. **Gat in het systeem:**
   toont bol een bevroren artikel niet (404), dan telt dat als mislukte
   check, dus het ontdooit nooit en zakt nooit (**gedicht op 31/12, zie
   punt 10 B**). Alle 11 op de bodem gezet:
   één run in `frozen.json` op de bodemprijs (52603677226), daarna eruit.
   De 7 die bol niet toont staan nu in `no_competitor.json` (geen dagelijkse
   reset, blijven op de bodem); de 4 met een andere verkoper volgen de
   gewone dagroute. Let op: wordt een van de 7 zichtbaar én bevroren, dan
   kan optimize hem weer €5 per dag verhogen tot bol hem opnieuw verbergt.
   **30/12 08:27:** 1 van de 11 is terug op de bodemprijs (440582-D, €171,01);
   de andere 10 nog niet. Nog 6 bevroren artikelen toont bol niet, alle op
   volle prijs (8014772136517, 8716522083057, 8716522073966, 4004947363262,
   3700837100849, 8718483100101): op 30/12 14:36 naar de bodem gezet (Peters ja),
   zelfde manier: één run vast op de bodemprijs, daarna uit `frozen.json`
   (159 → 153) en in `no_competitor.json`.
9. **Automatische aanvulling voor "-D" (LIVE sinds 30/12 14:35, commit 4dae28ce, Peters ja
   in deze chat):** 30/12 kwamen er 38 "-D" bij (nu 80). Het programma
   onthoudt per artikelnummer de laatst bekende EAN en foto in
   `artikel_geheugen.json` en vult die aan bij een "-D" met leeg EAN-veld of
   logo; vervangt de vaste lijsten `OUDE_EANS`/`OUDE_FOTOS`. Regels en waarom:
   commentaarblok "Artikelgeheugen" in `phase2_repricing.py`. Zet ook een
   dubbele EAN recht (30/12: 7003GFBC02 kreeg de EAN van 7001BA009). Getest
   33/33 op de echte feed. **Zonder `artikel_geheugen.json` op GitHub stopt
   elke run** (valkuil 14); het is een databestand, nooit vanuit deze map
   committen. 7027GSM9121-D en 7027GSM9802-D worden bewust overgeslagen: het
   oude nummer staat ook nog in de feed.
   Eerste run 52761171776: groen, 78 EAN's en 77 foto's aangevuld, kussen
   hersteld, geen dubbele EAN, vaste prijzen gelijk, audit schoon.
   **Antwoord Bas 30/12 (via de feedchat):** "Dit is niet goed gegaan met
   importeren. Inkoop is nu bezig om alles te corrigeren." Wat precies fout
   is, staat er niet bij: misschien alleen de lege EAN en foto, en blijft de
   "-D" (zo denkt Peter). Beide kan zonder codewijziging: komt het oude
   nummer terug, dan geldt dat; houdt de "-D" zijn nummer en krijgt hij zelf
   EAN en foto, dan gaan die voor (nagebootst op de echte feed, 30/12).
   Enige gevolg in dat tweede geval: de EAN's van banken 7027GSM9121 en
   7027GSM9802 staan dan dubbel in onze XML (oud nummer + "-D"), met dezelfde
   klantprijs (52,70) maar andere voorraad. Prijs klopt; wat Channable met
   een dubbele EAN doet is niet nagekeken. Dan bekijken, nu niets doen.
   Vondst: de feed wordt afgekeurd als meer dan 5% geen EAN heeft; 30/12
   was dat 111 van 5284 (2,1%). De aanvulling gebeurt vóór die controle, dus
   ook honderden extra "-D" geven geen afkeuring (getest met 600).

   **Controle op bol.com 30/12 18:04:** 61 van de 78 "-D" staan er weer van
   ons, met echte foto en goede prijs (één liep één €0,50-stapje achter).
   Beide kussens goed. 17 niet: 7 met alleen andere verkopers (de 4 van punt 8
   plus 7016GST6215-D, 7027GSM6059-D, 7027GSM6069-D) en 10 die bol niet
   toont (6 van punt 8 plus 7001G4139-D, 7001G4146-D, 7001G4148-D en
   7108S0600L-D, reden niet nagekeken). Van de 6 op de bodem zijn er 2
   zichtbaar: 8716522083057 en 8718483100101.
   Poef konijnenvacht QXPKM (8716522088847): sinds 30/12 van bol BE af
   (16:24 nagekeken; Peter haalde de punt uit de Channable-regel).
   **31/12:** alle 80 "-D" hebben hun oude EAN terug in de feed. De foto's
   nog niet: 79 hebben nog het logo en worden door ons aangevuld. De oude
   nummers van de banken 7027GSM9121/9802 zijn weg, dus geen dubbele EAN.
   7003GFBC02 heeft in de feed nog de verkeerde EAN; wij zetten hem recht.
   **1/1:** 95 "-D" erbij (nu 175), weer zonder EAN en met logo; alle 95
   aangevuld, EAN, foto en voorraad gelijk aan 31/12. Op bol.com 09:29: 133 van
   de 175 van ons, alle met de goede prijs. Van de eerste 80: 66 wel, 9 alleen
   andere verkopers, 5 verborgen. Van de 95: 67 wel, 28 verborgen. Van die 28
   zijn 19 display-banners (7171...) en schilderijen (7705/7805); steekproef:
   ook zonder "-D" toont bol die niet (3 van 3 en 12 van 12), dus het ligt
   niet aan het nieuwe nummer. Van de andere 9 is de reden onbekend.
   **Verklaring van Peter (1/1): bewust uitgesloten in de Channable-regels**,
   omdat er te weinig informatie is (CE-keuring) of omdat ze te groot zijn om
   te versturen. Ook alle lampen. Wij bieden ze dus niet aan; bol verbergt ze niet om de
   prijs. Ze staan wel gewoon in onze XML. Niet onderzoeken en geen
   steekproef doen. Bij "404 op bol" dus eerst denken aan zo'n uitsluiting
   als het artikel nooit in een export stond. Welke artikelen precies zijn
   uitgesloten, staat alleen in Channable.
   **Oude EAN vasthouden (LIVE sinds 31/12 14:43, commit fc2c669d, Peters
   ja):** drie kussens kregen op 31/12 een nieuwe EAN: 7003GFBS21
   (8717266386343 → 8717266006531), 7003GGRA05 (8717266433382 →
   8717266009020), 7003GGRH33 (8717266001659 → 8717266009365). Bol BE kende
   de nieuwe op 31/12 10:07 niet (404); ons aanbod stond er mét koopblok
   onder de oude. `EAN_VASTHOUDEN` geeft daarom de oude EAN door, alleen als
   de feed precies de nieuwe geeft en de oude nergens anders staat. Zet
   B-Living de oude terug of sturen ze weer een andere, dan volgen we de
   feed. Logregel `[FEED] Oude EAN vastgehouden: ...`. De EAN-vraag (ook
   7003GFBC02) ligt bij Inkoop van B-Living. **Blijkt de nieuwe toch goed,
   haal dan die regel uit `EAN_VASTHOUDEN`** (live = Peters ja).
10. **Bodemlijst blijft op de bodem (LIVE sinds 31/12 00:50, commit
   b45cc1a7, Peters ja).** Fout: `match_competitor_prices` (09:00) keek alleen
   naar CSV + big_gap + master_tracked. Wat alleen in `no_competitor.json`
   stond, ging elke ochtend op volle prijs de feed in (29 artikelen; o.a.
   440579-D op 30/12 van 227,63 naar 248,29) en zakte daarna ~€0,48 per run.
   Nu: (1) de ochtendtaak zet elk artikel van de lijst rechtstreeks op de
   bodemprijs, ook bij een mislukte controle; (2) wordt het zichtbaar met ONS
   koopblok, dan blijft het op de bodem en op de lijst en wordt het niet
   vastgezet (ook niet door de sync), anders verhoogt optimize het €5 per dag
   tot bol het weer verbergt; (3) alleen een ANDERE verkoper haalt het van de
   lijst, en dan komt het in `master_tracked.json`; (4) optimize slaat de
   lijst over. Drie artikelen staan in de lijst én in `frozen.json` (wij
   winnen daar op volle prijs): bewust ongemoeid. Logregel `[MATCH]
   Bodemlijst: ...`. "Check failed" in de ochtendtaak wordt hierdoor ~30
   hoger; dat is normaal. Getest 21/21 met echte gegevens, andere artikelen
   exact gelijk. Zes artikelen op 31/12 opnieuw op de bodem gezet (run
   52865189544).
   Ochtendtaak 31/12 09:00 goed: 31 op de bodem gehouden, 3 van de lijst
   (andere verkoper), 12 nieuwe koopblokken, 165 bevroren.
   **Verborgen artikelen gaan vanzelf naar de bodem (LIVE sinds 31/12
   14:43, commit fc2c669d, Peters ja).** Bol geeft sinds 19/11 "search
   status 404" in plaats van "no product url"; de code lette alleen op dat
   laatste, dus er kwam niets meer op de lijst.
   - **A, gevolgde artikelen (ochtendtaak):** twee ochtenden 404 → op
     `no_competitor.json`, uit `big_gap`, meteen op de bodemprijs. De vorige
     ochtend komt uit `failed_checks.json` (wordt nu ook geschreven als hij
     leeg is). Logregel `[MATCH] Bodemlijst: n erbij (2 ochtenden verborgen
     bij bol)`.
   - **B, bevroren artikelen (sync 14:15):** twee middagen 404 → op de
     bodemlijst en uit `frozen.json`, alleen als het artikel in de
     B-Living-feed staat (anders is het gewoon uitverkocht). Eerst de lijst
     opslaan, dan pas ontdooien: mislukt het opslaan, dan blijft de vaste
     prijs. Onthouden in `verborgen_vast.json`; **zonder dat bestand op
     GitHub stopt de sync** (valkuil 14). Logregel `[DONE] Verborgen: ...`.
   - De cloud-run zet de hele bodemlijst in één keer op de bodemprijs in
     plaats van €0,50 per run.
   - Waarom twee keer: over 2/11-31/12 duurden 10 reeksen maar één ochtend.
     De vorige keer telt alleen als die 1-3 dagen terug is; dezelfde dag of
     een 403 telt niet. Rem: meer dan 20 tegelijk = niets doen, alleen een
     logregel (dan is er waarschijnlijk iets met bol zelf).
   - Getest samen met het vasthouden van de EAN's: 55/55, andere artikelen
     exact dezelfde prijs, niets onder de bodem.
   - Eerste run 52979158371 (31/12 15:10): groen, drie oude EAN's in de XML,
     hele bodemlijst op de bodemprijs, vaste prijzen gelijk, audit schoon.
     De ochtendtaak en de sync ermee draaien vanaf 1/1; eerste bevroren
     artikelen naar de bodem op 2/1.
   - Eerste ochtendtaak ermee 1/1 09:00 goed: 12 erbij, alle 43 op de bodem,
     niets eronder, drie kussens op bol te koop met ons koopblok.
   - Eerste optimize en sync na de pauze, 1/1: optimize 6 verhoogd
     (+EUR5,74), 31 overgeslagen (onbekend 15), 2 mislukt. Sync 16 nieuw, 2
     kwijt, 167 bevroren. Twee bevroren artikelen verborgen (eerste middag,
     nog niets veranderd): 8717266432767 en de konijnenvacht-poef
     8716522088847. Die poef is door Peter zelf in Channable uitgesloten
     (punt 9); dat hij op 2/1 naar de bodemlijst gaat is dus normaal en
     heeft geen gevolg zolang hij uitgesloten blijft. Zet Peter hem weer
     aan, dan begint hij op de bodemprijs.
   - **Tweede sync 2/1: B werkt.** Poef 8716522088847 (318,01 -> 291,54) en
     vliegengordijn 8717266432767 (84,95 -> 77,89) uit `frozen.json`, op de
     bodemlijst en op de bodemprijs; andere vaste prijzen gelijk, audit
     schoon. 3700837100290 is nu één middag verborgen. Ochtendtaak: 1 erbij
     (8014772136500). Sync 6 nieuw, 0 kwijt; stand 157 bevroren. 5 van de 6
     op 1/1 verhoogde artikelen zijn nog bevroren.
   - **2/1, 14 bevroren los door de export (186 artikelen):** 5 waren om
     14:15 al terug (tegen toonies-woondeco). De andere 9: Cammeraat 4,
     toonies 2, Cactula, Sky Home & Living en Buddy's Place. Bij 8 van de 9
     zijn wij op onze bodem goedkoper (EUR0,69-2,30), maar de ander levert
     rond 6/1 en wij uiterlijk 11/1 (bij Sky was de levertijd niet
     leesbaar). Geen regelwijziging.
   - NL heeft A sinds 31/12 10:00 live, met stappen van €0,50, en bouwt B
     niet (16 van hun 255 bevroren zijn verborgen, nu geen voordeel).

### Samenwerking NL/BE

Beide projecten bouwen dezelfde fixes, maar elk in de eigen repo met de eigen
formules. Overdracht gaat via een instructie-MD in deze map
(`instructie-NL-*.md` / `antwoord-NL-*.md`), nooit door in de andere repo te
werken. Belangrijk: **neem NL-instellingen niet klakkeloos over.** De
markten verschillen (levertijd, beoordeling, aantal verkopers) en dezelfde
regel kan daar tegengesteld uitpakken — zie de €0,02-kwestie hierboven.
