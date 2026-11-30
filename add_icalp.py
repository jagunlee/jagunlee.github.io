#!/usr/bin/env python3
"""One-time, idempotent ICALP addition. Run in the existing repository root.
No external dependencies or network access required for installation.
"""
import json
from pathlib import Path
import sys

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve()
CONFIG = ROOT / 'conference_sources.json'
DATA = ROOT / 'data.json'
JS = ROOT / 'data.js'
UPDATER = ROOT / 'scripts/update_conferences.py'
NAME = 'International Colloquium on Automata, Languages and Programming'
SERIES = 'https://eatcs.org/index.php/future-icalps'
HOME = 'https://icalp.uj.edu.pl/home/'
OLD = 'https://icalppodcspaa2026.cs.rhul.ac.uk/icalp/'
CONF = {'acronym':'ICALP', 'name': NAME, 'aliases':[NAME, 'International Colloquium on Automata, Languages, and Programming'], 'seriesHomepage':SERIES, 'officialDomains':['eatcs.org','icalp.org','icalp.uj.edu.pl','icalppodcspaa2026.cs.rhul.ac.uk'], 'track':'A'}
SEED = {'acronym':'ICALP','name':NAME+' (Track A)','homepage':HOME,'editions':[
    {'year':2026,'abstract':'2026-02-03','submission':'2026-02-06','notification':'2026-04-20','cameraReady':'2026-05-11','conferenceStart':'2026-07-07','conferenceEnd':'2026-07-10','location':'Royal Holloway, University of London, Egham, United Kingdom','source':OLD},
    {'year':2027,'conferenceStart':'2027-07-05','conferenceEnd':'2027-07-09','location':'Jagiellonian University, Kraków, Poland','source':HOME}
]}

# Dedicated parser: only Track A deadlines, and only dates found in the
# same explicitly labelled line. No dates borrowed from neighbouring rows.
HELPER = r'''
# ICALP_TRACK_A_SUPPORT_v1

def icalp_track_a_candidate(client, conference, conf, year, wiki):
    """Use EATCS's year index and edition sites; WikiCFP is discovery only."""
    series = client.get(conf["seriesHomepage"])
    candidate = Candidate("official", conf["seriesHomepage"], official_url=conf["seriesHomepage"])
    seeds = []
    official_hosts = set(conf.get("officialDomains", []))
    if series:
        soup = BeautifulSoup(series.text, "html.parser")
        # Only year-specific links on the official EATCS index are trusted.
        for link in soup.find_all("a", href=True):
            if link.get_text(" ", strip=True) == str(year):
                url = urljoin(series.url, link["href"])
                if domain(url) != domain(series.url):
                    seeds.append(url)
                    official_hosts.add(domain(url))
                heading = link.find_parent(["h1", "h2", "h3", "h4", "h5"])
                if heading:
                    parts = []
                    for el in heading.find_all_next(["h1", "h2", "h3", "h4", "h5", "p", "li"]):
                        t = el.get_text(" ", strip=True)
                        if el.name.startswith("h") and re.search(r"\b20\d{2}\b", t):
                            break
                        parts.append(t)
                        if len(parts) >= 12:
                            break
                    text = " ".join(parts)
                    loc = re.search(r"\bLocation\s*:\s*(.+?)(?=\s+Submission\s+deadline|\s+Workshops\s*:|\s+Main\s+conference\s*:|$)", text, re.I)
                    if loc and len(loc.group(1)) <= 180:
                        candidate.location = loc.group(1).strip()
                        candidate.confidence["location"] = 0.88
                    main = re.search(r"Main\s+conference\s*:\s*(.+?)(?=\s+Conference\s+chair|\s+PC\s+chair|$)", text, re.I)
                    if main:
                        range_text = re.sub(rf"\b(\d{{1,2}})\s*(?:to|--?|–|—)\s*(\d{{1,2}})\s+({MONTH_PATTERN})\b", r"\3 \1-\2", main.group(1), flags=re.I)
                        dates = extract_dates(range_text, year, {year})
                        if len(dates) >= 2:
                            candidate.values.update(conferenceStart=iso(min(dates)), conferenceEnd=iso(max(dates)))
                    # EATCS sometimes lists Track A and B on one line. Stop at B.
                    a = re.search(r"Submission\s+deadlines?\s*:\s*Track\s+A\s*:\s*(.+?)(?=\s+Track\s+B\s*:|\s+Workshops\s*:|$)", text, re.I)
                    if a and not re.search(r"\b(?:TBD|to be decided|to be determined)\b", a.group(1), re.I):
                        dates = extract_dates(a.group(1), year, {year})
                        if len(dates) == 1:
                            candidate.values["submission"] = iso(dates[0])
                break
    for ed in conference.get("editions", []):
        if ed.get("year") == year and ed.get("source"):
            seeds.append(ed["source"])
    if wiki and wiki.official_url:
        seeds.append(wiki.official_url)
    def trusted(url):
        host = domain(url)
        return any(host == d or host.endswith("." + d) for d in official_hosts)
    def identity(result):
        if not result or not trusted(result.url) or "html" not in result.content_type.lower():
            return False
        soup = BeautifulSoup(result.text, "html.parser")
        title = soup.title.get_text(" ", strip=True) if soup.title else ""
        headings = " ".join(h.get_text(" ", strip=True) for h in soup.find_all(["h1", "h2"])[:4])
        text = f"{result.url} {title} {headings}"
        return str(year) in text and (acronym_present(text, "ICALP") or "icalp" in result.url.lower())
    if not seeds:
        seeds.extend(url for url, label in duckduckgo_search(client, conf, year) if trusted(url))
    queue = list(dict.fromkeys(u for u in seeds if trusted(u) and not is_wikicfp(u)))
    seen = set()
    while queue and len(seen) < 6:
        url = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        result = client.get(url)
        if not identity(result):
            continue
        soup = BeautifulSoup(result.text, "html.parser")
        title = soup.title.get_text(" ", strip=True) if soup.title else ""
        # Discover Track A CFP pages, including sites using a new host each year.
        for link, label in external_links(soup, result.url):
            signal = f"{urlparse(link).path} {label}"
            if trusted(link) and link not in seen and re.search(r"track[\s_/-]*a\b|call[\s_/-]*for[\s_/-]*papers|important[\s_/-]*dates|\bcfp\b", signal, re.I) and not re.search(r"track[\s_/-]*b\b|workshop", signal, re.I):
                queue.append(link)
        if re.search(r"track[\s_/-]*b\b", urlparse(result.url).path + " " + title, re.I):
            continue
        blocks = page_blocks(soup)
        page_a = bool(re.search(r"track[\s_/-]*a\b", urlparse(result.url).path + " " + title, re.I))
        section = page_a
        for block in blocks:
            # Track headings delimit sections; never use Track B-only deadlines.
            if re.match(r"^\s*Track\s+B\b", block, re.I):
                section = False
                continue
            if re.match(r"^\s*Track\s+A\b", block, re.I):
                section = True
            if re.search(r"\bTrack\s+B\b|\bworkshop\b|\b(?:TBD|to be decided|to be determined)\b", block, re.I):
                continue
            # Explicitly labelled Track A or a dedicated Track A section/page.
            if not (section or re.search(r"\bTrack\s+A\b", block, re.I)):
                continue
            for field in ("abstract", "submission", "notification", "cameraReady"):
                if not any(re.search(p, block, re.I) for p in LABEL_PATTERNS[field]):
                    continue
                if field == "submission" and re.search(r"abstract|camera.ready|final\s+submission", block, re.I):
                    continue
                dates = extract_dates(block, year, {year})
                if len(dates) == 1:
                    candidate.values[field] = iso(dates[0])
                    candidate.source_url = result.url
                    candidate.official_url = result.url
        if not candidate.official_url or candidate.official_url == conf["seriesHomepage"]:
            candidate.official_url = result.url
    for field in candidate.values:
        candidate.confidence[field] = 0.93
    return candidate if candidate.values or candidate.location else None

'''

def encode(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2) + '\n'

def main():
    config = json.loads(CONFIG.read_text(encoding='utf-8'))
    data = json.loads(DATA.read_text(encoding='utf-8'))
    source = UPDATER.read_text(encoding='utf-8')
    if 'ICALP_TRACK_A_SUPPORT_v1' not in source:
        anchor = 'def run(args: argparse.Namespace) -> int:'
        old = '''                official_result = discover_official_page(
                    client, conference, conf, year, wiki.official_url if wiki else None
                )
                official = parse_official_page(official_result, conf, year) if official_result else None
                candidate = merge_candidates(wiki, official)'''
        new = '''                if conf["acronym"] == "ICALP":
                    candidate = icalp_track_a_candidate(client, conference, conf, year, wiki)
                else:
                    official_result = discover_official_page(
                        client, conference, conf, year, wiki.official_url if wiki else None
                    )
                    official = parse_official_page(official_result, conf, year) if official_result else None
                    candidate = merge_candidates(wiki, official)'''
        if source.count(anchor) != 1 or source.count(old) != 1:
            raise SystemExit('Updater structure differs from expected. No files changed.')
        source = source.replace(anchor, HELPER + '\n' + anchor, 1).replace(old, new, 1)
    compile(source, str(UPDATER), 'exec')
    if not any(x['acronym'].upper() == 'ICALP' for x in config['conferences']):
        config['conferences'].append(CONF)
    if not any(x['acronym'].upper() == 'ICALP' for x in data['conferences']):
        data['conferences'].append(SEED)
    # Do not replace any other conference's existing data, or alter its update date.
    CONFIG.write_text(encode(config), encoding='utf-8')
    DATA.write_text(encode(data), encoding='utf-8')
    JS.write_text('window.CONFERENCE_DATA = ' + encode(data).rstrip() + ';\n', encoding='utf-8')
    UPDATER.write_text(source, encoding='utf-8')
    print(f'ICALP added: {len(data["conferences"])} conferences. Existing entries preserved.')
    print('Changed files: conference_sources.json, data.json, data.js, scripts/update_conferences.py')

if __name__ == '__main__':
    main()
