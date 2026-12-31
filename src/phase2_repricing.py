#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import sys
import io
import csv
import re
import json
import math
import time
import base64
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, date, timedelta
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)

from dotenv import load_dotenv

load_dotenv()


# ---------------------------------------------------------------------------
# Statusbestanden lezen: goed gelezen of helemaal stoppen (25/12)
#
# Tot 25/12 gaf elke load_*-functie bij een mislukte lezing stilletjes {} of
# [] terug. De cloud-run controleerde vooraf wel of drie bestanden leesbaar
# waren, maar haalde ze daarna NOG een keer op; een storing daartussen gaf
# "geen bevroren artikelen" (alles op volle prijs) of een leeggehaalde
# master_tracked.json. De taken op de pc hadden helemaal geen controle.
# Aanleiding: GitHub gaf op 24/12 21:25 een 503 op frozen.json.
#
# Nu: bij een korte storing een paar keer opnieuw, en lukt het dan nog niet
# dan stopt het script zonder iets te uploaden. NOOIT terugzetten naar "geef
# maar een lege lijst": leeg en onleesbaar zijn niet hetzelfde. Ook een 404
# is stoppen, want al deze bestanden horen te bestaan.
# ---------------------------------------------------------------------------

STATUS_WACHTTIJDEN = (5, 10, 20)      # seconden tussen de 4 pogingen


def lees_statusbestand(bestand: str, verwerk, repo: str = "peterhoman/bol-repricing-be"):
    """
    Haal een van onze eigen bestanden van GitHub en geef verwerk(response).

    verwerk zet het antwoord om en geeft een ValueError als de inhoud niet
    klopt. Lukt het na alle pogingen niet, dan stopt het hele script met
    exitcode 1 (SystemExit, dus geen "except Exception" slikt het in).
    """
    url = f"https://raw.githubusercontent.com/{repo}/main/{bestand}"
    pogingen = len(STATUS_WACHTTIJDEN) + 1
    reden = "?"
    for poging in range(1, pogingen + 1):
        try:
            r = requests.get(url, timeout=30)
            if r.status_code == 200:
                return verwerk(r)
            reden = f"status {r.status_code}"
        except (requests.exceptions.RequestException, ValueError, ET.ParseError) as e:
            reden = f"{type(e).__name__}: {e}"
        if poging < pogingen:
            wacht = STATUS_WACHTTIJDEN[poging - 1]
            print(f"   {bestand} niet leesbaar ({reden}), poging {poging}/{pogingen}, "
                  f"opnieuw over {wacht}s...")
            time.sleep(wacht)
    print(f"[ABORT] {bestand} na {pogingen} pogingen niet leesbaar ({reden}) - gestopt "
          f"zonder verder iets te uploaden. De vorige feed blijft staan.")
    sys.exit(1)


def lees_status_json(bestand: str, soort, repo: str = "peterhoman/bol-repricing-be"):
    """JSON-statusbestand lezen; soort is het verwachte type (dict of list)."""
    def verwerk(r):
        data = r.json()
        if not isinstance(data, soort):
            raise ValueError(f"onverwachte inhoud ({type(data).__name__})")
        return data
    return lees_statusbestand(bestand, verwerk, repo)


# ---------------------------------------------------------------------------
# Levertijd (toegevoegd 3/9)
#
# Waarom dit hier staat en niet alleen in measure_tolerance.py: sinds 3/9
# gebruikt optimize() in probe_recovery.py de levertijd van de concurrent om
# te beslissen of "net onder de concurrent" veilig is. Gemeten 3/9 (BE) en
# 1-3/9 (NL): dat werkt alleen als WIJ sneller leveren. Tegen een even snelle
# of snellere concurrent kostte het 6 van de 7 keer het koopblok (Sebic levert
# 2 dagen sneller, Boholifestylestore even snel); tegen "1 - 2 weken"
# (Cactula, Bohemian, Izziet) hielden we 22 van de 22.
# ---------------------------------------------------------------------------

_MAANDEN = {
    "januari": 1, "februari": 2, "maart": 3, "april": 4, "mei": 5, "juni": 6,
    "juli": 7, "augustus": 8, "september": 9, "oktober": 10, "november": 11,
    "december": 12,
}
_WEEKDAGEN = {
    "maandag": 0, "dinsdag": 1, "woensdag": 2, "donderdag": 3,
    "vrijdag": 4, "zaterdag": 5, "zondag": 6,
}


def levertijd_naar_dagen(tekst, vandaag=None):
    """
    Zet bol.com's levertijdzin om in een BEREIK (vroegst, laatst) in dagen.

    Een bereik en geen getal, omdat bol.com twee soorten belofte mengt:
    "Uiterlijk 9 september in huis" is een harde bovengrens -> (7, 7), maar
    "1 - 2 weken" is een schatting -> (7, 14). Plat op een getal lijken die
    even snel, en dat is precies het verschil dat het koopblok bepaalt.

    Geeft None als de zin niet te lezen is.
    """
    if not tekst:
        return None
    vandaag = vandaag or date.today()
    t = tekst.lower().strip()

    if "vandaag" in t:
        return (0, 0)
    if "overmorgen" in t:
        return (2, 2)
    if "morgen" in t:
        return (1, 1)

    m = re.search(r"(\d{1,2})\s+(" + "|".join(_MAANDEN) + r")", t)
    if m:
        dag, maand = int(m.group(1)), _MAANDEN[m.group(2)]
        jaar = vandaag.year + (1 if maand < vandaag.month else 0)
        try:
            d = (date(jaar, maand, dag) - vandaag).days
            return (d, d)
        except ValueError:
            return None

    for naam, idx in _WEEKDAGEN.items():
        if naam in t:
            delta = (idx - vandaag.weekday()) % 7 or 7
            return (delta, delta)

    m = re.search(r"(\d+)\s*(?:-|tot)?\s*(\d+)?\s*weken?", t)
    if m:
        laag = int(m.group(1))
        hoog = int(m.group(2)) if m.group(2) else laag
        return (laag * 7, hoog * 7)

    m = re.search(r"(\d+)\s*(?:-|tot)?\s*(\d+)?\s*(?:werk)?dagen", t)
    if m:
        laag = int(m.group(1))
        hoog = int(m.group(2)) if m.group(2) else laag
        return (laag, hoog)

    return None


def vergelijk_levertijd(onze, hun):
    """
    Hoe levert de concurrent ten opzichte van ons?

      'trager'    - zijn vroegste dag valt NA onze laatste: zeker trager
      'later'     - niet vroeger dan wij op de vroegste dag, maar wel later
                    op de laatste ("1 - 2 weken" tegen ons "uiterlijk 9
                    sept"). Gemeten: hier houden we het koopblok (22/22),
                    dus optimize behandelt dit als trager.
      'gelijk'    - zelfde bereik
      'sneller'   - zijn laatste dag valt VOOR onze vroegste
      'onbeslist' - overlappend, maar niet later op de laatste dag
      'onbekend'  - een van beide niet te lezen

    Alleen 'trager' en 'later' zijn een reden om de prijs op te trekken; al
    het andere is de veilige kant: laten staan.
    """
    if onze is None or hun is None:
        return "onbekend"
    if hun[0] > onze[1]:
        return "trager"
    if hun[1] < onze[0]:
        return "sneller"
    if hun == onze:
        return "gelijk"
    if hun[0] >= onze[0] and hun[1] > onze[1]:
        return "later"
    return "onbeslist"


def normalize_ean(raw):
    """
    Maak van een EAN uit Peters export weer 13 kale cijfers.

    Waarom (19/9): het 2-koloms bestand van 17/9 kwam uit Excel met de EAN als
    getal, "3700837155221,00". Geen van de 163 rijen werd herkend (de dag
    telde als een dag zonder export) en alle 163 kwamen als onzin-EAN in
    master_tracked.json terecht, die alleen maar groeit. Hier knippen we een
    staart van ",00" / ".0" weg, plus spaties en aanhalingstekens. Al het
    andere blijft zoals het is - liever een onbekende EAN overslaan dan er een
    verzinnen.
    """
    s = (raw or "").strip().strip('"').strip("'").replace(" ", "")
    m = re.fullmatch(r"(\d{8,14})[.,]0+", s)
    return m.group(1) if m else s


def concurrent_is_trager(onze, hun):
    return vergelijk_levertijd(onze, hun) in ("trager", "later")

class RepricingEngine:
    """Main repricing engine for Bol.com buybox optimization."""

    def __init__(self, csv_path: str):
        self.csv_path = csv_path
        self.products = {}
        self.price_history = {}
        self.bliving_klantprijzen = {}
        self.bliving_titels = {}
        # Raw bytes of the B-Living feed as downloaded by load_bliving_feed().
        # generate_reprice_xml() builds the XML from these instead of
        # downloading the feed a second time (7 Dec, from NL). None when the
        # run is working from the saved copy (bliving_cache.json).
        self.bliving_feed_bytes = None
        # Gezet als de feed WEL binnenkwam maar onbruikbaar was (afgekeurd,
        # leeg, geen geldige XML, of HTTP 4xx = adres weg). De cloud-run
        # uploadt dan nog gewoon (uit de bewaarde kopie) maar eindigt daarna
        # rood, zodat GitHub mailt. Niet bij een tijdelijke storing
        # (verbindingsfout, 5xx, 429): die gaat binnen uren vanzelf over.
        # Waarom (14 Dec): op de kopie wordt de VOORRAAD in onze XML niet
        # ververst -> tot 72 uur oververkoop mogelijk, en zonder dit merkte
        # niemand het. Zie github_action_reprice.py (einde).
        self.feed_probleem = None
        self.load_products()
        self.load_bliving_feed()

    @staticmethod
    def _fresh_headers(url: str) -> dict:
        """
        Headers for a GET. For api.github.com URLs this adds the token (when
        available) and asks for the raw file body, so callers can swap a
        raw.githubusercontent.com URL for a Contents-API URL and still receive
        plain file content - but ALWAYS FRESH instead of CDN-cached.

        Why (18 Aug): the same-day-unfreeze guard broke because
        add_eans_to_csv() read the CSV via the raw URL seconds after
        remove_eans_from_csv() had rewritten it via the API. The raw CDN
        still served the pre-removal version, so the re-add resurrected the
        just-removed winners and the next cloud run unfroze all 18 of them.
        Any read that can race an API write must go through the API.
        """
        if "api.github.com" not in url:
            return {}
        headers = {"Accept": "application/vnd.github.raw"}
        token = os.getenv("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def _get_with_retries(self, url: str, timeout: int = 30, retries: int = 6, backoff: int = 10):
        """
        GET a URL with a few retries on connection failures (timeouts,
        DNS hiccups, etc.) before giving up. Ported from the NL project
        after a couple of confusing "Repricing failed" emails that were
        actually just the B-Living SUPPLIER server briefly timing out, not
        a real problem with the code - retrying a couple of times with a
        short pause turns most of those transient blips into a silent
        success instead of a failed GitHub Actions run.

        Widened 12 Sept from 3 fixed 10s waits (111 seconds of patience,
        measured identically on all four failures of 10-12 Sept) to 6 attempts
        with a doubling wait: 10, 20, 40, 80, 160 seconds. Worst case just
        under 8 minutes, comfortably inside the ~30 minutes between cron
        slots, so a run can never still be retrying when the next one starts.

        Reason: B-Living is unreachable for minutes at a time in the early
        afternoon. Measured over 200 runs: 4 failures, ALL of them between
        13:00 and 15:00 Amsterdam (4 of 48 runs in that window), 0 of the
        152 runs outside it. NL sees this far less because their cron slots
        sit half an hour off ours. A failure itself is harmless - the run
        aborts before generating the XML, so the feed keeps yesterday's
        prices and the next slot catches up - this is about not giving up
        while the server is merely slow.
        """
        # 21 Oct: also retry on 429/5xx. B-Living answered HTTP 503 ("urgent
        # maintenance") for ~2.5 hours; such a response is not an exception,
        # so the old loop returned it immediately and the run stopped without
        # waiting even once. A 5xx is the same kind of outage as a connection
        # failure, just with a different answer. Other status codes (200, but
        # also 404) are returned at once - a 404 is not an outage. Instruction
        # from the NL chat: instructie-BE-retry-op-503.md.
        RETRY_STATUSES = {429, 500, 502, 503, 504}
        last_exception = None
        last_response = None
        wait = backoff
        for attempt in range(1, retries + 1):
            try:
                response = requests.get(url, timeout=timeout, headers=self._fresh_headers(url))
                if response.status_code not in RETRY_STATUSES:
                    return response
                last_response = response
                reden = f"HTTP {response.status_code}"
            except requests.exceptions.RequestException as e:
                last_exception = e
                reden = self._verberg_feedadres(e)   # logs are public; hide the feed address
            if attempt < retries:
                print(f"   Attempt {attempt}/{retries} failed ({reden}), retrying in {wait}s...")
                time.sleep(wait)
                wait *= 2
        if last_response is not None:
            return last_response      # caller sees status != 200 and stops cleanly
        raise last_exception

    def load_products(self):
        """Load products from CSV (330 without buybox) via GitHub."""
        print(f"\n[LOAD] Reading CSV from GitHub...")

        try:
            # Download from GitHub
            response = self._get_with_retries(self.csv_path)
            if response.status_code != 200:
                print(f"   Error: {response.status_code}")
                return False

            # Parse CSV from response - auto-detect the delimiter (Peter
            # sometimes uploads a manual backup CSV built from a spreadsheet
            # export, which typically uses commas, unlike Bol.com's own
            # semicolon-delimited export) so both work without him having to
            # get the exact format right.
            sample = response.text[:2000]
            try:
                delimiter = csv.Sniffer().sniff(sample, delimiters=';,').delimiter
            except csv.Error:
                delimiter = ';'

            lines = response.text.split('\n')
            reader = csv.DictReader(lines, delimiter=delimiter)

            for row in reader:
                try:
                    ean = normalize_ean(row.get('EAN') or row.get('ean') or '')
                    if not ean:
                        continue

                    product_name = (row.get('Productnaam') or row.get('productnaam') or '')[:50]

                    self.products[ean] = {
                        'ean': ean,
                        'name': product_name,
                        'current_price': None,
                        'has_buybox': False,
                        'last_check': None
                    }
                except:
                    pass

            print(f"   Loaded {len(self.products)} products")
            return True
        except Exception as e:
            print(f"   Error: {e}")
            import traceback
            traceback.print_exc()
            return False

    # ------------------------------------------------------------------
    # Feedadres en veiligheidsremmen (14 Dec, voor de feedwissel van
    # 4-1-2027: B-Living krijgt een nieuwe website en een nieuw feedadres).
    #
    # Adres: uit de omgevingsvariabele BLIVING_FEED_URL (.env op de pc,
    # GitHub-geheim in de cloud), zodat het nieuwe adres niet in deze
    # openbare code hoeft. Niet ingesteld -> het huidige vaste adres, met
    # een logregel. Foutmeldingen worden geschoond (_verberg_feedadres),
    # want de Actions-logs en automation_log.json zijn openbaar.
    #
    # Remmen (Peters "ja, toch bouwen", via de centrale chat, 14/12):
    # 1. Ontbrekende, lege, ongeldige of niet-positieve klantprijs ->
    #    artikel overslaan, nooit met 0 rekenen (tot 14/12 werd een
    #    ontbrekende klantprijs 0.0 -> verkoopprijs ~€11,65).
    # 2. Wijkt de feed sterk af van de bewaarde kopie -> feed afkeuren en
    #    de kopie gebruiken (zelfde pad als "B-Living onbereikbaar").
    #    Grenzen gemeten 14/12 over 161 kopieën (21/10-14/12): aantal
    #    5194-5397, tussen twee kopieën nooit meer dan 0,4% minder en
    #    >= 99,1% dezelfde EAN's, en in 8 weken GEEN ENKELE klantprijs
    #    gewijzigd. De grenzen liggen dus ruim boven de normale schommeling
    #    en vangen alleen structurele breuken (andere opbouw, btw erbij,
    #    verkoopprijs i.p.v. inkoop, halve feed).
    # 3. Een lege of afgekeurde feed wordt nooit als kopie bewaard.
    # Gevolg dat Peter kent: verhoogt B-Living ooit écht meer dan 10% van de
    # artikelen met >15%, dan wordt dat ook afgekeurd; na 72 uur (kopie te
    # oud) stopt de run zonder upload. Dan de grens bewust aanpassen.
    # ------------------------------------------------------------------
    BLIVING_FEED_URL_VAST = "https://www.b-living.eu/feeds/product-feed-15003253-bbed70ea1f95308232732fe3b662e36f2fab51359cce3fc9ff7e33cac2ef9b07.xml"
    FEED_VERPLICHTE_VELDEN = ("sku", "ean", "titel", "merk", "klantprijs", "voorraad", "category_path")
    FEED_MIN_AANTAL = 0.85          # nieuw aantal klantprijzen >= 85% van de kopie
    FEED_MIN_OVERLAP = 0.85         # >= 85% van de EAN's uit de kopie moet er nog in staan
    FEED_MAX_VELD_ONTBREEKT = 0.05  # per verplicht veld mag hooguit 5% van de producten het missen
    FEED_PRIJS_SPRONG = 0.15        # klantprijs >15% anders dan in de kopie telt als "sprong"
    FEED_MAX_SPRONGEN = 0.10        # hooguit 10% van de gemeenschappelijke EAN's mag springen
    # Overgenomen van NL (14/12, hun commit be139f81) - vooral voor als er geen kopie is:
    FEED_MIN_ARTIKELEN = 1000       # minder artikelen met een geldige klantprijs -> afkeuren (normaal ~5300)
    FEED_MAX_OVERGESLAGEN = 0.10    # >10% van de producten met EAN zonder geldige klantprijs -> afkeuren
    FEED_MAX_KLANTPRIJS = 100000    # klantprijs daarboven is onzin -> artikel overslaan

    def _feed_url(self) -> str:
        url = (os.getenv("BLIVING_FEED_URL") or "").strip()
        if url:
            return url
        print("   [FEED] BLIVING_FEED_URL niet ingesteld - vaste adres uit de code gebruikt")
        return self.BLIVING_FEED_URL_VAST

    def _verberg_feedadres(self, tekst: str) -> str:
        """Remove the feed address (and its path) from an error text before printing it."""
        from urllib.parse import urlparse
        tekst = str(tekst)
        for url in {self.BLIVING_FEED_URL_VAST, (os.getenv("BLIVING_FEED_URL") or "").strip()}:
            if not url:
                continue
            tekst = tekst.replace(url, "[feedadres]")
            pad = urlparse(url).path
            if pad and pad != "/":
                tekst = tekst.replace(pad, "[feedpad]")
        return tekst

    def _keur_feed(self, root, prijzen: dict, kopie, overgeslagen: int = 0) -> str:
        """Return '' when the freshly parsed feed looks sane, else the reason to reject it."""
        producten = root.findall('product')
        if not producten:
            return "geen <product>-regels"
        if len(prijzen) < self.FEED_MIN_ARTIKELEN:
            return f"maar {len(prijzen)} artikelen met een geldige klantprijs (minimaal {self.FEED_MIN_ARTIKELEN})"
        if overgeslagen > self.FEED_MAX_OVERGESLAGEN * (len(prijzen) + overgeslagen):
            return f"{overgeslagen} van {len(prijzen) + overgeslagen} artikelen zonder geldige klantprijs"
        for veld in self.FEED_VERPLICHTE_VELDEN:
            mist = sum(1 for p in producten if not (p.findtext(veld) or '').strip())
            if mist / len(producten) > self.FEED_MAX_VELD_ONTBREEKT:
                return f"veld '{veld}' ontbreekt of is leeg bij {mist} van {len(producten)} producten"
        if not kopie:
            print("   [FEED] Geen bewaarde kopie om de feed mee te vergelijken - alleen de velden gecontroleerd")
            return ""
        oud = {str(k): float(v) for k, v in kopie.get("klantprijzen", {}).items() if k}
        if not oud:
            return ""
        if len(prijzen) < self.FEED_MIN_AANTAL * len(oud):
            return f"maar {len(prijzen)} klantprijzen, de kopie heeft er {len(oud)}"
        samen = [e for e in oud if e in prijzen]
        if len(samen) < self.FEED_MIN_OVERLAP * len(oud):
            return f"maar {len(samen)} van de {len(oud)} EAN's uit de kopie staan er nog in"
        sprongen = sum(1 for e in samen if oud[e] > 0 and abs(prijzen[e] / oud[e] - 1) > self.FEED_PRIJS_SPRONG)
        if samen and sprongen > self.FEED_MAX_SPRONGEN * len(samen):
            return f"{sprongen} van {len(samen)} klantprijzen wijken meer dan {self.FEED_PRIJS_SPRONG:.0%} af van de kopie"
        return ""

    # ------------------------------------------------------------------
    # Artikelgeheugen: oude EAN en foto bij "-D"-artikelen (30 Dec).
    #
    # Waarom: B-Living zet sinds 24/12 bij steeds meer artikelen "-D" achter
    # het artikelnummer (42 op 29/12, 80 op 30/12), met een leeg EAN-veld en
    # hun logo als foto. Alles koppelt op EAN, dus ons aanbod verdween dan bij
    # bol.com. Vervangt de vaste lijsten van 29/12. artikel_geheugen.json op
    # GitHub onthoudt per artikelnummer de laatst bekende EAN en echte foto:
    #   {"bewaard": <tijd>, "artikelen": {"440013": [ean, foto], ...}}
    # Regels:
    # - Een lege EAN, een EAN die bij meer artikelen tegelijk staat, of een
    #   logo overschrijft nooit iets in het geheugen. Wat wij zelf aanvullen
    #   komt er ook niet in (er wordt geleerd van de feed VOOR het aanvullen).
    # - Alleen aanvullen als het veld leeg is; geeft B-Living zelf iets, dan
    #   gaat dat voor. Het artikelnummer blijft bewust "-D".
    # - Staat het oude nummer zelf nog in de feed, of is de EAN al in gebruik,
    #   dan blijft de "-D" zoals hij is (anders dezelfde EAN dubbel).
    # - Foto alleen terug als het logo op hetzelfde domein staat als de oude
    #   foto: bij de feedwissel van 4-1-2027 verhuizen de foto's en kunnen de
    #   oude links stoppen.
    # - Geheugen onleesbaar = hele run stopt zonder upload (valkuil 14); anders
    #   zouden deze artikelen in een keer hun EAN verliezen.
    # Bijschrijven bij een nieuw nummer of andere EAN meteen, voor alleen
    # foto's hooguit 1x per dag: bij ~180 artikelen wisselt de foto dagelijks.
    # ------------------------------------------------------------------
    GEHEUGEN_FILE = "artikel_geheugen.json"
    GEHEUGEN_FOTO_UREN = 24
    LOGO_VANAF = 10     # elke echte foto hoort bij 1 artikel; 10x dezelfde = een logo

    def _lees_geheugen(self) -> dict:
        def verwerk(r):
            data = r.json()
            if not isinstance(data, dict) or not isinstance(data.get("artikelen"), dict) or not data["artikelen"]:
                raise ValueError("onverwachte inhoud")
            return data
        return lees_statusbestand(self.GEHEUGEN_FILE, verwerk)

    @staticmethod
    def _veld(product, naam: str) -> str:
        return (product.findtext(naam) or '').strip()

    @staticmethod
    def _domein(link: str) -> str:
        return link.split('/')[2].lower() if link.count('/') > 2 else ''

    def _logo_fotos(self, producten) -> set:
        """Photo links in this feed that are a logo/placeholder instead of a real photo."""
        telling = {}
        for p in producten:
            foto = self._veld(p, 'image')
            telling[foto] = telling.get(foto, 0) + 1
        return {f for f, n in telling.items()
                if not f or n >= self.LOGO_VANAF or 'placeholder' in f.lower() or 'placholder' in f.lower()}

    def _leer_artikelen(self, producten, logos: set, artikelen: dict) -> tuple:
        """Learn EAN + photo per sku from the untouched feed. Returns (new memory, changed eans, changed photos)."""
        telling = {}
        for p in producten:
            ean = self._veld(p, 'ean')
            telling[ean] = telling.get(ean, 0) + 1
        nieuw, eans, fotos = dict(artikelen), 0, 0
        for p in producten:
            sku, ean, foto = (self._veld(p, v) for v in ('sku', 'ean', 'image'))
            if not sku:
                continue
            oud_ean, oud_foto = artikelen.get(sku) or ('', '')
            if not (ean.isdigit() and 8 <= len(ean) <= 14 and telling[ean] == 1):
                ean = oud_ean
            if foto in logos:
                foto = oud_foto
            if (ean, foto) != (oud_ean, oud_foto):
                nieuw[sku] = [ean, foto]
                eans += ean != oud_ean
                fotos += foto != oud_foto
        return nieuw, eans, fotos

    def _zet_ean(self, product, ean: str):
        elem = product.find('ean')
        if elem is None:
            elem = ET.Element('ean')
            merk = product.find('merk')     # zelfde plek als bij de andere producten
            product.insert(list(product).index(merk) if merk is not None else len(product), elem)
            elem.tail = "\n      \t"
        elem.text = ean

    # Oude EAN vasthouden (31 Dec, Peters ja; NL doet hetzelfde). B-Living gaf
    # deze drie kussens op 31-12 een andere EAN die bol.com niet kent (404),
    # terwijl ons aanbod onder de oude EAN gewoon te koop stond. Alleen zolang
    # de feed PRECIES de nieuwe EAN geeft; bij elke andere waarde volgen we de
    # feed. Vraag ligt bij Inkoop van B-Living: is de nieuwe toch goed, dan
    # de regel hier weghalen.
    EAN_VASTHOUDEN = {  # artikelnummer: (EAN in de feed, EAN die wij gebruiken)
        "7003GFBS21": ("8717266006531", "8717266386343"),   # Jumbo Dots geel
        "7003GGRA05": ("8717266009020", "8717266433382"),   # Boston groen
        "7003GGRH33": ("8717266009365", "8717266001659"),   # Twisted Brooklyn groen
    }

    def _houd_eans_vast(self, producten) -> list:
        """Give the EAN_VASTHOUDEN articles their old EAN back. Modifies them; returns the skus."""
        aanwezig = {self._veld(p, 'ean') for p in producten}
        gedaan = []
        for p in producten:
            sku = self._veld(p, 'sku')
            nieuw, oud = self.EAN_VASTHOUDEN.get(sku) or ('', '')
            if nieuw and self._veld(p, 'ean') == nieuw and oud not in aanwezig:
                self._zet_ean(p, oud)
                aanwezig.add(oud)
                gedaan.append(sku)
        return gedaan

    def _vul_d_artikelen(self, producten, logos: set, artikelen: dict) -> tuple:
        """Fill the last known EAN/photo into "-D" products. Modifies them; returns (eans, photos, skipped)."""
        skus = {self._veld(p, 'sku') for p in producten}
        aanwezig = {self._veld(p, 'ean') for p in producten}
        eans, fotos, overgeslagen = 0, 0, []
        for p in producten:
            sku = self._veld(p, 'sku')
            if not sku.endswith('-D'):
                continue
            oud = sku[:-2]
            if oud in skus:
                overgeslagen.append(f"{sku} (oude nummer staat ook nog in de feed)")
                continue
            eigen, vorig = artikelen.get(sku) or ('', ''), artikelen.get(oud) or ('', '')
            if not self._veld(p, 'ean'):
                ean = eigen[0] or vorig[0]
                if not ean:
                    overgeslagen.append(f"{sku} (geen oude EAN bekend)")
                elif ean in aanwezig:
                    overgeslagen.append(f"{sku} (EAN {ean} staat al bij een ander artikel)")
                else:
                    self._zet_ean(p, ean)
                    aanwezig.add(ean)
                    eans += 1
            nu, foto, elem = self._veld(p, 'image'), eigen[1] or vorig[1], p.find('image')
            if elem is not None and nu in logos and foto and self._domein(nu) == self._domein(foto):
                elem.text = foto
                fotos += 1
        return eans, fotos, overgeslagen

    def _herstel_dubbele_eans(self, producten, artikelen: dict) -> list:
        """
        Same EAN on two products (30 Dec: 7003GFBC02 kreeg de EAN van 7001BA009): give the
        one that used to have another EAN its own back, if the other one is the known owner.
        """
        per_ean = {}
        for p in producten:
            if self._veld(p, 'ean'):
                per_ean.setdefault(self._veld(p, 'ean'), []).append(p)
        hersteld = []
        for ean, groep in list(per_ean.items()):
            if len(groep) < 2 or not any((artikelen.get(self._veld(p, 'sku')) or ('',))[0] == ean for p in groep):
                continue
            for p in groep:
                eigen = (artikelen.get(self._veld(p, 'sku')) or ('',))[0]
                if eigen and eigen != ean and eigen not in per_ean:
                    self._zet_ean(p, eigen)
                    per_ean[eigen] = [p]
                    hersteld.append(f"{self._veld(p, 'sku')} ({ean} -> {eigen})")
        return hersteld

    def _bewaar_geheugen(self, geheugen: dict, nieuw: dict, eans: int, fotos: int):
        """Store the memory after an approved feed. A failed upload is harmless: the next run learns it again."""
        try:
            oud = datetime.fromisoformat(geheugen["bewaard"])
        except (KeyError, TypeError, ValueError):
            oud = datetime.min
        if not eans and not (fotos and datetime.now() - oud > timedelta(hours=self.GEHEUGEN_FOTO_UREN)):
            return
        ok = self.upload_json_to_github({"bewaard": datetime.now().isoformat(timespec="seconds"),
                                         "artikelen": nieuw}, self.GEHEUGEN_FILE)
        print(f"   [FEED] Artikelgeheugen bijgewerkt ({eans} EAN's, {fotos} foto's): {'ok' if ok else 'MISLUKT'}")

    def load_bliving_feed(self):
        """Download B-Living XML feed and extract klantprijzen + titles."""
        print(f"\n[FEED] Downloading B-Living feed...")

        feed_url = self._feed_url()

        try:
            response = self._get_with_retries(feed_url)
            if response.status_code != 200:
                print(f"   Error: {response.status_code}")
                if 400 <= response.status_code < 500 and response.status_code not in (408, 429):
                    self.feed_probleem = f"feedadres geeft HTTP {response.status_code} (adres weg of verkeerd?)"
                return self._load_bliving_cache(f"HTTP {response.status_code}")

            root = ET.fromstring(response.content)
            feed_bytes = response.content
            producten = root.findall('product')
            geheugen = self._lees_geheugen()
            logos = self._logo_fotos(producten)
            vast = self._houd_eans_vast(producten)  # before learning: the memory keeps the old EAN too
            geleerd = self._leer_artikelen(producten, logos, geheugen["artikelen"])
            hersteld = self._herstel_dubbele_eans(producten, geleerd[0])
            gevuld, fotos, niet = self._vul_d_artikelen(producten, logos, geleerd[0])
            if gevuld or fotos or hersteld or vast:
                # Ook in de XML voor Channable, niet alleen in de prijsberekening.
                feed_bytes = ET.tostring(root, encoding='utf-8', xml_declaration=True)
                print(f"   [FEED] Artikelen met -D aangevuld: {gevuld}x oude EAN, {fotos}x oude foto")
            if vast:
                print(f"   [FEED] Oude EAN vastgehouden: {', '.join(vast)}")
            if hersteld:
                print(f"   [FEED] Dubbele EAN hersteld: {', '.join(hersteld)}")
            if niet:
                print(f"   [FEED] {len(niet)} artikelen met -D niet aangevuld: {', '.join(niet[:15])}")

            prijzen, titels, overgeslagen = {}, {}, 0
            for product in root.findall('product'):
                ean = (product.findtext('ean') or '').strip()
                if not ean:
                    continue    # ~30 B-Living products have no EAN; nothing of ours uses them
                try:
                    klantprijs = float((product.findtext('klantprijs') or '').strip())
                except ValueError:
                    klantprijs = None
                if (klantprijs is None or not math.isfinite(klantprijs)
                        or klantprijs <= 0 or klantprijs > self.FEED_MAX_KLANTPRIJS):
                    overgeslagen += 1   # rem 1: never price an article from 0 / garbage
                    continue
                prijzen[ean] = klantprijs
                titels[ean] = (product.findtext('titel') or '').strip()
            if overgeslagen:
                print(f"   [FEED] {overgeslagen} artikelen overgeslagen: klantprijs ontbreekt of is ongeldig")

            if not prijzen:
                print("   Error: feed bevat geen klantprijzen")
                self.feed_probleem = "feed bevat geen klantprijzen (andere opbouw of veldnamen?)"
                return self._load_bliving_cache("lege feed")

            kopie = self._read_bliving_cache()
            reden = self._keur_feed(root, prijzen, kopie, overgeslagen)
            if reden:
                print(f"   [FEED] Feed AFGEKEURD: {reden}")
                self.feed_probleem = f"feed afgekeurd: {reden}"
                return self._load_bliving_cache(f"feed afgekeurd: {reden}", kopie)

            self.bliving_klantprijzen = prijzen
            self.bliving_titels = titels
            print(f"   Loaded {len(self.bliving_klantprijzen)} klantprijzen from B-Living")
            self.bliving_feed_bytes = feed_bytes
            self._save_bliving_cache(kopie)
            self._bewaar_geheugen(geheugen, *geleerd)
            return True
        except Exception as e:
            print(f"   Error: {self._verberg_feedadres(e)}")
            if isinstance(e, ET.ParseError):
                self.feed_probleem = "feed is geen geldige XML (bijv. een webpagina in plaats van de feed)"
            return self._load_bliving_cache(self._verberg_feedadres(e))

    # ------------------------------------------------------------------
    # Bewaarde kopie van de B-Living-feed (21 Oct, overgenomen van NL:
    # instructie-BE-bewaarde-feed.md).
    #
    # Why: on 21 Oct B-Living was offline for ~2.5 hours (HTTP 503, "urgent
    # maintenance"). Every cloud run and every local task starts by loading
    # the feed, so the whole system stood still (6 failed runs, 6 red mails).
    # While B-Living's site is down their purchase prices cannot change
    # either, so a recent copy is exactly as good as the live feed. The copy
    # lives on GitHub (bliving_cache.json) so the stateless cloud runs can
    # read it too. It is written at most every CACHE_MIN_UREN hours (to spare
    # commits) and used only when younger than CACHE_MAX_UREN hours.
    # The first copy only appears after the first successful load; never
    # fill it by hand - the real purchase prices exist nowhere else.
    # ------------------------------------------------------------------
    BLIVING_CACHE_FILE = "bliving_cache.json"
    CACHE_MIN_UREN = 6
    CACHE_MAX_UREN = 72

    def _bliving_cache_url(self) -> str:
        repo = os.getenv("GITHUB_REPO", "peterhoman/bol-repricing-be")
        return f"https://api.github.com/repos/{repo}/contents/{self.BLIVING_CACHE_FILE}"

    def _read_bliving_cache(self):
        """Read the saved copy via the Contents API (always fresh). None if absent/unreadable."""
        try:
            url = self._bliving_cache_url()
            r = requests.get(url, headers=self._fresh_headers(url), timeout=30)
            if r.status_code != 200:
                return None
            data = json.loads(r.text)
            if not isinstance(data, dict) or "bewaard" not in data or "klantprijzen" not in data:
                return None
            return data
        except Exception as e:
            print(f"   [CACHE] Bewaarde feed niet leesbaar: {e}")
            return None

    def _save_bliving_cache(self, bestaand=None):
        """After a successful (and approved) feed load: store a copy on GitHub, at most every
        CACHE_MIN_UREN hours. Never called for an empty or rejected feed (rem 3, 14 Dec)."""
        try:
            if bestaand is None:
                bestaand = self._read_bliving_cache()
            if bestaand:
                leeftijd = datetime.now() - datetime.fromisoformat(bestaand["bewaard"])
                if leeftijd < timedelta(hours=self.CACHE_MIN_UREN):
                    return False
            data = {
                "bewaard": datetime.now().isoformat(timespec="seconds"),
                "aantal": len(self.bliving_klantprijzen),
                "klantprijzen": self.bliving_klantprijzen,
                "titels": self.bliving_titels,
            }
            ok = self.upload_json_to_github(data, self.BLIVING_CACHE_FILE)
            print(f"   [CACHE] Kopie van de feed bewaard op GitHub ({data['aantal']} klantprijzen): {'ok' if ok else 'MISLUKT'}")
            return ok
        except Exception as e:
            print(f"   [CACHE] Bewaren van de feed mislukt: {e}")
            return False

    def _load_bliving_cache(self, reden: str, data=None) -> bool:
        """Feed unavailable or rejected: fall back to the saved copy if it is younger than CACHE_MAX_UREN hours."""
        # Never build the XML from feed bytes that were not approved (from NL, 14/12).
        self.bliving_feed_bytes = None
        if data is None:
            data = self._read_bliving_cache()
        if not data:
            print(f"   [FEED] B-Living onbereikbaar ({reden}) - geen bewaarde feed, stoppen")
            return False
        try:
            bewaard = datetime.fromisoformat(data["bewaard"])
        except Exception:
            print(f"   [FEED] B-Living onbereikbaar ({reden}) - bewaarde feed heeft geen leesbare datum, stoppen")
            return False
        uren = (datetime.now() - bewaard).total_seconds() / 3600
        if uren > self.CACHE_MAX_UREN:
            print(f"   [FEED] B-Living onbereikbaar ({reden}) - bewaarde feed van {bewaard:%d-%m %H:%M} is te oud ({uren:.0f} uur), stoppen")
            return False
        self.bliving_klantprijzen = {str(k): float(v) for k, v in data["klantprijzen"].items()}
        self.bliving_titels = {str(k): str(v) for k, v in data.get("titels", {}).items()}
        print(f"   [FEED] B-Living onbereikbaar ({reden}) - bewaarde feed van {bewaard:%d-%m %H:%M} gebruikt ({uren:.0f} uur oud, {len(self.bliving_klantprijzen)} klantprijzen)")
        return True

    def is_excluded_from_big_steps(self, ean: str) -> bool:
        """
        2Lif and Sun Arts vliegengordijnen never get the aggressive big-step
        reduction, even when the price gap to a competitor is large. Peter's
        purchase cost on these specific items is too high to ever compete on
        price against the dropshipping competitor that targets them - jumping
        toward the price floor in big steps would just burn margin for
        nothing, since the buybox was never winnable there in the first place.
        """
        titel = self.bliving_titels.get(ean, '')
        return 'vliegengordijn' in titel.lower()

    def calculate_normal_price(self, klantprijs: float) -> float:
        """Calculate normal price using Channable formula for this account."""
        if klantprijs < 10:
            # (klantprijs + 1) × 2.4 + 9.25   (Channable-regel sinds 6/10/2026; tot dan × 2.6 + 8.5)
            return round(((klantprijs + 1) * 2.4) + 9.25, 2)
        else:
            # klantprijs × 2.4 + 9.25   (Channable-regel sinds 6/10/2026; tot dan × 2.6 + 8.5)
            return round((klantprijs * 2.4) + 9.25, 2)

    def calculate_minimum_price(self, klantprijs: float) -> float:
        """Calculate minimum price: (klantprijs +1 onder EUR10) × 2.2 + 8.5 (6-10/10/2026 kort + 9.25; Peter zette hem op 10/10 terug).

        Higher multiplier than the NL account (1.9): cross-border shipping to
        Belgium costs more and BE customers return more often.

        The <10 branch MUST mirror the normal-price formula's +1 rule -
        without it the floor dives way too deep for cheap articles (found 23
        July: EAN 3700837161345, klantprijs 4.07, sold at EUR17.05 while the
        intended floor was EUR19.65). Multiplier 2.2 confirmed by Peter on
        23 July (supersedes the 2.1 from the original 19 July setup brief).
        """
        if klantprijs < 10:
            return round(((klantprijs + 1) * 2.2) + 8.5, 2)
        return round((klantprijs * 2.2) + 8.5, 2)

    def calculate_klantprijs_for_target_price(self, target_price: float) -> float:
        """
        Calculate the klantprijs needed to make Channable produce target_price
        as the selling price.

        Channable uses:
          if klantprijs < 10: price = (klantprijs + 1) * 2.4 + 9.25
          else: price = klantprijs * 2.4 + 9.25

        We solve for klantprijs directly from the DESIRED target_price
        (not from a "reduction relative to the original price" - that was
        a bug, since it ignored all previous iterations and always reset
        back to "original price - 0.50").

        Rounds the klantprijs UP to the cent, never down (fix 27 July, found
        by the NL project). klantprijs is published with 2 decimals, and
        Channable multiplies it by 2.4 - so rounding the klantprijs DOWN by
        up to half a cent lowered the resulting selling price by up to 1.3
        cents. When the caller was clamping to the minimum price, that landed
        the article ONE CENT BELOW the floor - on 28.5% of the catalogue, and
        it repeated every run because each run redid the same arithmetic
        (85 articles were live one cent under on 27 July). Rounding up
        guarantees the selling price is never below the requested target.
        The cost is at most ~1.3 cents extra when undercutting a competitor,
        which is harmless - erring upward is always the safe direction here.
        """
        import math

        def _ceil_cent(value: float) -> float:
            return math.ceil(round(max(value, 0) * 100, 6)) / 100

        # Try the >= 10 branch first (most products fall here)
        candidate = (target_price - 9.25) / 2.4
        if candidate >= 10:
            return _ceil_cent(candidate)

        # Otherwise use the < 10 branch
        candidate_low = ((target_price - 9.25) / 2.4) - 1
        return _ceil_cent(candidate_low)

    def generate_reprice_xml(self, output_path: str, adjustments: dict) -> bool:
        """
        Generate XML for Channable import.

        Adjustments dict contains EAN -> NEW_KLANTPRIJS
        Channable will recalculate selling price using its formula

        7 Dec (from NL, commit 8681915a there; Peters ja in de BE-chat): this
        used to download the B-Living feed a SECOND time, without retries and
        without the saved-copy fallback. When B-Living hiccuped between the
        two downloads (or was down and the run worked from bliving_cache.json)
        no XML came out and the run failed. Now:
        - feed loaded normally -> build from the bytes load_bliving_feed()
          already has (byte-for-byte the same result as before);
        - run on the saved copy -> base is the previous repricing_current.xml
          (Contents API, always fresh), with every non-adjusted article reset
          to its ORIGINAL klantprijs from the copy. Otherwise an old price
          reduction would stay in the feed. Products without an EAN (~30 in
          B-Living's feed) are left untouched: the copy is keyed by EAN, so
          they would all get the same price.
        Returns False if no base is available; callers must then NOT upload.
        """
        print(f"\n[XML] Generating repricing XML...")

        try:
            if self.bliving_feed_bytes:
                root = ET.fromstring(self.bliving_feed_bytes)
            else:
                repo = os.getenv("GITHUB_REPO", "peterhoman/bol-repricing-be")
                url = f"https://api.github.com/repos/{repo}/contents/repricing_current.xml"
                r = requests.get(url, headers=self._fresh_headers(url), timeout=60)
                if r.status_code != 200:
                    print(f"   [XML] B-Living onbereikbaar en vorige repricing_current.xml niet leesbaar (HTTP {r.status_code}) - geen XML")
                    return False
                root = ET.fromstring(r.content)
                teruggezet = 0
                niet_in_kopie = 0
                for product in root.findall('product'):
                    ean = (product.findtext('ean', '') or '').strip()
                    if not ean or ean in adjustments:
                        continue
                    if ean in self.bliving_klantprijzen:
                        klantprijs_elem = product.find('klantprijs')
                        if klantprijs_elem is not None:
                            klantprijs_elem.text = f"{self.bliving_klantprijzen[ean]:.2f}"
                            teruggezet += 1
                    else:
                        niet_in_kopie += 1
                print(f"   [XML] B-Living onbereikbaar: opgebouwd uit vorige repricing_current.xml + bewaarde klantprijzen ({teruggezet} teruggezet naar origineel, {niet_in_kopie} niet in de bewaarde kopie)")

            # Modify klantprijs for adjusted articles
            for product in root.findall('product'):
                ean = product.findtext('ean', '').strip()

                if ean in adjustments:
                    # adjustments[ean] is NEW KLANTPRIJS
                    klantprijs_elem = product.find('klantprijs')
                    if klantprijs_elem is not None:
                        klantprijs_elem.text = f"{adjustments[ean]:.2f}"

            # Write XML
            tree = ET.ElementTree(root)
            tree.write(output_path, encoding='utf-8', xml_declaration=True)

            print(f"   Generated: {output_path}")
            print(f"   Articles adjusted: {len(adjustments)}")
            return True
        except Exception as e:
            print(f"   Error: {e}")
            import traceback
            traceback.print_exc()
            return False

    def upload_to_github(self, file_path: str, github_filename: str = "repricing_current.xml") -> bool:
        """
        Upload file to GitHub repo via Contents API using a Personal Access Token.
        Always overwrites the SAME filename, so the Channable import URL never changes.
        """
        print(f"\n[GITHUB] Uploading {github_filename}...")

        github_token = os.getenv("GITHUB_TOKEN")
        github_repo = os.getenv("GITHUB_REPO")

        if not github_token or not github_repo:
            print("   Error: GITHUB_TOKEN or GITHUB_REPO not set in .env")
            return False

        api_url = f"https://api.github.com/repos/{github_repo}/contents/{github_filename}"
        headers = {
            "Authorization": f"Bearer {github_token}",
            "Accept": "application/vnd.github+json"
        }

        try:
            with open(file_path, 'rb') as f:
                content_b64 = base64.b64encode(f.read()).decode('utf-8')

            # Get existing file's SHA (required by GitHub API to update a file)
            sha = None
            get_response = requests.get(api_url, headers=headers, timeout=15)
            if get_response.status_code == 200:
                sha = get_response.json().get('sha')

            payload = {
                "message": f"Update repricing feed {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                "content": content_b64
            }
            if sha:
                payload["sha"] = sha

            put_response = requests.put(api_url, headers=headers, json=payload, timeout=30)

            if put_response.status_code in (200, 201):
                print(f"   Uploaded successfully!")
                return True
            else:
                print(f"   Error {put_response.status_code}: {put_response.text[:300]}")
                return False
        except Exception as e:
            print(f"   Error: {e}")
            return False

    def upload_json_to_github(self, data: dict, github_filename: str) -> bool:
        """Upload a small JSON state file to GitHub (used to remember progress between runs)."""
        content_b64 = base64.b64encode(json.dumps(data, indent=2).encode('utf-8')).decode('utf-8')

        github_token = os.getenv("GITHUB_TOKEN")
        github_repo = os.getenv("GITHUB_REPO")
        if not github_token or not github_repo:
            print("   Error: GITHUB_TOKEN or GITHUB_REPO not set in .env")
            return False

        api_url = f"https://api.github.com/repos/{github_repo}/contents/{github_filename}"
        headers = {
            "Authorization": f"Bearer {github_token}",
            "Accept": "application/vnd.github+json"
        }

        try:
            sha = None
            get_response = requests.get(api_url, headers=headers, timeout=15)
            if get_response.status_code == 200:
                sha = get_response.json().get('sha')

            payload = {
                "message": f"Update {github_filename} {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                "content": content_b64
            }
            if sha:
                payload["sha"] = sha

            put_response = requests.put(api_url, headers=headers, json=payload, timeout=30)
            return put_response.status_code in (200, 201)
        except Exception as e:
            print(f"   Error uploading {github_filename}: {e}")
            return False

    def load_last_published_klantprijzen(self) -> dict:
        """
        Fetch the currently-published repricing_current.xml from GitHub and
        extract the klantprijs that was last used per EAN. This lets a fresh,
        stateless run (e.g. a GitHub Actions run with no memory of previous
        runs) continue reducing prices from where the last run left off.
        """
        def verwerk(r):
            result = {}
            for product in ET.fromstring(r.content).findall('product'):
                ean = product.findtext('ean', '').strip()
                kp_text = product.findtext('klantprijs', '').strip()
                if ean and kp_text:
                    try:
                        result[ean] = float(kp_text)
                    except ValueError:
                        pass
            if not result:
                raise ValueError("geen enkele klantprijs in de vorige feed")
            return result
        return lees_statusbestand("repricing_current.xml", verwerk)

    def load_big_gap(self) -> dict:
        """
        Fetch big_gap.json from GitHub: {ean: remaining_big_steps}.

        EANs in here are far more expensive than the current buybox winner
        (>= EUR10 detected during a periodic local check). While present in
        this file, they are exempt from the daily reset - they keep
        continuing from their last published price, day after day, instead
        of snapping back to the fresh normal price every morning (which
        would erase all progress before ever reaching the competitor).
        remaining_big_steps > 0 -> take EUR10 steps; == 0 -> fine EUR0.50
        steps, but still exempt from the daily reset until a local check
        removes the EAN (because it won the buybox, or the gap has closed).
        """
        return lees_status_json("big_gap.json", dict)

    def load_no_competitor(self) -> set:
        """
        Fetch no_competitor.json from GitHub: EANs whose live buybox check
        structurally fails with "no product url in search results", or (since
        31 Dec) with "search status 404" in two morning runs in a row.

        That error does NOT mean the article is delisted - it means bol.com's
        search returns no product page at all because there is no active
        seller: we're the only seller and our own offer is "Niet te koop"
        (too expensive). So there is no competitor price to match and no
        gap to measure, which is why these EANs never qualify for frozen.json
        (no win to confirm) or big_gap.json (no measurable gap).

        Without an exemption they'd snap back to the fresh full klantprijs on
        every new day and only crawl down EUR0.50 per run - so each morning
        the price jumps back up to (near) full, which is exactly what keeps
        re-triggering bol.com's "te duur / Niet te koop" state. Being in this
        list makes them exempt from the daily reset (same principle as
        big_gap.json), so they keep descending toward the price floor day
        after day until they're cheap enough to become sellable again.

        An EAN leaves this list automatically as soon as a live check finds
        ANOTHER seller - see match_competitor_prices(). If only our own offer
        became sellable again it stays on the list, on the floor (31 Dec):
        freezing it would let optimize raise it EUR5 a day until bol.com
        hides it again.
        """
        return set(lees_status_json("no_competitor.json", list))

    VERBORGEN_FOUT = "search status 404"
    VERBORGEN_MAX = 20
    VERBORGEN_DAGEN = 3

    def _vorige_verborgen(self, bestand: str = "failed_checks.json") -> set:
        """
        EANs that bol.com hid in the previous run: failed_checks.json for the
        morning run, verborgen_vast.json (frozen articles) for the sync.
        Empty if that run was today (a second run is not a second day) or
        more than VERBORGEN_DAGEN days ago (pc was off).
        """
        vorige = lees_status_json(bestand, dict)
        try:
            dagen = (datetime.now().date() - datetime.fromisoformat(vorige["date"]).date()).days
        except (KeyError, TypeError, ValueError):
            return set()
        if not 1 <= dagen <= self.VERBORGEN_DAGEN:
            return set()
        return {ean for ean, fout in (vorige.get("failed") or {}).items() if fout == self.VERBORGEN_FOUT}

    def _bodem_klantprijs(self, ean: str) -> float:
        """Klantprijs that makes Channable publish this EAN at its current floor price."""
        return self.calculate_klantprijs_for_target_price(
            self.calculate_minimum_price(self.bliving_klantprijzen[ean]))

    def clamp_frozen_to_floor(self, frozen: dict) -> list:
        """
        Lift any frozen (buybox-won) EAN whose held price has dropped below
        the CURRENT minimum price back up to that floor. Modifies `frozen`
        in place and returns a list of (ean, old_price, new_price) tuples.

        Why this exists (found 27 July): a frozen EAN is held at its winning
        klantprijs indefinitely - never reduced, never reset, and (until now)
        never re-checked against the floor. Every other code path recomputes
        the floor from the FRESH B-Living klantprijs each run and clamps to
        it, so a supplier price increase self-corrects there within one run.
        Frozen EANs had no such clamp: if B-Living raises the purchase price
        of an article we froze last week, we keep selling at the old price,
        potentially for months, below Peter's margin floor - silently, since
        nothing recomputes it. (Checked live on 27 July: no frozen EAN was
        below its floor at that moment, so this is a guard against a real
        gap, not a repair of known damage.)

        Deliberately one-directional: only ever lifts UP to the floor, never
        down. A frozen article priced comfortably above its floor is a
        winner earning margin - leave it exactly where it is.
        """
        lifted = []
        for ean, held_kp in list(frozen.items()):
            if ean not in self.bliving_klantprijzen:
                continue
            floor = self.calculate_minimum_price(self.bliving_klantprijzen[ean])
            held_price = self.calculate_normal_price(held_kp)
            # 0.005 tolerance, not 0.01: since calculate_klantprijs_for_target_price
            # rounds UP, a correctly-clamped price is never below the floor, so a
            # full cent under is a real violation that must be caught (a 0.01
            # tolerance silently swallowed exactly that case until 27 July).
            if held_price < floor - 0.005:
                new_kp = self.calculate_klantprijs_for_target_price(floor)
                frozen[ean] = new_kp
                lifted.append((ean, round(held_price, 2), round(floor, 2)))
        if lifted:
            print(f"\n[FLOOR] Lifted {len(lifted)} frozen EAN(s) back up to the current "
                  f"minimum price (B-Living purchase price went up since they were frozen):")
            for ean, old_p, new_p in lifted:
                print(f"   {ean}: EUR{old_p:.2f} -> EUR{new_p:.2f}")
        return lifted

    def clamp_frozen_to_normal_price(self, frozen: dict) -> list:
        """
        Mirror image of clamp_frozen_to_floor: lower any frozen EAN whose held
        price has risen ABOVE that article's own current full price. Modifies
        `frozen` in place and returns a list of (ean, old_price, new_price).

        Why (built 29 July, ported from the NL project which measured it live):
        a frozen EAN keeps its winning klantprijs forever and is never
        re-evaluated. If B-Living LOWERS the purchase price afterwards, that
        held price becomes more expensive than what we'd ask for the very same
        article if it came in fresh today. That is not extra margin - it's a
        leftover of an old cost price, and it invites losing the buybox and
        starting the whole freeze/unfreeze cycle over again. NL found 10 of
        155 frozen articles like this, averaging EUR2.66 too expensive, and
        those articles flipped buybox status 3x more often than the rest.

        Measured in BE on 29 July: 0 of 88 frozen articles, and 0 across all
        25 historical frozen.json snapshots. BE freezes at the COMPETITOR's
        price, which is virtually always below our own full price, so this
        needs a supplier price drop to trigger at all. Kept as a guard - the
        same reason clamp_frozen_to_floor exists despite also measuring 0.

        Sets the fresh klantprijs DIRECTLY rather than going through
        calculate_klantprijs_for_target_price(full_price): the fresh
        klantprijs is by definition the value that produces the full price,
        so this is exact and idempotent. Routing it through the inverse
        function would round a cent UP (correctly, see that function), leaving
        the article a cent above its full price again - and it would then
        "correct" itself every single run, forever.
        """
        lowered = []
        for ean, held_kp in list(frozen.items()):
            fresh_kp = self.bliving_klantprijzen.get(ean)
            if fresh_kp is None:
                continue
            normal_price = self.calculate_normal_price(fresh_kp)
            held_price = self.calculate_normal_price(held_kp)
            # 0.005 margin, same reasoning as the floor clamp: a full cent
            # would let exactly-one-cent-too-expensive slip through unseen.
            if held_price > normal_price + 0.005:
                frozen[ean] = fresh_kp
                lowered.append((ean, round(held_price, 2), round(normal_price, 2)))
        if lowered:
            print(f"\n[NORMAL] Lowered {len(lowered)} frozen EAN(s) back to their own full "
                  f"price (B-Living purchase price dropped since they were frozen):")
            for ean, old_p, new_p in lowered:
                print(f"   {ean}: EUR{old_p:.2f} -> EUR{new_p:.2f}")
        return lowered

    def load_state(self) -> dict:
        """Fetch state.json from GitHub (tracks the date of the last repricing run)."""
        return lees_status_json("state.json", dict)

    def load_master_tracked(self) -> list:
        """
        Fetch master_tracked.json from GitHub: every EAN that has EVER
        appeared in a daily "no buybox" CSV, ever-growing, never shrinking
        on its own.

        Why this exists: Peter's daily CSV export is Bol.com's own
        buybox-status snapshot at ONE moment. Buybox can flip back and
        forth during the day (seen live: a EUR0.95 gap flipping status
        multiple times across consecutive days). Previously, an EAN that
        was actively being reduced yesterday but simply happened to be
        absent from TODAY's fresh CSV (because it looked "won" at that one
        export moment) would silently fall out of `adjustments` entirely -
        no longer frozen (never confirmed as a real win), no longer in
        today's CSV, no longer in big_gap - and revert straight back to the
        full undiscounted price with zero tracking, undoing all progress.
        (Found and confirmed live for EAN 8716522107326 on 19 July - it was
        in the CSV on 18 July, absent on 19 July despite still lacking the
        buybox with only a EUR0.95 gap.)

        Fix: once an EAN is EVER seen in any day's CSV, it stays in this
        master list and keeps being actively reduced regardless of whether
        later daily CSVs include it - UNTIL a local buybox check actually
        CONFIRMS a win (moves it to frozen.json, which is the only proper
        way an EAN should leave active tracking).
        """
        return lees_status_json("master_tracked.json", list)

    def audit_tracking_consistency(self, adjustments: dict, frozen: dict, big_gap: dict,
                                    master_tracked: set, no_competitor: set = frozenset()) -> list:
        """
        Automatic daily/every-run consistency audit (Peter's request, 19 July,
        after having to manually discover a silent-tracking-loss bug himself -
        this exists so that class of bug gets caught by the tool itself from
        now on, not by him noticing a stuck price).

        Takes the values already computed this run (rather than re-fetching
        frozen/big_gap/master_tracked/adjustments fresh from GitHub) - partly
        for efficiency, but mainly because raw.githubusercontent.com has a
        few minutes of CDN lag after an upload, which caused confusing
        false-stale-reads during testing earlier this project. Using the
        in-memory values this run already computed avoids that entirely.

        Checks:
          1. No EAN should be in BOTH frozen.json and big_gap.json at once
             (they're meant to be mutually exclusive states).
          2. No EAN should currently have a REDUCED (non-full) klantprijs
             while being absent from every tracking list
             (master_tracked/frozen/big_gap) - that exact pattern is what a
             silent tracking-loss bug looks like (the bug that hit EAN
             8716522107326 on 19 July).
          3. No EAN may be published BELOW the current minimum price
             (added 27 July, see the check itself for why).

        Returns a list of human-readable issue strings (empty if all clear).
        Also uploads the report to audit_report.json on GitHub so Peter or a
        future session can see the history of what was found each run.
        """
        issues = []

        overlap = set(frozen.keys()) & set(big_gap.keys())
        if overlap:
            issues.append(f"CONFLICT: {len(overlap)} EAN(s) in BOTH frozen.json and "
                           f"big_gap.json: {sorted(overlap)}")

        all_tracked = master_tracked | set(frozen.keys()) | set(big_gap.keys()) | no_competitor
        untracked_reductions = []
        for ean, kp in adjustments.items():
            if ean not in self.bliving_klantprijzen:
                continue
            fresh_kp = self.bliving_klantprijzen[ean]
            if kp < fresh_kp - 0.01 and ean not in all_tracked:
                untracked_reductions.append(ean)
        if untracked_reductions:
            issues.append(f"UNTRACKED REDUCTION: {len(untracked_reductions)} EAN(s) have a "
                           f"reduced price but aren't in master_tracked/frozen/big_gap - "
                           f"this is the exact silent-tracking-loss pattern found on 19 July: "
                           f"{sorted(untracked_reductions)}")

        # Check 3 (27 July): nothing may be published below the CURRENT floor.
        # Every reduction path clamps to the floor itself, but two paths
        # republish a previously-stored price without recomputing it (frozen
        # winners, and the last-published price held after a failed check).
        # If B-Living raises a purchase price, that stored value can end up
        # under the new floor. clamp_frozen_to_floor() actively fixes the
        # frozen case; this check is the safety net that catches ANY path,
        # including ones added later, and leaves a trace in audit_report.json.
        below_floor = []
        for ean, kp in adjustments.items():
            if ean not in self.bliving_klantprijzen:
                continue
            floor = self.calculate_minimum_price(self.bliving_klantprijzen[ean])
            price = self.calculate_normal_price(kp)
            if price < floor - 0.005:
                below_floor.append(f"{ean} (EUR{price:.2f} < floor EUR{floor:.2f})")
        if below_floor:
            issues.append(f"BELOW FLOOR: {len(below_floor)} EAN(s) are published under the "
                           f"current minimum price - Peter's hard rule is never to sell below "
                           f"it, so these need lifting: {sorted(below_floor)}")

        from datetime import datetime as _dt
        report = {
            "checked_at": _dt.now().isoformat(),
            "issues_found": len(issues),
            "issues": issues,
        }
        self.upload_json_to_github(report, "audit_report.json")

        if issues:
            print(f"\n[AUDIT] {len(issues)} issue(s) found:")
            for issue in issues:
                print(f"   - {issue}")
        else:
            print(f"\n[AUDIT] No consistency issues found")

        return issues

    def remove_eans_from_csv(self, eans) -> bool:
        """
        Remove newly-frozen (buybox-won) EANs from bolcom_productinformatie.csv
        on GitHub.

        Why: the cloud run's auto-unfreeze treats "frozen EAN present in the
        no-buybox CSV" as proof the buybox was lost again. That signal is only
        valid when the CSV is FRESHER than the freeze - but same-day freezes
        (match_prices/sync_buybox run AFTER the morning CSV export) leave the
        EAN in a CSV that predates the win. On 20 July this wiped all 89
        day-one winners 14 seconds after they were frozen. Removing the EAN
        from the CSV at freeze time keeps the overlap signal truthful.
        """
        if not eans:
            return True
        eans = set(eans)

        github_token = os.getenv("GITHUB_TOKEN")
        github_repo = os.getenv("GITHUB_REPO")
        if not github_token or not github_repo:
            print("   Error: GITHUB_TOKEN or GITHUB_REPO not set in .env")
            return False

        api_url = f"https://api.github.com/repos/{github_repo}/contents/bolcom_productinformatie.csv"
        headers = {
            "Authorization": f"Bearer {github_token}",
            "Accept": "application/vnd.github+json"
        }

        try:
            # _get_with_retries adds the API-raw headers when csv_path is a
            # Contents-API URL (fix 18/8) - fresh content, never the stale CDN.
            raw = self._get_with_retries(self.csv_path).text
            lines = raw.rstrip("\n").split("\n")

            header_cols = next(csv.reader([lines[0]], delimiter=';'))
            try:
                ean_idx = [c.strip().strip('"').upper() for c in header_cols].index("EAN")
            except ValueError:
                print("   [WARN] No EAN column found in CSV header - not removing anything")
                return False

            kept = [lines[0]]
            removed = 0
            for line in lines[1:]:
                try:
                    row = next(csv.reader([line], delimiter=';'))
                except StopIteration:
                    kept.append(line)
                    continue
                if len(row) > ean_idx and normalize_ean(row[ean_idx]) in eans:
                    removed += 1
                else:
                    kept.append(line)

            if not removed:
                return True

            content_b64 = base64.b64encode("\n".join(kept).encode("utf-8")).decode("utf-8")
            sha = None
            get_r = requests.get(api_url, headers=headers, timeout=15)
            if get_r.status_code == 200:
                sha = get_r.json().get("sha")
            payload = {
                "message": f"Remove {removed} newly-frozen EAN(s) from CSV (buybox won - prevents same-day auto-unfreeze)",
                "content": content_b64
            }
            if sha:
                payload["sha"] = sha
            r = requests.put(api_url, headers=headers, json=payload, timeout=30)
            ok = r.status_code in (200, 201)
            print(f"   Removed {removed} frozen EAN(s) from CSV on GitHub: {'ok' if ok else r.status_code}")
            return ok
        except Exception as e:
            print(f"   Error removing EANs from CSV: {e}")
            return False

    def load_frozen_eans(self) -> dict:
        """
        Fetch frozen.json from GitHub: {ean: klantprijs} for EANs that have
        been confirmed (via a manual/local buybox check, since the automated
        cloud job can't check live buybox status - bol.com blocks datacenter
        IPs) to have already won the buybox. These are held at their current
        klantprijs indefinitely - never reduced further, never bumped back up
        (bumping up could immediately lose the buybox again).
        """
        return lees_status_json("frozen.json", dict)

    def check_buybox(self, ean: str, session: requests.Session, seller_name: str = "Dreamhouse&Garden") -> dict:
        """
        Check the LIVE buybox status for one EAN by reading Bol.com's own
        public product page (no API key needed - just the structured
        schema.org JSON-LD data that's on every product page for SEO).

        1. Search bol.com for the EAN to find the product page URL.
        2. Fetch that product page and parse its JSON-LD blocks.
        3. Find the variant matching this EAN (gtin13) and read its
           offers.seller.name - that's whoever currently "wins" the buybox.

        Returns: {'found': bool, 'has_buybox': bool, 'price': float, 'seller': str}
        or {'found': False, 'error': '...'} if anything didn't resolve.
        """
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

        try:
            search_r = session.get(f"https://www.bol.com/be/nl/s/?searchtext={ean}", headers=headers, timeout=15)
            if search_r.status_code != 200:
                return {"found": False, "error": f"search status {search_r.status_code}"}

            urls = re.findall(r'"(/be/nl/p/[^"]+)"', search_r.text)
            if not urls:
                return {"found": False, "error": "no product url in search results"}
            product_url = "https://www.bol.com" + urls[0]

            product_r = session.get(product_url, headers=headers, timeout=15)
            if product_r.status_code != 200:
                return {"found": False, "error": f"product page status {product_r.status_code}"}

            blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', product_r.text, re.DOTALL)
            for block in blocks:
                try:
                    data = json.loads(block)
                except Exception:
                    continue
                candidates = data.get("hasVariant", [data]) if isinstance(data, dict) else []
                for c in candidates:
                    if c.get("gtin13") == ean:
                        offers = c.get("offers", {})
                        seller = offers.get("seller", {}).get("name", "")
                        return {
                            "found": True,
                            "price": offers.get("price"),
                            "seller": seller,
                            "has_buybox": seller.lower() == seller_name.lower(),
                        }
            return {"found": False, "error": "ean not found in JSON-LD"}
        except Exception as e:
            return {"found": False, "error": str(e)}

    def check_all_offers(self, ean: str, session, seller_name: str = "Dreamhouse&Garden") -> dict:
        """
        Read EVERY seller's price for one EAN from bol.com's price-overview
        page, including the ones sitting behind us while WE hold the buybox.

        Why this exists (1 Sept): check_buybox() reads the product page, which
        only ever shows the winning offer - our own, when we are winning. That
        blind spot is what made margin recovery a guessing game: probes jumped
        to the full price and either survived or did not, with no way to tell
        how much headroom there actually was. Peter pointed out the "Bij N
        partners verkrijgbaar" link; it leads to /be/nl/prijsoverzicht/<slug>/
        <id>/ which lists all sellers AND is plain server-rendered HTML, so
        no browser is needed after all.

        Each offer block carries a screen-reader sentence with the exact
        amount ("De prijs van dit product is 174 euro en 95 cent. Verkocht
        door Izziet."), which is far more stable to parse than the visual
        price markup.

        Returns {'found': bool, 'offers': [{'seller','price'}, ...],
                 'ours': float|None, 'best_other': float|None,
                 'best_other_seller': str|None}
        """
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        try:
            search = session.get(f"https://www.bol.com/be/nl/s/?searchtext={ean}",
                                 headers=headers, timeout=15)
            if search.status_code != 200:
                return {"found": False, "error": f"search status {search.status_code}"}
            urls = re.findall(r'"(/be/nl/p/[^"]+)"', search.text)
            if not urls:
                return {"found": False, "error": "no product url in search results"}

            m = re.search(r"/p/([^/]+)/(\d+)", urls[0])
            if not m:
                return {"found": False, "error": "cannot parse product url"}
            slug, pid = m.group(1), m.group(2)

            page = session.get(
                f"https://www.bol.com/be/nl/prijsoverzicht/{slug}/{pid}/"
                f"?sort=price&sortOrder=asc", headers=headers, timeout=20)
            if page.status_code != 200:
                return {"found": False, "error": f"overview status {page.status_code}"}

            offers = []
            for block in page.text.split('data-testid="offer-compare-item"')[1:]:
                seg = block[:6000]
                # The sentence can carry extra clauses between price and
                # seller on discounted items ("De adviesprijs is ... Je
                # bespaart 3%."), so match the two parts separately and only
                # inside this one offer block.
                prijs = re.search(r"De prijs van dit product is (\d+) euro(?: en (\d+) cent)?", seg)
                verkoper = re.search(r"Verkocht door ([^.<|]{2,60})", seg)
                said = prijs and verkoper
                if not said:
                    continue
                euro, cent, seller = prijs.group(1), prijs.group(2) or "0", verkoper.group(1)
                # Levertijd (3/9): staat als los veld direct achter "Inclusief
                # verzendkosten". Tags worden '|' zodat de veldgrens bewaard
                # blijft; zonder die grens loopt een regex de opmaak in.
                pipe = re.sub(r"<[^>]+>", "|", seg)
                pipe = re.sub(r"[ \t\r\n]+", " ", pipe)
                pipe = re.sub(r"\|+", "|", pipe)
                lever = re.search(r"Inclusief verzendkosten\|([^|]{2,60})", pipe)
                levertekst = lever.group(1).strip() if lever else ""
                offers.append({"seller": seller.replace("&amp;", "&").strip(),
                               "price": round(int(euro) + int(cent) / 100, 2),
                               "levertekst": levertekst,
                               "leverbereik": levertijd_naar_dagen(levertekst)})

            if not offers:
                return {"found": False, "error": "no offers parsed from overview page"}

            mine = next((o for o in offers
                         if o["seller"].lower() == seller_name.lower()), None)
            ours = mine["price"] if mine else None
            others = [o for o in offers if o["seller"].lower() != seller_name.lower()]
            best = min(others, key=lambda o: o["price"]) if others else None
            return {"found": True, "offers": offers, "ours": ours,
                    "ours_levertekst": mine["levertekst"] if mine else "",
                    "ours_lever": mine["leverbereik"] if mine else None,
                    "best_other": best["price"] if best else None,
                    "best_other_seller": best["seller"] if best else None,
                    "best_other_levertekst": best["levertekst"] if best else "",
                    "best_other_lever": best["leverbereik"] if best else None}
        except Exception as e:
            return {"found": False, "error": str(e)}

    def run_single_iteration_stateless(self, check_buybox_live: bool = True) -> tuple:
        """
        Stateless version of run_iteration, meant to be triggered by an external
        scheduler (e.g. GitHub Actions cron) where no Python process stays running
        and no in-memory state survives between runs.

        Instead of tracking 'current_price' in memory, it reads the klantprijs
        values from the LAST PUBLISHED repricing_current.xml as the starting
        point for one more €0.50 reduction step. If it's a new calendar day
        (tracked via state.json), it resets to the fresh B-Living klantprijs
        instead of continuing yesterday's reduced prices.

        If check_buybox_live is True, each EAN's actual buybox status is checked
        against Bol.com's public product page before deciding what to do:
          - Has buybox already -> HOLD the current price (don't reduce further,
            and don't bump back up either - jumping back to the normal price
            could immediately lose the buybox again to whoever is still low).
          - Does not have buybox -> reduce by another €0.50 as before.

        Returns: (adjustments dict EAN->new_klantprijs, new_state dict, buybox_won list)
        """
        from datetime import date
        today_str = date.today().isoformat()

        state = self.load_state()
        is_new_day = state.get('date') != today_str

        # Always load last_published (not just when continuing within the
        # same day) - big-gap EANs need their last position regardless of
        # day, since they're exempt from the daily reset (see big_gap below).
        last_published = self.load_last_published_klantprijzen()
        frozen = self.load_frozen_eans()
        big_gap = self.load_big_gap()
        no_competitor = self.load_no_competitor()
        master_tracked = set(self.load_master_tracked())

        # Auto-unfreeze: if a frozen EAN reappears in today's "no buybox" CSV,
        # that's bol.com's OWN data telling us we lost the buybox again - no
        # live scraping needed to know this. Resume reducing it from its
        # frozen (held) price rather than jumping back to the full price.
        lost_via_csv = set(frozen.keys()) & set(self.products.keys())
        for ean in lost_via_csv:
            last_published[ean] = frozen.pop(ean)
        if lost_via_csv:
            print(f"[STATELESS] Auto-unfroze {len(lost_via_csv)} EAN(s) that reappeared "
                  f"in today's CSV (lost buybox again): {sorted(lost_via_csv)}")
            self.upload_json_to_github(frozen, "frozen.json")

        # Frozen prices are held indefinitely, so they're the one place a
        # B-Living purchase-price change can silently drift out of range -
        # under the margin floor if the cost went up, above the article's own
        # full price if it went down. Re-clamp both directions every run; the
        # two together keep a frozen price inside [floor, full price].
        frozen_changed = self.clamp_frozen_to_floor(frozen)
        frozen_changed += self.clamp_frozen_to_normal_price(frozen)
        if frozen_changed:
            self.upload_json_to_github(frozen, "frozen.json")

        # Grow master_tracked with today's CSV + anything just auto-unfrozen.
        # This list only ever grows (until an EAN is CONFIRMED won via
        # frozen.json) - an EAN dropping out of a single day's CSV is not
        # reliable proof of a win (bol.com's own buybox status can flip
        # within a day), so we never let that alone erase active tracking.
        new_master_tracked = master_tracked | set(self.products.keys()) | lost_via_csv
        if new_master_tracked != master_tracked:
            self.upload_json_to_github(sorted(new_master_tracked), "master_tracked.json")
        master_tracked = new_master_tracked

        print(f"\n[STATELESS] New day reset: {is_new_day} (last state date: {state.get('date')})")
        print(f"[STATELESS] Frozen (buybox already won) EANs: {len(frozen)}")
        print(f"[STATELESS] Big-gap (>=EUR10 behind, exempt from daily reset) EANs: {len(big_gap)}")
        print(f"[STATELESS] No-competitor (no seller found, exempt from daily reset) EANs: {len(no_competitor)}")
        print(f"[STATELESS] Master-tracked (ever seen in a CSV) EANs: {len(master_tracked)}")

        session = requests.Session()

        adjustments = {}
        at_minimum = 0
        buybox_won = []
        buybox_checks_failed = 0

        # Frozen, big-gap, AND master-tracked EANs must all be processed even
        # if they've dropped out of today's CSV (expected - once an EAN wins
        # the buybox, or is deep into a big-gap recovery, or bol.com's own
        # snapshot just happened to miss it that one day, Peter's daily
        # "no buybox" export doesn't necessarily still include it). Without
        # this union, those EANs would silently disappear from `adjustments`,
        # and the next XML generation would revert them to the fresh,
        # undiscounted B-Living price - undoing all progress. (This bug
        # actually happened twice: to EAN 8716522110005 on 1 July - fixed by
        # adding frozen to the union - and to EAN 8716522107326 on 19 July,
        # which was never frozen at all, just a plain active EAN that
        # vanished from one day's CSV - fixed by adding master_tracked.)
        all_eans = (master_tracked | set(self.products.keys()) | set(frozen.keys())
                    | set(big_gap.keys()) | no_competitor)

        big_gap_steps_taken = 0

        for i, ean in enumerate(all_eans):
            if ean not in self.bliving_klantprijzen:
                continue

            # Frozen: confirmed buybox winner (via manual/local check) - hold steady, skip everything else
            if ean in frozen:
                adjustments[ean] = frozen[ean]
                buybox_won.append(ean)
                continue

            original_klantprijs = self.bliving_klantprijzen[ean]
            minimum_price = self.calculate_minimum_price(original_klantprijs)

            in_big_gap = ean in big_gap
            if in_big_gap:
                # Exempt from the daily reset - always continue from wherever
                # it was last, big-step or fine-step, day after day, until a
                # local check wins it (-> frozen) or removes it (gap closed).
                baseline_klantprijs = last_published.get(ean, original_klantprijs)
                step = 10.0 if big_gap[ean] > 0 else 0.50
                if big_gap[ean] > 0:
                    big_gap[ean] -= 1
                    big_gap_steps_taken += 1
            elif ean in no_competitor:
                # No seller found at all (we're the only seller and our offer
                # is "Niet te koop" - too expensive). Straight to the floor
                # and stay there, same as the morning run does (31 Dec; before
                # that EUR0.50 steps, which kept it hidden for days longer).
                adjustments[ean] = self._bodem_klantprijs(ean)
                at_minimum += 1
                continue
            else:
                # Normal EAN: continue within the day, or reset fresh on a new day
                baseline_klantprijs = original_klantprijs if is_new_day else last_published.get(ean, original_klantprijs)
                step = 0.50

            has_buybox = False
            if check_buybox_live:
                result = self.check_buybox(ean, session)
                if result.get("found"):
                    has_buybox = result.get("has_buybox", False)
                    if has_buybox:
                        buybox_won.append(ean)
                else:
                    buybox_checks_failed += 1
                    if buybox_checks_failed <= 3:
                        print(f"   [DEBUG] Buybox check failed for {ean}: {result.get('error')}")
                time.sleep(0.3)  # be polite to bol.com, avoid hammering their servers

            if has_buybox:
                # Already winning - hold the price steady, don't reduce further
                # (and don't jump back up, that could lose the buybox again)
                adjustments[ean] = baseline_klantprijs
                continue

            current_selling_price = self.calculate_normal_price(baseline_klantprijs)
            new_selling_price = current_selling_price - step
            if new_selling_price < minimum_price:
                new_selling_price = minimum_price
                at_minimum += 1

            adjustments[ean] = self.calculate_klantprijs_for_target_price(new_selling_price)

        if big_gap_steps_taken:
            print(f"Big-gap EUR10 steps taken this run: {big_gap_steps_taken}")
        self.upload_json_to_github(big_gap, "big_gap.json")

        print(f"Adjustments: {len(adjustments)} articles")
        print(f"At minimum price: {at_minimum} articles")
        if check_buybox_live:
            print(f"Buybox already won (held steady): {len(buybox_won)} articles")
            print(f"Buybox check failed (treated as not-won): {buybox_checks_failed} articles")

        self.audit_tracking_consistency(adjustments, frozen, big_gap, master_tracked, no_competitor)

        new_state = {"date": today_str}
        return adjustments, new_state, buybox_won

    def match_competitor_prices(self, undercut: float = 0.02) -> dict:
        """
        Morning fast-start (Peter's proposal, 19 July): instead of grinding
        down from the full price by EUR0.50/EUR10 steps over many hours,
        immediately match (just barely undercut) whoever currently holds the
        buybox for every active EAN, the moment a fresh CSV is uploaded.
        Peter's estimate: this alone should win the buybox on ~80% of
        articles immediately, since price was often the only disadvantage.

        Must run from a residential connection (same limitation as all
        buybox-checking) - not usable from the GitHub Actions cloud job.
        Meant to be run once each morning, right after Peter uploads a fresh
        CSV, before/instead of the regular hourly cloud iteration for that
        first cycle. The regular hourly automation then continues normally
        from wherever this leaves things (EUR0.50 fine-tuning for anything
        that still doesn't win even at the matched price, capped by the
        same minimum-price floor as always - never goes below it).

        Also covers EANs already in big_gap.json - matching directly can
        resolve a large gap in one shot instead of needing several EUR10
        steps, so those are checked here too and removed from big_gap.json
        if resolved.

        Returns a dict with counts: {'matched': int, 'already_won': int,
        'at_minimum': int, 'failed': int}.
        """
        frozen = self.load_frozen_eans()
        big_gap = self.load_big_gap()
        no_competitor = self.load_no_competitor()
        master_tracked = set(self.load_master_tracked())
        last_published = self.load_last_published_klantprijzen()

        # Same floor guard as the cloud run: the morning fast-start republishes
        # every frozen price too, so it must not carry a now-below-floor price
        # into the feed either.
        frozen_lifted = self.clamp_frozen_to_floor(frozen)
        frozen_lifted += self.clamp_frozen_to_normal_price(frozen)

        # Bodemlijst (31 Dec): no_competitor is included too. Without it every
        # article that is ONLY on that list dropped out of `adjustments` and
        # went back to the full price every morning at 09:00 (30 Dec: 29
        # articles, e.g. 8717774825792 from 227.63 to 248.29), so bol.com kept
        # hiding it. bodemlijst = the list as it was at the start of this run.
        bodemlijst = set(no_competitor) - set(frozen.keys())
        op_de_bodem = 0
        volglijst_erbij = set()

        # Hidden articles (31 Dec): since mid-November bol.com answers "search
        # status 404" instead of a page without products when it hides an
        # article, so nothing reached the bodemlijst anymore. One morning is
        # not enough proof (10 of the measured cases were back the next day):
        # it has to be hidden in the previous morning run too.
        vorige = self._vorige_verborgen()
        nieuw_verborgen = []

        candidates = (set(self.products.keys()) | big_gap.keys() | master_tracked
                      | no_competitor) - set(frozen.keys())
        candidates = {ean for ean in candidates if ean in self.bliving_klantprijzen}

        session = requests.Session()
        adjustments = {}
        newly_won = {}
        at_minimum = 0
        failed = 0
        failed_eans = {}

        print(f"\n[MATCH] Checking {len(candidates)} active EAN(s) for immediate price-matching...")

        for i, ean in enumerate(candidates):
            result = self.check_buybox(ean, session)
            if not result.get("found"):
                failed += 1
                error = result.get("error", "?")
                failed_eans[ean] = error
                # "no product url" = no active seller at all (we're the only
                # seller and priced out). Flag it so the cloud run stops
                # resetting it to full price every morning and lets it keep
                # descending toward the floor instead.
                if error == "no product url in search results":
                    no_competitor.add(ean)
                if ean in bodemlijst:
                    adjustments[ean] = self._bodem_klantprijs(ean)
                    op_de_bodem += 1
                    time.sleep(0.3)
                    continue
                if error == self.VERBORGEN_FOUT and ean in vorige:
                    nieuw_verborgen.append(ean)  # decided after the loop
                # Hold the last published (reduced) klantprijs instead of
                # dropping the EAN from `adjustments` - a dropped EAN gets
                # regenerated at the fresh FULL klantprijs, silently
                # reverting all progress. (Hit BE on 22 July: 60 rate-limited
                # checks -> 60 articles briefly published at full price.)
                if ean in last_published:
                    adjustments[ean] = last_published[ean]
                time.sleep(0.3)
                continue

            if ean in bodemlijst and result.get("has_buybox"):
                # Visible again, thanks to the floor price. Keep it there and
                # do not freeze it (see load_no_competitor).
                adjustments[ean] = self._bodem_klantprijs(ean)
                big_gap.pop(ean, None)
                op_de_bodem += 1
                time.sleep(0.3)
                continue

            # Another seller is active - normal repricing applies from here on.
            # It must be tracked then, or tomorrow it is no candidate anymore.
            if ean in no_competitor:
                no_competitor.discard(ean)
                if ean not in master_tracked:
                    volglijst_erbij.add(ean)

            if result.get("has_buybox"):
                # Already winning right now - freeze it instead of matching
                price = float(result.get("price"))
                newly_won[ean] = self.calculate_klantprijs_for_target_price(price)
                big_gap.pop(ean, None)
                time.sleep(0.3)
                continue

            competitor_price = float(result.get("price"))
            fresh_kp = self.bliving_klantprijzen[ean]
            minimum_price = self.calculate_minimum_price(fresh_kp)

            target_price = competitor_price - undercut
            if target_price < minimum_price:
                target_price = minimum_price
                at_minimum += 1

            adjustments[ean] = self.calculate_klantprijs_for_target_price(target_price)
            big_gap.pop(ean, None)  # resolved directly, no need for step-based tracking anymore
            time.sleep(0.3)

            if (i + 1) % 50 == 0:
                print(f"   {i+1}/{len(candidates)} checked...")

        if len(nieuw_verborgen) > self.VERBORGEN_MAX:
            # Far more than ever seen (max 4 a day): bol.com trouble or our
            # shop is off, not a price problem. Do not touch any price.
            print(f"[MATCH] Bodemlijst: {len(nieuw_verborgen)} artikelen 2 ochtenden verborgen, meer dan "
                  f"{self.VERBORGEN_MAX} - niets toegevoegd, eerst uitzoeken")
        else:
            for ean in nieuw_verborgen:
                adjustments[ean] = self._bodem_klantprijs(ean)
                no_competitor.add(ean)
                big_gap.pop(ean, None)
            if nieuw_verborgen:
                print(f"[MATCH] Bodemlijst: {len(nieuw_verborgen)} erbij (2 ochtenden verborgen bij bol): "
                      f"{', '.join(sorted(nieuw_verborgen))}")

        # Newly-won EANs must be merged into frozen BEFORE the XML is
        # generated: the match loop deliberately skips winners (they go to
        # newly_won, not adjustments), so without this merge the XML would
        # contain the fresh FULL klantprijs for exactly the articles that
        # just won - reverting their winning price at Channable's next
        # import. (Found live on 21 July: 92 BE winners were briefly
        # published at full price this way.)
        frozen.update(newly_won)

        # Frozen EANs still need to be included so the XML holds their price too
        for ean, kp in frozen.items():
            adjustments[ean] = kp

        output_dir = Path(__file__).resolve().parent.parent / "output"
        output_dir.mkdir(exist_ok=True)
        xml_path = str(output_dir / "repricing_current.xml")
        # Only upload when the XML was actually (re)generated: otherwise the
        # stale file from an earlier run in output/ would go online and roll
        # prices back (7 Dec, from NL).
        if self.generate_reprice_xml(xml_path, adjustments):
            self.upload_to_github(xml_path, "repricing_current.xml")
        else:
            print("   [XML] Maken mislukt - NIET geüpload (vorige feed blijft staan)")

        if newly_won or frozen_lifted:
            self.upload_json_to_github(frozen, "frozen.json")
        if newly_won:
            self.remove_eans_from_csv(set(newly_won))

        self.upload_json_to_github(big_gap, "big_gap.json")

        # A confirmed winner never belongs in no_competitor (frozen wins in
        # the cloud run anyway, but a stale entry would linger forever).
        no_competitor -= set(newly_won)
        self.upload_json_to_github(sorted(no_competitor), "no_competitor.json")
        if volglijst_erbij:
            self.upload_json_to_github(sorted(master_tracked | volglijst_erbij), "master_tracked.json")

        from datetime import date
        self.upload_json_to_github({"date": date.today().isoformat()}, "state.json")

        # Persist which EANs failed their check (with error) so recurring
        # failures are visible across days - ~60/day since 22 July, suspicion:
        # a fixed group of delisted articles rather than rate limiting.
        # Always written, also when empty: the next morning compares with it.
        self.upload_json_to_github({"date": date.today().isoformat(),
                                    "failed": failed_eans}, "failed_checks.json")

        print(f"\n[MATCH] Matched (undercut competitor): {len(adjustments) - len(frozen)}")
        print(f"[MATCH] Already winning (frozen now): {len(newly_won)}")
        print(f"[MATCH] Hit minimum price floor: {at_minimum}")
        print(f"[MATCH] Check failed: {failed}")
        print(f"[MATCH] No-competitor (exempt from daily reset): {len(no_competitor)}")
        print(f"[MATCH] Bodemlijst: {op_de_bodem} op de bodemprijs gehouden, "
              f"{len(bodemlijst - no_competitor)} eraf (andere verkoper)")

        return {
            "matched": len(adjustments) - len(frozen),
            "already_won": len(newly_won),
            "at_minimum": at_minimum,
            "failed": failed,
        }

    def run_iteration(self, iteration: int) -> dict:
        """
        Run one iteration of repricing.

        For each article without buybox: reduce SELLING PRICE by €0.50
        Never go below minimum (× 2.1 + 8.5)

        Returns: dict of EAN -> NEW_KLANTPRIJS (for XML, Channable will recalculate)
        """
        print(f"\n{'='*70}")
        print(f"ITERATION {iteration} - {datetime.now().strftime('%H:%M:%S')}")
        print(f"{'='*70}")

        adjustments = {}
        articles_to_adjust = 0
        at_minimum = 0

        for ean, product in self.products.items():
            if ean not in self.bliving_klantprijzen:
                continue

            klantprijs = self.bliving_klantprijzen[ean]
            normal_price = self.calculate_normal_price(klantprijs)
            minimum_price = self.calculate_minimum_price(klantprijs)

            # All articles in this list don't have buybox
            has_buybox = False

            if not has_buybox:
                # Calculate new SELLING PRICE: current - €0.50
                current_price = product.get('current_price') or normal_price
                new_selling_price = current_price - 0.50

                # Check minimum
                if new_selling_price < minimum_price:
                    new_selling_price = minimum_price
                    action = "AT_MINIMUM"
                    at_minimum += 1
                else:
                    action = "REDUCED"

                # INVERSE: calculate new klantprijs that produces this selling price
                new_klantprijs = self.calculate_klantprijs_for_target_price(new_selling_price)

                # Store NEW KLANTPRIJS for XML (Channable will recalculate price)
                adjustments[ean] = new_klantprijs

                product['current_price'] = new_selling_price
                articles_to_adjust += 1

                if articles_to_adjust <= 5:  # Show first 5
                    print(f"  {ean}: €{current_price:.2f} → €{new_selling_price:.2f} (klantprijs: {klantprijs:.2f} → {new_klantprijs:.2f})")

        print(f"\nAdjustments: {articles_to_adjust} articles")
        print(f"At minimum price: {at_minimum} articles")

        return adjustments

    def run_repricing_loop(self, max_iterations: int = 999):
        """
        Main loop: run repricing iterations until buybox or manual stop.

        Between iterations: wait 5 minutes (Bol.com processing time)
        """
        print("\n" + "="*70)
        print("FASE 2: REPRICING LOOP (Kat-en-Muis Spel)")
        print("="*70)
        print("\nInstructions:")
        print("  1. Each iteration generates an XML file")
        print("  2. Upload XML to GitHub")
        print("  3. Import in Channable (via GitHub raw URL)")
        print("  4. Wait 5 minutes for Bol.com to process")
        print("  5. Next iteration runs automatically")
        print("  6. Press Ctrl+C to stop")
        print("="*70)

        iteration = 0

        try:
            while iteration < max_iterations:
                iteration += 1

                # Generate adjustments
                adjustments = self.run_iteration(iteration)

                # Generate XML (always same local filename - no local clutter either)
                xml_path = "C:\\Users\\Avantius\\Documents\\bol-repricing-be\\output\\repricing_current.xml"

                # Create output dir if needed
                Path("C:\\Users\\Avantius\\Documents\\bol-repricing-be\\output").mkdir(exist_ok=True)

                # Auto-upload to GitHub (always same filename, Channable URL never changes),
                # but only when the XML was actually generated (7 Dec, from NL).
                if self.generate_reprice_xml(xml_path, adjustments):
                    self.upload_to_github(xml_path, "repricing_current.xml")
                else:
                    print("   [XML] Maken mislukt - NIET geüpload (vorige feed blijft staan)")

                print(f"\n✓ XML ready: repricing_current.xml (iteration {iteration})")
                print(f"✓ Uploaded to GitHub as repricing_current.xml")
                print(f"✓ Next iteration in 80 minutes (1h 20m)...")
                print(f"\nWaiting... (press Ctrl+C to stop)")

                # Wait 80 minutes (1 hour 20 minutes = 4800 seconds)
                time.sleep(4800)  # 80 minutes

        except KeyboardInterrupt:
            print(f"\n\n[STOP] Repricing loop stopped by user")
            print(f"Total iterations: {iteration}")
            return True

        return True

if __name__ == "__main__":
    # GitHub raw URL for daily CSV (always the same filename - Peter overwrites this file each morning)
    csv_url = "https://raw.githubusercontent.com/peterhoman/bol-repricing-be/main/bolcom_productinformatie.csv"

    engine = RepricingEngine(csv_url)

    if not engine.products:
        print("\n[ERROR] No products loaded from CSV")
        sys.exit(1)

    if not engine.bliving_klantprijzen:
        print("\n[ERROR] No klantprijzen loaded from B-Living feed")
        sys.exit(1)

    # Count matching products
    matching = sum(1 for ean in engine.products if ean in engine.bliving_klantprijzen)

    print(f"\n[INFO] Loaded {len(engine.products)} products from CSV")
    print(f"[INFO] Loaded {len(engine.bliving_klantprijzen)} klantprijzen from B-Living")
    print(f"[INFO] Matching products: {matching}")

    # START REAL LOOP!
    print(f"\n[GO!] Starting repricing loop...")
    print(f"Iterations every 2 minutes until buybox or manual stop (Ctrl+C)")
    engine.run_repricing_loop()
