"""Ψάχνει νέα ΦΕΚ και εγκυκλίους με το Firecrawl και τα βάζει στο index.html.
Το κλειδί διαβάζεται από το μυστικό FIRECRAWL_API_KEY του GitHub. Δεν γράφεται πουθενά εδώ."""
import datetime as dt, io, json, os, re, subprocess, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request

PAGE, SEEN = "index.html", "seen.json"
KEY = os.environ.get("FIRECRAWL_API_KEY", "").strip()
MAX_NEW = 8      # πόσα νέα δημοσιεύματα διαβάζει κάθε φορά (όριο για τα δωρεάν credits)
PDF_PAGES = 8    # πόσες σελίδες διαβάζει από κάθε PDF
TODAY = dt.date.today()
# Δέχεται ό,τι βγήκε μέσα στη σχολική χρονιά, και πάντα τις τελευταίες 60 ημέρες
OLDEST = min(dt.date(TODAY.year - (TODAY.month < 9), 9, 1), TODAY - dt.timedelta(days=60))

# (όνομα, σελίδα με λίστα, ποιοι σύνδεσμοι είναι δημοσιεύματα)
SOURCES = [
    ("Υπουργείο, εγκύκλιοι", "https://www.minedu.gov.gr/grafeio-typoy-kai-dimosion-sxeseon/anakoinoseis",
     r"minedu\.gov\.gr/.*(view=article&id=\d+|/\d{5}-)"),
    ("Υπουργείο, μετακινήσεις", "https://www.minedu.gov.gr/protovathmia-defterovathmia/fysiki-agogi-kai-thesmiko-plaisio-foitisis-metakiniseon-mathiton-trion-eortastikon-ekdiloseon-mathima-fysikis-agogis-kolymvisi-fysiki-agogi",
     r"minedu\.gov\.gr/.*/\d{5}-"),
    ("Διεύθυνση Δυτ. Θεσσαλονίκης", "https://srv-dide-v.thess.sch.gr/portal/", r"srv-dide-v\.thess\.sch\.gr/portal/.*\d+-"),
    ("esos, εγκύκλιοι", "https://www.esos.gr/katigories/defterovathmia-ekpaidefsi/egkyklioi-defterovathmia-ekpaidefsi",
     r"esos\.gr/(arthra/\d+/)?[a-z0-9]+(-[a-z0-9]+){4,}$"),
    ("esos, νομοθεσία", "https://www.esos.gr/katigories/nomothesia/deyterovathmia",
     r"esos\.gr/(arthra/\d+/)?[a-z0-9]+(-[a-z0-9]+){4,}$"),
    ("alfavita, Υπουργείο Παιδείας", "https://www.alfavita.gr/ypoyrgeio-paideias", r"alfavita\.gr/ekpaideysi/([a-z-]+/)?\d+_"),
]
# Το alfavita έχει πολλές ειδήσεις: διαβάζονται μόνο όσες μιλούν για επίσημο έγγραφο
OFFICIAL = re.compile(r"εγκ[υύ]κλι|ΦΕΚ|υπουργική απόφαση|ΚΥΑ|οδηγίες|διευκριν|egkykli|(^|[-_])fek([-_]|$)|ypoyrgiki-apofasi|odigies|dieykrin", re.I)
SKIP = re.compile(r"πανεπιστ|φοιτητ|νηπιαγωγ|ΣΑΕΚ|πανελλ[αά]δικ|μεταπτυχ|στρατιωτικ", re.I)
KEEP = re.compile(r"δευτεροβ[αά]θμ|γυμν[αά]σι|όλα τα σχολεία|σχολικές μονάδες", re.I)  # αυτά δεν τα προσπερνά ποτέ
# Φετινά που στην πρώτη εκδοχή σημειώθηκαν ως γνωστά ή απορρίφθηκαν χωρίς εξήγηση: τα ξαναδιαβάζει μία φορά
RECHECK = [
    "https://www.esos.gr/arthra/102710/egkyklios-gia-episkepseis-mathiton-se-epal-kai-ergastiriaka-kentra-eos-tis-23",
    "https://www.esos.gr/arthra/101514/egkyklios-gia-ton-shediasmo-kai-ylopoiisi-etwinning-ergon-gia-sholiko-etos-2026-2027",
    "https://www.esos.gr/arthra/101264/egkyklios-gia-tin-epilogi-kai-armodiotites-ypeythynoyis-sholikoy-ergastirioy-fysikon",
    "https://www.esos.gr/arthra/101393/yp-paideias-pros-ekpaideytikoys-kai-dieythynseis-ekpaideysis-tha-epistrefontai-ta",
    "https://www.esos.gr/arthra/101856/egkyklios-me-odigies-gia-tin-enishytiki-didaskalia-gymnasioy-kai-eidikon-mathimaton",
    "https://www.minedu.gov.gr/?view=article&id=70916:28-09-26-epharmoge-tou-programmatos-spoudon-ps-draseis-energou-polite-sto-nepiagogeio-to-demotiko-to-gymnasio-kai-to-lykeio-kai-draseon-topikes-istorias-kai-topikes-geographias-sto-demotiko-kai-to-gymnasio&catid=1307",
]
CATS = {"met": "εκδρομές, μετακινήσεις, επισκέψεις", "pro": "προσωπικό: άδειες, αποσπάσεις, αναπληρωτές, ωράριο, καθήκοντα",
        "lei": "λειτουργία σχολείου: έναρξη και λήξη έτους, αργίες, εγγραφές, απουσίες, ωρολόγιο, υγεία και ασθένειες, ασφάλεια, κυλικείο, προγράμματα, οργάνωση", "axi": "εξετάσεις και αξιολόγηση"}
SCHEMA = {"type": "object", "properties": {
    "issued": {"type": "boolean"}, "gymnasium": {"type": "boolean"}, "expired": {"type": "boolean"}, "kind": {"type": "string", "enum": ["fek", "circular", "other"]},
    "fek_series": {"type": "string", "enum": ["Α", "Β", ""]}, "fek_number": {"type": "integer"},
    "date": {"type": "string"}, "protocol": {"type": "string"}, "title": {"type": "string"},
    "summary": {"type": "string"}, "related_feks": {"type": "array", "items": {"type": "string"}}, "points": {"type": "array", "items": {"type": "string"}},
    "categories": {"type": "array", "items": {"type": "string", "enum": list(CATS)}}},
    "required": ["issued", "gymnasium", "expired", "kind", "date", "protocol", "title", "summary", "points", "categories"]}
PROMPT = ("Η σελίδα αφορά ίσως ένα επίσημο έγγραφο για την ελληνική εκπαίδευση. Απάντησε μόνο από το κείμενο, χωρίς να συμπληρώνεις τίποτα. "
    "kind: fek για νόμο ή απόφαση σε ΦΕΚ, circular για εγκύκλιο ή έγγραφο οδηγιών Υπουργείου προς τα σχολεία για οποιοδήποτε θέμα, other για ειδήσεις, απόψεις, αντιδράσεις, ανακοινώσεις εκδηλώσεων και πίνακες ονομάτων. "
    "issued=false μόνο αν το έγγραφο απλώς αναμένεται και δεν έχει εκδοθεί. "
    "gymnasium=true αν αφορά έστω και εν μέρει Γυμνάσια: μία τάξη, μαθητές, εκπαιδευτικούς ή τη διεύθυνση του σχολείου. Ισχύει και όταν απευθύνεται γενικά στη Δευτεροβάθμια ή σε όλα τα σχολεία, και όταν αφορά μαζί και άλλους τύπους σχολείων. "
    "gymnasium=false αν αφορά μόνο άλλες βαθμίδες, υπηρεσίες ή Διευθύνσεις Εκπαίδευσης. "
    f"Σήμερα είναι {TODAY.isoformat()}. expired=true μόνο αν όλα όσα ζητά το έγγραφο έχουν ήδη λήξει. "
    "date: ημερομηνία ΤΟΥ ΕΓΓΡΑΦΟΥ ως YYYY-MM-DD (για ΦΕΚ, η ημερομηνία του ΦΕΚ). "
    "protocol: ο αριθμός πρωτοκόλλου ή απόφασης ΑΥΤΟΥ του εγγράφου. Ποτέ ο αριθμός άλλου εγγράφου που απλώς αναφέρεται. Αν δεν γράφεται, κενό. "
    "title: έως 70 χαρακτήρες, απλά ελληνικά. summary: δύο σύντομες προτάσεις για διευθυντή Γυμνασίου. "
    "related_feks: μόνο για εγκύκλιο, το ΦΕΚ που εξηγεί ή εφαρμόζει, γραμμένο ως Β 5237/2026 (έως 3, αλλιώς κενό). "
    "points: έως 5 πρακτικά σημεία, με προθεσμίες και αριθμούς ακριβώς όπως γράφονται. categories: " +
    "; ".join(f"{k} = {v}" for k, v in CATS.items()))


class NoCredits(Exception):
    pass


def scrape(url, formats, **extra):
    body = json.dumps({"url": url, "formats": formats, **extra}).encode()
    for attempt in range(3):
        req = urllib.request.Request("https://api.firecrawl.dev/v2/scrape", body,
            {"Authorization": "Bearer " + KEY, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                data = json.load(r).get("data") or {}
            code = (data.get("metadata") or {}).get("statusCode") or 200
            if code >= 400:
                raise RuntimeError(f"η σελίδα απάντησε {code}")
            return data
        except urllib.error.HTTPError as e:
            if e.code == 401:
                sys.exit("Το κλειδί του Firecrawl δεν είναι σωστό. Έλεγξε το μυστικό FIRECRAWL_API_KEY.")
            if e.code == 402:
                raise NoCredits
            if e.code not in (408, 429, 500, 502, 503) or attempt == 2:
                raise RuntimeError(f"Firecrawl {e.code}")
        except OSError as e:
            if attempt == 2:
                raise RuntimeError(str(e))
        time.sleep(20 * (attempt + 1))


def read(url, **extra):
    d = scrape(url, [{"type": "json", "schema": SCHEMA, "prompt": PROMPT}, "links"], **extra)
    return d.get("json") or {}, d.get("links") or []


def fek_url(series, number, year):
    """Διεύθυνση του πρωτότυπου στο Εθνικό Τυπογραφείο."""
    t = {"Α": "01", "Β": "02"}[series]
    return f"https://ia37rg02wpsa01.blob.core.windows.net/fek/{t}/{year}/{year}{t}{number:05d}.pdf"


def is_pdf(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Range": "bytes=0-7"}), timeout=60) as r:
            return r.read(5) == b"%PDF-"
    except (OSError, ValueError):
        return False


def date_of(x):
    try:
        return dt.date.fromisoformat(str(x.get("date", ""))[:10])
    except ValueError:
        return None


def clean(x, n):
    return re.sub(r"\s+", " ", str(x or "")).strip()[:n]


def series_of(x):
    # Το μοντέλο μπορεί να γράψει λατινικό A ή B
    return {"A": "Α", "B": "Β", "Α": "Α", "Β": "Β"}.get(clean(x.get("fek_series"), 1).upper())


def key(f):
    if "΄" in f["no"]:
        return f["no"] + f["date"][:4]
    # Ίδια εγκύκλιος από δύο πηγές: συγκρίνεται ο αριθμός πρωτοκόλλου, όχι ο τρόπος που γράφτηκε
    n = re.search(r"\d{4,6}", f["act"])
    return n[0] + "/" + f["date"][:4] if n else re.sub(r"\W", "", f["title"]).upper()


def process(url, have):
    """Διαβάζει ένα δημοσίευμα. Επιστρέφει (εγγραφή, "") ή (None, γιατί δεν μπήκε)."""
    x, links = read(url)
    kind, day = x.get("kind"), date_of(x)
    if kind not in ("fek", "circular"):
        return None, "δεν είναι ΦΕΚ ή εγκύκλιος"
    if x.get("issued") is False:
        return None, "δεν έχει εκδοθεί ακόμη"
    source, y = None, {}
    if kind == "fek":
        if not x.get("gymnasium"):
            return None, "δεν αφορά Γυμνάσιο"
        s, n = series_of(x), x.get("fek_number")
        if not s or not isinstance(n, int) or not 0 < n < 100000 or not day:
            return None, "δεν βρέθηκε αριθμός ή ημερομηνία ΦΕΚ"
        if day < OLDEST:
            return None, f"παλιό, {day.isoformat()}"
        no = f"{s}΄ {n}"
        if key({"no": no, "date": day.isoformat()}) in have:
            return None, f"υπάρχει ήδη ({no})"
        source = fek_url(s, n, day.year)
        if not is_pdf(source):
            return None, f"το {no} δεν βρέθηκε στο Εθνικό Τυπογραφείο"
        y, _ = read(source, parsers=[{"type": "pdf", "maxPages": PDF_PAGES}])
    else:
        # Για εγκύκλιο αποφασίζει το ίδιο το PDF και όχι το άρθρο, που συχνά αναφέρει αριθμούς άλλων εγγράφων
        no = "Εγκύκλιος"
        pdfs = [l for l in dict.fromkeys(links) if re.search(r"\.pdf($|\?)", l, re.I) and l.startswith("https://")]
        pdfs = [l for l in pdfs[:8] if is_pdf(l)][:2]
        for l in pdfs:
            source = l
            y, _ = read(l, parsers=[{"type": "pdf", "maxPages": PDF_PAGES}])
            if not y.get("protocol") or key({"no": no, "act": y["protocol"], "date": str(date_of(y) or day), "title": ""}) not in have:
                break  # αλλιώς το PDF είναι έγγραφο που έχουμε ήδη, δες το επόμενο
    if y.get("summary"):
        x = {**x, **{k: y[k] for k in ("title", "summary", "points", "related_feks", "categories") if y.get(k)}}
        if kind == "circular":
            day, x["protocol"] = date_of(y) or day, y.get("protocol")
            x["gymnasium"], x["expired"] = bool(x.get("gymnasium") or y.get("gymnasium")), bool(y.get("expired"))
    if not source:
        source, label = url, "Άνοιγμα του δημοσιεύματος"
    else:
        label = None
    if not x.get("gymnasium"):
        return None, "δεν αφορά Γυμνάσιο"
    if not day or day > TODAY + dt.timedelta(days=1):
        return None, "δεν βρέθηκε σωστή ημερομηνία"
    if day < OLDEST:
        return None, f"παλιό, {day.isoformat()}"
    if kind == "circular" and x.get("expired"):
        return None, "έχει λήξει"
    cats = [c for c in CATS if c in (x.get("categories") or [])] or ["lei"]
    f = {"no": no, "date": day.isoformat(), "cats": cats, "act": clean(x.get("protocol"), 60) or "Χωρίς αριθμό πρωτοκόλλου",
         "title": clean(x.get("title"), 110), "sum": clean(x.get("summary"), 400),
         "pts": [clean(p, 260) for p in (x.get("points") or [])[:6] if clean(p, 260)], "url": source, "auto": 1}
    if kind == "circular":  # η σελίδα δείχνει μαζί την εγκύκλιο και το ΦΕΚ της
        refs = [re.search(r"([ΑΒAB])\W*(\d+)\s*/\s*(\d{4})", str(r)) for r in (x.get("related_feks") or [])[:3]]
        f["rel"] = [f"{series_of({'fek_series': r[1]})}΄ {int(r[2])}/{r[3]}" for r in refs if r]
    if label:
        f["label"] = label
    if not f["title"] or not f["sum"]:
        return None, "δεν βγήκε περίληψη"
    if key(f) in have:
        return None, f"υπάρχει ήδη ({f['act']})"
    return f, ""


def report(log, left):
    """Ό,τι έγινε, με απλά λόγια, στη σελίδα της εκτέλεσης στο Actions."""
    rows = ["## Τι έκανε το ρομπότ σήμερα", ""]
    for head, kind in (("Μπήκαν στη σελίδα", "in"), ("Διαβάστηκαν και δεν μπήκαν", "no"), ("Προσπεράστηκαν μόνο από τον τίτλο", "skip")):
        got = [(t, l, w) for k, t, l, w in log if k == kind]
        rows += [f"### {head}: {len(got)}"] + [f"- [{re.sub(r'[][<>`]', ' ', t)[:140]}]({l})" + (f": **{w}**" if w else "") for t, l, w in got] + [""]
    if left:
        rows.append(f"Μένουν {left} για την επόμενη φορά.")
    print("\n".join(rows))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as h:
            h.write("\n".join(rows) + "\n")


# ---- Καταργήσεις: όταν ένα έγγραφο καταργεί ρητά και ολόκληρο κάποιο άλλο, το παλιό φεύγει από τη σελίδα ----
REPEAL = re.compile(r"καταργ(?:ειται|ουνται)|παυ(?:ει|ουν) να ισχυ(?:ει|ουν)|ανακαλ(?:ειται|ουνται)|αντικαθιστ(?:αται|ανται)")
PARTIAL = re.compile(r"αρθρ|\bπαρ\.|παραγραφ|\bπερ\.|περιπτωσ|εδαφι|κεφαλαι|παραρτημα|φραση|πινακα|διαταξ|ωσ προσ|τροποποι|οποι[αο]|συμφωνα|ισχυει|κατα το μερος")
STOP = re.compile(r"(?<!\bαρ)(?<!\bαριθ)(?<!\bαριθμ)(?<!\bπρωτ)(?<!\bστοιχ)(?<!\bοικ)(?<!\b[α-ω])\.\s+(?=[^\s\d]|\d+\.)|;|(?<!το )(?<!του )\bαρθρο \d+ ")


def plain(t):
    t = re.sub(r"[-\u00ad\u2010]\s*\n\s*", "", t)  # λέξεις κομμένες στο τέλος της γραμμής
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t.replace("ς", "σ")).replace("ς", "σ")


def clauses(text):
    """Τα κομμάτια του κειμένου που λένε τι καταργείται."""
    t = plain(text)
    for m in REPEAL.finditer(t):
        after = t[m.end():m.end() + 700]
        end = STOP.search(after)
        yield after[:end.start()] if end else after
        before = STOP.split(t[max(0, m.start() - 400):m.start()])[-1] or ""
        if re.search(r"(αποφαση|εγκυκλιοσ|αποφασεισ|εγκυκλιοι)[^,;]{0,60}$", before):  # «η τάδε απόφαση καταργείται»
            yield before


def mention(clause, f):
    """Θέση όπου η φράση αναφέρει το έγγραφο f με αριθμό και χρονιά, αλλιώς None."""
    year = f["date"][:4]
    m = re.match(r"([ΑΒ])΄ (\d+)", f["no"])
    spots = []
    if m:
        s = {"Α": "[αa]", "Β": "[βb]"}[m[1]]
        spots += re.finditer(rf"(?<!\w){s}\s?[΄’'′`´‘]?\s?{m[2]}(?!\d)", clause)
    n = re.search(r"\d{4,6}", f["act"])
    if n and not f["act"].startswith("Νόμος"):
        spots += re.finditer(rf"(?<!\d){n[0]}(?!\d)", clause)
    for x in sorted(spots, key=lambda x: x.start()):
        if year in clause[max(0, x.start() - 45):x.end() + 45]:
            return x.start()
    return None


def repealed_by(text, new, items):
    """(ολόκληρα καταργημένα, αναφορές που θέλουν μάτι)"""
    gone, check = [], []
    for c in clauses(text):
        for f in items:
            if f is new or f["date"] >= new["date"] or f in gone:
                continue
            at = mention(c, f)
            if at is not None:
                (check if PARTIAL.search(c[:at]) else gone).append(f)
    return gone, [f for f in check if f not in gone]


def pdf_text(url):
    try:
        import pypdf
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "pypdf==6.21.4"],
                       check=True, timeout=120, env={k: v for k, v in os.environ.items() if k != "FIRECRAWL_API_KEY"})
        import pypdf
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=90) as r:
        return "\n".join(p.extract_text() or "" for p in pypdf.PdfReader(io.BytesIO(r.read())).pages)


def drop_repealed(data, seen):
    """Κάθε έγγραφο ελέγχεται μία φορά, δωρεάν, χωρίς credits. Όσα φεύγουν κρατιούνται στο data["old"]."""
    for new in sorted(data["feks"], key=lambda f: f["date"]):
        k = "rep:" + key(new)
        if seen.get(k, 0) == "ok" or seen.get(k, 0) >= 3 or new.get("label"):  # label = άρθρο, όχι το ίδιο το έγγραφο
            continue
        try:
            text = pdf_text(new["url"])
            if len(text) < 300:
                raise ValueError("το PDF δεν έχει κείμενο, μάλλον είναι σαρωμένο")
        except Exception as e:
            seen[k] = seen.get(k, 0) + 1
            print(f"Κατάργηση, δεν διαβάστηκε {new['no']} {new['act']}: {e}")
            continue
        seen[k] = "ok"
        gone, check = repealed_by(text, new, data["feks"])
        for f in gone:
            data["feks"].remove(f)
            data.setdefault("old", []).append({**f, "by": f"{new['no']}, {new['act']}"})
            print(f"::notice::ΕΦΥΓΕ {f['no']} {f['act']} «{f['title']}», το κατάργησε {new['no']} {new['act']}")
        for f in check:
            print(f"::warning::ΔΕΣ ΤΟ: {new['no']} {new['act']} αλλάζει ή καταργεί ένα μέρος από {f['no']} {f['act']}. Έμεινε στη σελίδα.")


def main():
    if not KEY:
        sys.exit("Λείπει το μυστικό FIRECRAWL_API_KEY. Δες το βήμα 3 στις οδηγίες.")
    html = open(PAGE, encoding="utf-8").read()
    m = re.search(r'(<script type="application/json" id="data">)(.*?)(</script>)', html, re.S)
    data = json.loads(m[2])
    seen = json.load(open(SEEN, encoding="utf-8")) if os.path.exists(SEEN) else {}
    first, ok, log, names = not seen, 0, [], {}
    found = [l for l in RECHECK if seen.get(l) == "ok"]
    try:
        for name, page, pattern in SOURCES:
            try:
                d = scrape(page, ["markdown"])
            except RuntimeError as e:
                print(f"{name}: δεν άνοιξε ({e})")
                continue
            ok += 1
            hits = []
            for text, link in re.findall(r'\[((?:[^\[\]]|\\.|\[[^\]]*\])*)\]\(<?([^)\s>]+)', d.get("markdown") or ""):
                link = urllib.parse.urljoin(page, link).split("#")[0]
                if not re.search(pattern, link) or link in seen or link in hits or link in found \
                        or ("alfavita" in page and not OFFICIAL.search(text) and not OFFICIAL.search(link)):
                    continue
                names[link] = clean(re.sub(r"!\[[^\]]*\]\([^)]*\)|[*_#\\\\]", " ", text), 140) or link
                if SKIP.search(text) and not KEEP.search(text):
                    seen[link] = "τίτλος"
                    log.append(("skip", names[link], link, ""))
                    continue
                hits.append(link)
            print(f"{name}: {len(hits)} νέα")
            if first:  # πρώτη φορά: ένα από κάθε πηγή για δοκιμή, τα υπόλοιπα θεωρούνται γνωστά
                for l in hits[1:]:
                    seen[l] = "ok"
                hits = hits[:1]
            found += hits
        if not ok:
            sys.exit("Δεν άνοιξε καμία πηγή.")
        found.sort(key=lambda l: l not in RECHECK and not re.search(r"egkykl|enkykl|fek", l))  # πρώτα όσα είναι σίγουρα εγκύκλιοι ή ΦΕΚ
        have = {key(f) for f in data["feks"] + data.get("old", [])}  # ό,τι καταργήθηκε δεν ξαναμπαίνει
        for link in found[:MAX_NEW]:
            print("Διαβάζω:", link)
            try:
                f, why = process(link, have)
            except RuntimeError as e:
                n = seen.get("fail:" + link, 0) + 1  # ξαναδοκιμάζει έως 3 φορές
                print("  πρόβλημα:", e)
                seen["fail:" + link] = n
                if n >= 3:
                    seen[link] = "ok"
                continue
            seen[link] = "μπήκε" if f else "όχι: " + why
            if f:
                have.add(key(f))
                data["feks"].append(f)
            log.append(("in", f"{f['no']} {f['act']}, {f['title']}", link, "") if f else ("no", names.get(link, link), link, why))
    except NoCredits:
        print("::warning::Τελείωσαν τα δωρεάν credits του Firecrawl για αυτόν τον μήνα.")
    report(log, max(0, len(found) - MAX_NEW))
    drop_repealed(data, seen)
    if ok:
        data["updated"] = TODAY.isoformat()
    data["feks"].sort(key=lambda f: f["date"], reverse=True)
    rows, old = (",\n".join(json.dumps(f, ensure_ascii=False).replace("<", "\\u003c") for f in data.get(k, [])) for k in ("feks", "old"))
    block = '\n{"updated":%s,"feks":[\n%s\n],"old":[\n%s\n]}\n' % (json.dumps(data["updated"]), rows, old)
    open(PAGE, "w", encoding="utf-8").write(html[:m.start(2)] + block + html[m.end(2):])
    json.dump(seen, open(SEEN, "w", encoding="utf-8"), ensure_ascii=False, indent=0)


if __name__ == "__main__":
    main()
