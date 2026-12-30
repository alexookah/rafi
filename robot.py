"""Ψάχνει νέα ΦΕΚ και εγκυκλίους με το Firecrawl και τα βάζει στο index.html.
Το κλειδί διαβάζεται από το μυστικό FIRECRAWL_API_KEY του GitHub. Δεν γράφεται πουθενά εδώ."""
import datetime as dt, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

PAGE, SEEN = "index.html", "seen.json"
KEY = os.environ.get("FIRECRAWL_API_KEY", "").strip()
MAX_NEW = 4      # πόσα νέα δημοσιεύματα διαβάζει κάθε φορά (όριο για τα δωρεάν credits)
MAX_AGE = 60     # αγνοεί έγγραφα παλαιότερα από τόσες ημέρες
PDF_PAGES = 8    # πόσες σελίδες διαβάζει από κάθε PDF
TODAY = dt.date.today()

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
]
SKIP = re.compile(r"πανεπιστ|φοιτητ|νηπιαγωγ|πρωτοβάθμ|δημοτικ|ΣΑΕΚ|ΕΠΑΛ|ιδιωτικ|πανελλ[αά]δικ|μεταπτυχ|στρατιωτικ", re.I)
CATS = {"met": "εκδρομές, μετακινήσεις, επισκέψεις", "pro": "προσωπικό: άδειες, αποσπάσεις, αναπληρωτές, ωράριο, καθήκοντα",
        "lei": "λειτουργία σχολείου: εγγραφές, απουσίες, ωρολόγιο, οργάνωση", "axi": "εξετάσεις και αξιολόγηση"}
SCHEMA = {"type": "object", "properties": {
    "relevant": {"type": "boolean"}, "kind": {"type": "string", "enum": ["fek", "circular", "other"]},
    "fek_series": {"type": "string", "enum": ["Α", "Β", ""]}, "fek_number": {"type": "integer"},
    "date": {"type": "string"}, "protocol": {"type": "string"}, "title": {"type": "string"},
    "summary": {"type": "string"}, "points": {"type": "array", "items": {"type": "string"}},
    "categories": {"type": "array", "items": {"type": "string", "enum": list(CATS)}}},
    "required": ["relevant", "kind", "date", "protocol", "title", "summary", "points", "categories"]}
PROMPT = ("Η σελίδα αφορά ίσως ένα επίσημο έγγραφο για την ελληνική εκπαίδευση. Απάντησε μόνο από το κείμενο, χωρίς να συμπληρώνεις τίποτα. "
    "relevant=true μόνο αν πρόκειται για ΦΕΚ ή εγκύκλιο που έχει ήδη εκδοθεί και χρειάζεται στη διεύθυνση ενός δημόσιου Γυμνασίου. "
    "Ειδήσεις, απόψεις, αντιδράσεις και έγγραφα που απλώς αναμένονται: relevant=false. "
    "date: ημερομηνία ΤΟΥ ΕΓΓΡΑΦΟΥ ως YYYY-MM-DD (για ΦΕΚ, η ημερομηνία του ΦΕΚ). protocol: αριθμός απόφασης ή πρωτοκόλλου. "
    "title: έως 70 χαρακτήρες, απλά ελληνικά. summary: δύο σύντομες προτάσεις για διευθυντή Γυμνασίου. "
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
    return f["no"] + f["date"][:4] if "΄" in f["no"] else re.sub(r"\W", "", f["act"]).upper()


def process(url):
    """Διαβάζει ένα δημοσίευμα και επιστρέφει έτοιμη εγγραφή ή None."""
    x, links = read(url)
    day = date_of(x)
    if not x.get("relevant") or x.get("kind") not in ("fek", "circular") or not day:
        return None
    if not 0 <= (TODAY - day).days <= MAX_AGE:
        return None
    source = None
    if x["kind"] == "fek":
        s, n = series_of(x), x.get("fek_number")
        if not s or not isinstance(n, int) or not 0 < n < 100000:
            return None
        no, source = f"{s}΄ {n}", fek_url(s, n, day.year)
        if not is_pdf(source):
            print("  δεν βρέθηκε στο Εθνικό Τυπογραφείο:", no)
            return None
    else:
        no = "Εγκύκλιος"
        pdfs = [l for l in links if re.search(r"\.pdf($|\?)", l, re.I) and l.startswith("https://")]
        source = next((l for l in pdfs if is_pdf(l)), None)
    label = None
    if source:
        # Δεύτερη ανάγνωση: η περίληψη βγαίνει από το ίδιο το έγγραφο
        y, _ = read(source, parsers=[{"type": "pdf", "maxPages": PDF_PAGES}])
        if y.get("summary"):
            x = {**x, **{k: y[k] for k in ("title", "summary", "points") if y.get(k)}}
            x["protocol"] = x.get("protocol") or y.get("protocol")
            if x["kind"] == "circular":
                day = date_of(y) or day
    else:
        source, label = url, "Άνοιγμα του δημοσιεύματος"
    cats = [c for c in CATS if c in (x.get("categories") or [])]
    f = {"no": no, "date": day.isoformat(), "cats": cats, "act": clean(x.get("protocol"), 60),
         "title": clean(x.get("title"), 110), "sum": clean(x.get("summary"), 400),
         "pts": [clean(p, 260) for p in (x.get("points") or [])[:6] if clean(p, 260)], "url": source, "auto": 1}
    if label:
        f["label"] = label
    return f if cats and f["act"] and f["title"] and f["sum"] else None


def main():
    if not KEY:
        sys.exit("Λείπει το μυστικό FIRECRAWL_API_KEY. Δες το βήμα 3 στις οδηγίες.")
    html = open(PAGE, encoding="utf-8").read()
    m = re.search(r'(<script type="application/json" id="data">)(.*?)(</script>)', html, re.S)
    data = json.loads(m[2])
    seen = json.load(open(SEEN, encoding="utf-8")) if os.path.exists(SEEN) else {}
    first, found, ok = not seen, [], 0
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
                if re.search(pattern, link) and link not in seen and link not in hits and link not in found and not SKIP.search(text):
                    hits.append(link)
            print(f"{name}: {len(hits)} νέα")
            if first:  # πρώτη φορά: ένα από κάθε πηγή για δοκιμή, τα υπόλοιπα θεωρούνται γνωστά
                for l in hits[1:]:
                    seen[l] = "ok"
                hits = hits[:1]
            found += hits
        if not ok:
            sys.exit("Δεν άνοιξε καμία πηγή.")
        have = {key(f) for f in data["feks"]}
        for link in found[:MAX_NEW]:
            print("Διαβάζω:", link)
            try:
                f = process(link)
            except RuntimeError as e:
                n = seen.get("fail:" + link, 0) + 1  # ξαναδοκιμάζει έως 3 φορές
                print("  πρόβλημα:", e)
                seen["fail:" + link] = n
                if n >= 3:
                    seen[link] = "ok"
                continue
            seen[link] = "ok"
            if f and key(f) not in have:
                have.add(key(f))
                data["feks"].append(f)
                print("  ΜΠΗΚΕ:", f["no"], f["title"])
    except NoCredits:
        print("::warning::Τελείωσαν τα δωρεάν credits του Firecrawl για αυτόν τον μήνα.")
    if ok:
        data["updated"] = TODAY.isoformat()
    data["feks"].sort(key=lambda f: f["date"], reverse=True)
    rows = ",\n".join(json.dumps(f, ensure_ascii=False).replace("<", "\\u003c") for f in data["feks"])
    block = '\n{"updated":%s,"feks":[\n%s\n]}\n' % (json.dumps(data["updated"]), rows)
    open(PAGE, "w", encoding="utf-8").write(html[:m.start(2)] + block + html[m.end(2):])
    json.dump(seen, open(SEEN, "w", encoding="utf-8"), ensure_ascii=False, indent=0)


if __name__ == "__main__":
    main()
