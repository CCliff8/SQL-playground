"""Generates datasets/marketing_growth.sql (PostgreSQL). Deterministic. Run: python3 generators/marketing_growth.py

Marketing & growth data of a small European scale-up selling project-management software to construction companies
(general contractors, specialty contractors, engineering firms, architects, developers). Window: 2025-07-01 .. 2026-11-20.
Everything is consistent (FKs enforced, timestamps in order, spend only while a campaign runs) with a few realistic traps.

Tables
  campaigns         one row per campaign (paid media, event, webinar, email, partner)
  ad_spend_daily    daily spend/impressions/clicks per campaign (events and webinars: one row on the start day, no clicks)
  companies         target accounts (several leads can belong to one company)
  leads             people who raised a hand; first-touch source_channel/campaign_id; funnel timestamps mql_at, sql_at
  web_sessions      tracked sessions of identified leads (journey before/after sign-up) + anonymous visitors (lead_id NULL)
  email_sends       sends of email campaigns to existing leads (opens, clicks, unsubscribes)
  opportunities     sales opportunities (stage, ARR amount, owner, lost reason)
  customers         won companies with plan, MRR, start and churn dates

Design notes / exercise ideas
 1. Spend, leads, CPL and CAC per channel and month (campaign_id NULL = organic/direct, no spend).
 2. Funnel conversion lead -> MQL -> SQL -> opportunity -> customer per channel, cohort by lead month.
 3. Traps: a campaign that spends but generates zero leads (Meta awareness); event rows have 0 clicks (CTR -> NULLIF);
    ~5% of paid-media leads lost their UTMs and show up as 'Direct' with campaign_id NULL; one LinkedIn campaign has a
    two-week gap with no spend rows (generate_series / gap detection); always-on campaigns have end_date and budget_eur NULL;
    ~15% of email clicks have no recorded open (image blocking); disqualified leads still count as leads.
 4. First vs last touch: leads.source_channel is first touch, the converting session (web_sessions.converted) is last touch.
 5. Account level: companies with several leads, opportunities that were lost and reopened, customers that churned.
 6. Payback: CAC vs MRR per channel; MRR by plan and size_band; churn by acquisition channel.
Timestamps are TIMESTAMP (UTC). Today in this dataset is 2026-11-20.
"""
import random, math, datetime as dt, calendar, unicodedata, re, os
random.seed(7)
START, TODAY = dt.date(2025, 7, 1), dt.date(2026, 11, 20)
NOW = dt.datetime(2026, 11, 20, 23, 59, 59)
DAYS = (TODAY - START).days + 1
D = lambda s: dt.date.fromisoformat(s)

def q(v):
    if v is None: return "NULL"
    if isinstance(v, bool): return "TRUE" if v else "FALSE"
    if isinstance(v, (int, float)): return repr(v) if isinstance(v, float) else str(v)
    if isinstance(v, dt.datetime): return "'" + v.strftime("%Y-%m-%d %H:%M:%S") + "'"
    return "'" + str(v).replace("'", "''") + "'"
def ins(table, cols, rows, chunk=400):
    return "\n".join(f"INSERT INTO {table} ({', '.join(cols)}) VALUES\n" + ",\n".join("  (" + ", ".join(q(x) for x in r) + ")" for r in rows[i:i+chunk]) + ";"
                     for i in range(0, len(rows), chunk))
def poisson(l):
    L, k, p = math.exp(-l), 0, 1.0
    while True:
        p *= random.random()
        if p <= L: return k
        k += 1
def season(d):
    w = {5: .3, 6: .15}.get(d.weekday(), 1.0)
    if d.month == 8: w *= .65
    if (d.month == 12 and d.day >= 20) or (d.month == 1 and d.day <= 6): w *= .5
    return w
def at(d):
    h = int(random.triangular(7, 19, 11)); return dt.datetime(d.year, d.month, d.day, h, random.randint(0, 59), random.randint(0, 59))
def slug(s): return re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())
def wc(items, weights): return random.choices(items, weights)[0]

# ---------------------------------------------------------------- campaigns
camps = []   # dicts
def add(name, channel, ctype, objective, start, end, daily=None, cpc=None, ctr=None, cvr=None, q_=1.0, budget=None, size=None, gaps=(), n=0):
    camps.append(dict(id=len(camps) + 1, name=name, channel=channel, type=ctype, objective=objective, start=D(start), end=D(end) if end else None,
                      daily=daily, cpc=cpc, ctr=ctr, cvr=cvr, q=q_, budget=budget, size=size or channel, gaps=[(D(a), D(b)) for a, b in gaps], n=n))
# paid media: always-on ones have end NULL
add("GA | Brand | EU", "Google Ads", "paid_media", "brand", "2025-07-01", None, 25, .9, .12, .09, 1.3)
add("GA | Generic | Construction Management Software", "Google Ads", "paid_media", "lead_gen", "2025-07-01", None, 70, 3.9, .035, .035, 1.0)
add("GA | Competitor Conquesting", "Google Ads", "paid_media", "lead_gen", "2025-09-15", "2026-04-30", 30, 4.5, .025, .02, .8, budget=7000)
add("GA | Site Diary App (Italy)", "Google Ads", "paid_media", "lead_gen", "2026-02-01", None, 25, 1.6, .05, .05, 1.0)
add("LI | ABM General Contractors DACH", "LinkedIn Ads", "paid_media", "lead_gen", "2025-09-01", None, 90, 11, .0065, .06, 1.25, gaps=[("2026-08-10", "2026-08-24")])
add("LI | Lead Gen Form - Safety Checklist", "LinkedIn Ads", "paid_media", "lead_gen", "2025-10-01", "2026-03-31", 55, 8, .009, .14, .7, budget=10000)
add("LI | Retargeting Demo Page", "LinkedIn Ads", "paid_media", "retargeting", "2026-04-01", None, 40, 7, .01, .11, 1.3)
add("Meta | Retargeting Site Visitors", "Meta Ads", "paid_media", "retargeting", "2025-08-01", None, 20, .8, .012, .05, .9)
add("Meta | Prospecting Foremen", "Meta Ads", "paid_media", "lead_gen", "2025-08-15", "2026-07-31", 45, .55, .009, .012, .45, budget=15000)
add("Meta | Awareness Video", "Meta Ads", "paid_media", "awareness", "2026-08-01", "2026-09-30", 35, .4, .007, 0.0, .4, budget=2200)   # spends, no leads
add("G2 + Capterra Listing", "Review Sites", "paid_media", "lead_gen", "2025-07-01", None, 35, 6.5, .02, .10, .9)
# events (cost on the start day) and partners
for nm, s, e, cost, n in [("SAIE Bologna 2025", "2025-10-15", "2025-10-18", 18000, 120), ("BIM World Munich 2025", "2025-11-26", "2025-11-27", 9000, 70),
                          ("Digital Construction Week 2026", "2026-05-13", "2026-05-14", 14000, 90), ("SAIE Bologna 2026", "2026-10-14", "2026-10-17", 18000, 130)]:
    add(nm, "Trade Show", "event", "lead_gen", s, e, q_=1.1, budget=cost, n=n)
add("Partner | Architects Association Co-marketing", "Partner", "partner", "lead_gen", "2026-01-12", "2026-06-30", q_=1.3, budget=6000, n=60)
add("Partner | Equipment Rental Referral", "Partner", "partner", "lead_gen", "2026-03-02", None, q_=1.3, n=45)
# webinars: ~3rd Thursday each month
topics = ["BIM on site", "Cutting rework costs", "Digital site diary", "Subcontractor management", "Safety compliance", "Change orders without chaos",
          "Cash-flow for contractors", "Drone progress tracking", "Snag lists done right", "Tendering with data", "Scheduling in the real world",
          "Handover documentation", "Heat waves & site planning", "Winter works planning", "Procurement tips", "Quality control on tablets", "Year-end project review"]
for i, tp in enumerate(topics):
    y, m = divmod(6 + i, 12); y += 2025; m += 1
    d = dt.date(y, m, 1)
    while d.weekday() != 3: d += dt.timedelta(days=1)
    d += dt.timedelta(days=14)
    add(f"Webinar | {tp}", "Webinar", "webinar", "lead_gen", (d - dt.timedelta(days=21)).isoformat(), (d + dt.timedelta(days=14)).isoformat(), q_=.8,
        budget=800, n=random.randint(30, 80))
    camps[-1]["date"] = d
# email: monthly newsletter + a few promos (sent to existing leads)
for i in range(17):
    y, m = divmod(6 + i, 12); add(f"Email | Newsletter {2025 + y}-{m + 1:02d}", "Email", "email", "nurture", f"{2025 + y}-{m + 1:02d}-09", f"{2025 + y}-{m + 1:02d}-09", q_=1)
for nm, d in [("Email | Product Launch: Site Diary 2.0", "2025-10-07"), ("Email | Black Friday Annual Plan Offer", "2025-11-28"), ("Email | Spring Promo", "2026-03-18"),
              ("Email | Webinar Series Invite", "2026-06-04"), ("Email | Reactivation: Dormant Leads", "2026-09-22")]:
    add(nm, "Email", "email", "nurture", d, d, q_=1)
for c in camps:
    c["status"] = "active" if (c["end"] is None or c["end"] >= TODAY) else "ended"
    if c["name"].startswith("GA | Competitor") : c["status"] = "ended"
    if c["name"].startswith("LI | ABM"): c["status"] = "active"

# ---------------------------------------------------------------- spend + lead seeds
spend, seeds = [], []     # seeds: (datetime, channel, campaign|None)
for c in camps:
    if c["type"] == "paid_media":
        d = c["start"]
        while d <= min(c["end"] or TODAY, TODAY):
            if not any(a <= d <= b for a, b in c["gaps"]):
                s = c["daily"] * .6 * random.uniform(.8, 1.15) * (1 if d.weekday() < 5 else .85)
                cpc = c["cpc"] * (1 + .12 * (d - START).days / DAYS) * random.uniform(.9, 1.1)
                clicks = int(round(s / cpc)); clicks = max(0, int(clicks * (.55 + .45 * season(d))))
                imps = int(clicks / c["ctr"] * random.uniform(.9, 1.1))
                spend.append((d, c["id"], imps, clicks, round(s, 2)))
                for _ in range(sum(random.random() < c["cvr"] for _ in range(clicks))): seeds.append((at(d), c["channel"], c["id"]))
            d += dt.timedelta(days=1)
    elif c["type"] == "event":
        spend.append((c["start"], c["id"], 0, 0, float(c["budget"])))
        offs = list(range(12)); w = [30, 30, 15, 5, 5, 3, 3, 2, 2, 2, 2, 1]
        for _ in range(c["n"]): seeds.append((at(c["start"] + dt.timedelta(days=wc(offs, w))), c["channel"], c["id"]))
    elif c["type"] == "webinar":
        spend.append((c["start"], c["id"], 0, 0, float(c["budget"])))
        for _ in range(c["n"]):
            off = int(21 * random.random() ** .55) if random.random() < .88 else 21 + random.randint(0, 14)
            d = c["start"] + dt.timedelta(days=off)
            if d <= TODAY: seeds.append((at(d), c["channel"], c["id"]))
    elif c["type"] == "partner":
        end = min(c["end"] or TODAY, TODAY)
        if c["budget"]: spend.append((c["start"], c["id"], 0, 0, float(c["budget"])))
        for _ in range(c["n"]): seeds.append((at(c["start"] + dt.timedelta(days=random.randint(0, (end - c["start"]).days))), c["channel"], c["id"]))
# organic channels (no campaign), growing over time
ORG = {"Organic Search": (.8, 2.6), "Direct": (.4, .7), "Referral": (.25, .45), "Content": (.3, .8), "Social Organic": (.15, .3)}
for i in range(DAYS):
    d = START + dt.timedelta(days=i)
    for ch, (a, b) in ORG.items():
        for _ in range(poisson(.5 * (a + (b - a) * i / DAYS) * season(d))): seeds.append((at(d), ch, None))
seeds = [s for s in seeds if START <= s[0].date() and s[0] <= NOW]; seeds.sort(key=lambda s: s[0])
cmap = {c["id"]: c for c in camps}

# ---------------------------------------------------------------- companies & leads
COUNTRIES = [("Germany", .26), ("Italy", .24), ("France", .13), ("Spain", .1), ("United Kingdom", .12), ("Netherlands", .08), ("Austria", .07)]
TLD = {"Germany": "de", "Italy": "it", "France": "fr", "Spain": "es", "United Kingdom": "co.uk", "Netherlands": "nl", "Austria": "at"}
TYPES = ["General Contractor", "Specialty Contractor", "Civil Engineering", "Architecture", "Property Developer"]
TYPE_W = [.38, .27, .13, .12, .10]
SUR = {"Germany": ["Müller", "Schneider", "Fischer", "Weber", "Bauer", "Hoffmann", "Keller", "Brandt", "Vogel", "Richter", "Krause", "Lehmann"],
       "Italy": ["Rossi", "Bianchi", "Ferrari", "Romano", "Colombo", "Ricci", "Greco", "Bruno", "Gallo", "Conti", "Costa", "Fontana"],
       "France": ["Durand", "Lefèvre", "Moreau", "Laurent", "Simon", "Michel", "Girard", "Rousseau", "Fournier", "Mercier", "Blanc", "Garnier"],
       "Spain": ["García", "Fernández", "López", "Martínez", "Sánchez", "Pérez", "Gómez", "Ruiz", "Díaz", "Navarro", "Molina", "Ortega"],
       "United Kingdom": ["Hartley", "Whitmore", "Ashford", "Pemberton", "Caldwell", "Thornton", "Fairfax", "Holloway", "Sutton", "Ridley", "Barlow", "Harrington"],
       "Netherlands": ["De Vries", "Jansen", "Bakker", "Visser", "Smit", "Meijer", "Mulder", "Bos", "Vos", "Peters", "Dekker", "Kok"]}
SUR["Austria"] = SUR["Germany"]
FIRST = {"Germany": ["Lukas", "Jonas", "Anna", "Sabine", "Markus", "Katharina", "Stefan", "Julia"], "Italy": ["Marco", "Luca", "Giulia", "Francesca", "Andrea", "Paolo", "Chiara", "Matteo"],
         "France": ["Julien", "Camille", "Nicolas", "Élodie", "Thomas", "Sophie", "Antoine", "Claire"], "Spain": ["Javier", "Carmen", "Pablo", "Laura", "Miguel", "Lucía", "Diego", "Elena"],
         "United Kingdom": ["James", "Oliver", "Emma", "Charlotte", "Harry", "Sophie", "George", "Amelia"], "Netherlands": ["Daan", "Sanne", "Bram", "Lotte", "Joris", "Femke", "Thijs", "Noor"]}
FIRST["Austria"] = FIRST["Germany"]
WORD = {"Germany": ["Bau GmbH", "Hochbau GmbH", "Bauunternehmen GmbH"], "Italy": ["Costruzioni S.r.l.", "Edilizia S.p.A.", "Costruzioni S.p.A."],
        "France": ["Bâtiment SAS", "Construction SARL", "Travaux SA"], "Spain": ["Construcciones S.L.", "Obras y Proyectos S.A."],
        "United Kingdom": ["Construction Ltd", "Build & Civil Ltd", "Contractors Ltd"], "Netherlands": ["Bouw B.V.", "Aannemersbedrijf B.V."]}
WORD["Austria"] = WORD["Germany"]
SPEC = {"Germany": ["Elektrotechnik GmbH", "Haustechnik GmbH", "Dach & Fassade GmbH"], "Italy": ["Impianti S.r.l.", "Elettrica S.r.l.", "Coperture S.r.l."],
        "France": ["Électricité SARL", "Couverture SAS", "Génie Climatique SAS"], "Spain": ["Instalaciones S.L.", "Cubiertas S.L."],
        "United Kingdom": ["Electrical Ltd", "Roofing Ltd", "M&E Services Ltd"], "Netherlands": ["Installatie B.V.", "Dakwerken B.V."]}
SPEC["Austria"] = SPEC["Germany"]
ENG = {"Germany": ["Ingenieurbüro", "Tiefbau AG", "Ingenieure GmbH"], "Italy": ["Ingegneria S.r.l.", "Engineering S.p.A."], "France": ["Ingénierie SAS", "Bureau d'Études SARL"],
       "Spain": ["Ingeniería S.L.", "Ingenieros S.A."], "United Kingdom": ["Engineering Ltd", "Civils Ltd"], "Netherlands": ["Ingenieursbureau B.V.", "Civiel B.V."]}
ENG["Austria"] = ENG["Germany"]
ARCH = {"Germany": ["Architekten PartG mbB", "Architekten GmbH"], "Italy": ["Architetti Associati", "Studio di Architettura"], "France": ["Architectes SARL", "Atelier d'Architecture"],
        "Spain": ["Arquitectos S.L.P.", "Estudio de Arquitectura"], "United Kingdom": ["Architects LLP", "Architecture Ltd"], "Netherlands": ["Architecten B.V.", "Architectenbureau"]}
ARCH["Austria"] = ARCH["Germany"]
DEV = {"Germany": ["Immobilien GmbH", "Projektentwicklung GmbH"], "Italy": ["Sviluppo Immobiliare S.r.l.", "Immobiliare S.p.A."], "France": ["Promotion SAS", "Immobilier SA"],
       "Spain": ["Promociones S.L.", "Inmobiliaria S.A."], "United Kingdom": ["Developments Ltd", "Properties Ltd"], "Netherlands": ["Vastgoed B.V.", "Projectontwikkeling B.V."]}
DEV["Austria"] = DEV["Germany"]
WORDS = dict(zip(TYPES, [WORD, SPEC, ENG, ARCH, DEV]))
BANDS = ["1-10", "11-50", "51-200", "201-1000", "1000+"]
SIZE_W = {"default": [30, 32, 22, 12, 4], "LinkedIn Ads": [8, 25, 35, 25, 7], "Meta Ads": [55, 30, 10, 4, 1], "Review Sites": [20, 35, 28, 13, 4],
          "Trade Show": [10, 28, 32, 22, 8], "Referral": [20, 35, 28, 13, 4], "Webinar": [18, 32, 30, 16, 4], "Partner": [15, 30, 30, 18, 7]}
CHQ = {"Referral": 1.5, "Direct": 1.1, "Organic Search": 1.0, "Content": .7, "Social Organic": .6, "Google Ads": 1.0, "LinkedIn Ads": 1.2, "Meta Ads": .5,
       "Review Sites": .9, "Trade Show": 1.1, "Webinar": .8, "Partner": 1.3}
SZQ = dict(zip(BANDS, [.7, 1.0, 1.15, 1.2, 1.3]))
TITLES = ["Owner / CEO", "Managing Director", "Operations Manager", "Project Manager", "Site Manager", "BIM Manager", "Head of Digital", "CFO", "Procurement Manager", "Estimator"]
TITLE_W = [14, 10, 14, 24, 12, 7, 6, 4, 5, 4]
DQ = ["Student / job seeker", "Competitor", "Personal email", "Outside target market", "Duplicate contact"]
REPS = ["Giulia Ferri", "Markus Brandt", "Elena Costa", "Tom Hartley", "Sofia Navarro"]
PLANS = {"Starter": 149, "Growth": 449, "Scale": 1290, "Enterprise": 3200}
PLAN_W = {"1-10": [85, 15, 0, 0], "11-50": [15, 65, 20, 0], "51-200": [0, 30, 60, 10], "201-1000": [0, 0, 55, 45], "1000+": [0, 0, 20, 80]}
CYCLE = dict(zip(BANDS, [18, 32, 50, 75, 110]))
CHURN = dict(zip(BANDS, [.05, .035, .022, .012, .005]))
PAID = {"Google Ads", "LinkedIn Ads", "Meta Ads", "Review Sites"}

companies, leads, opps, customers = [], [], [], []
used_dom, used_name, used_mail = set(), set(), set()
free_from = {}   # company_id -> date from which a new opportunity may be opened
won = set()

def new_company(created, channel, cid_size):
    country = wc([c for c, _ in COUNTRIES], [w for _, w in COUNTRIES])
    typ = wc(TYPES, TYPE_W); band = wc(BANDS, SIZE_W.get(cid_size, SIZE_W["default"]))
    for _ in range(50):
        sur = random.choice(SUR[country]); w = random.choice(WORDS[typ][country]); name = f"{sur} {w}"
        if random.random() < .25: name = f"{sur} & {random.choice(SUR[country])} {w}"
        if name not in used_name: break
    else: name += f" {len(companies)}"
    used_name.add(name)
    dom = f"{slug(sur)}{slug(w.split()[0])}.{TLD[country]}"
    while dom in used_dom: dom = dom.replace(".", f"{random.randint(2, 99)}.", 1)
    used_dom.add(dom)
    c = dict(id=len(companies) + 1, name=name, domain=dom, type=typ, band=band, country=country, created=created.date())
    companies.append(c); return c

for t, ch, cid in seeds:
    camp = cmap.get(cid)
    dark = ch in PAID and random.random() < .05          # lost UTMs
    if random.random() < .22 and companies:
        c = random.choice(companies)
        if c["created"] >= t.date(): c = new_company(t, ch, camp["size"] if camp else ch)
    else: c = new_company(t, ch, camp["size"] if camp else ch)
    country = c["country"]; fn = random.choice(FIRST[country]); ln = random.choice(SUR[country])
    disq = None; chq = camp["q"] if camp else CHQ[ch]
    if random.random() < .06 + (.12 if (ch == "Meta Ads" or (camp and "Safety Checklist" in camp["name"])) else 0): disq = random.choice(DQ)
    email = f"{slug(fn)}.{slug(ln)}@" + ("gmail.com" if disq == "Personal email" else c["domain"])
    while email in used_mail: email = email.replace("@", f"{random.randint(2, 99)}@", 1)
    used_mail.add(email)
    lead = dict(id=len(leads) + 1, company=c["id"], email=email, fn=fn, ln=ln, title=wc(TITLES, TITLE_W), created=t,
                channel="Direct" if dark else ch, camp=None if (dark or ch in ORG) else cid, mql=None, sql=None, status="new", dq=disq, true_channel=ch)
    leads.append(lead)
    if disq: lead["status"] = "disqualified"; continue
    szq = SZQ[c["band"]]; k = chq * szq
    if random.random() < min(.9, .32 * k):
        lead["mql"] = t + dt.timedelta(days=min(21, random.expovariate(1 / 3)), hours=random.uniform(0, 6))
        if lead["mql"] > NOW: lead["mql"] = None; continue
        lead["status"] = "mql"
        if random.random() < min(.8, .42 * k):
            lead["sql"] = lead["mql"] + dt.timedelta(days=random.uniform(1, 10), hours=random.uniform(0, 6))
            if lead["sql"] > NOW: lead["sql"] = None; continue
            lead["status"] = "sql"
            if random.random() < .72 and c["id"] not in won:
                oc = lead["sql"] + dt.timedelta(days=random.uniform(0, 7), hours=random.uniform(0, 5))
                if oc > NOW or oc.date() < free_from.get(c["id"], START): continue
                plan = wc(list(PLANS), PLAN_W[c["band"]])
                mrr = round(PLANS[plan] * random.choice([1, 1, 1, .9, .85, 1.1]) * (random.uniform(.8, 1.8) if plan == "Enterprise" else 1), 2)
                o = dict(id=len(opps) + 1, company=c["id"], lead=lead["id"], created=oc, plan=plan, amount=round(mrr * 12, 2), rep=random.choice(REPS), closed=None, stage=None, reason=None)
                opps.append(o); lead["status"] = "opportunity"
                lag = max(5, random.lognormvariate(math.log(CYCLE[c["band"]]), .45)); cl = oc + dt.timedelta(days=lag)
                is_win = random.random() < min(.5, .27 * k)
                if cl > NOW:
                    age = (NOW - oc).days
                    o["stage"] = "Discovery" if age < 10 else "Demo" if age < 25 else "Proposal" if age < 45 else "Negotiation"
                    free_from[c["id"]] = TODAY + dt.timedelta(days=3650)
                else:
                    o["closed"] = cl
                    if is_win:
                        o["stage"] = "Closed Won"; won.add(c["id"]); lead["status"] = "customer"; free_from[c["id"]] = TODAY + dt.timedelta(days=3650)
                        sd = cl.date(); churn = None; m = 3
                        while sd + dt.timedelta(days=30 * m) <= TODAY:
                            if random.random() < CHURN[c["band"]]: churn = sd + dt.timedelta(days=30 * m + random.randint(0, 29)); break
                            m += 1
                        if churn and churn > TODAY: churn = None
                        customers.append(dict(id=len(customers) + 1, company=c["id"], opp=o["id"], plan=plan, mrr=mrr, start=sd, churn=churn, ch=lead["true_channel"]))
                    else:
                        o["stage"] = "Closed Lost"; o["reason"] = wc(["Price", "Chose competitor", "No budget / decision", "Went silent", "Missing integration"], [22, 28, 20, 22, 8])
                        free_from[c["id"]] = cl.date() + dt.timedelta(days=60)

# ---------------------------------------------------------------- web sessions
PAGES = {"Google Ads": ["/", "/pricing", "/features/site-management", "/compare/procore-alternative"], "LinkedIn Ads": ["/", "/features/bim-integration", "/demo"],
         "Meta Ads": ["/", "/features/site-management"], "Content": ["/ebooks/safety-checklist", "/blog/reduce-rework"], "Webinar": ["/webinars"], "Trade Show": ["/", "/demo"],
         "Organic Search": ["/blog/site-diary-template", "/blog/reduce-rework", "/features/site-management", "/"], "Review Sites": ["/pricing", "/"]}
sessions = []
def sess(lead_id, ts, ch, camp, conv, band=None, landing=None, mobile=.33):
    r = random.random(); dev = "mobile" if r < mobile else "tablet" if r < mobile + .05 else "desktop"
    pv = max(1, int(random.expovariate(1 / 3)) + (2 if conv else 0)); dur = int(pv * random.uniform(25, 110))
    sessions.append((len(sessions) + 1, lead_id, ts, ch, camp, landing or random.choice(PAGES.get(ch, ["/", "/pricing", "/blog/reduce-rework"])), dev, pv, dur, conv))
for l in leads:
    mob = .5 if l["true_channel"] == "Meta Ads" else .33
    n = wc([1, 2, 3, 4], [50, 28, 15, 7])
    if n == 1: sess(l["id"], l["created"] - dt.timedelta(seconds=random.randint(60, 600)), l["channel"], l["camp"], True, mobile=mob); continue
    first = l["created"] - dt.timedelta(days=random.uniform(1, 25))
    sess(l["id"], first, l["channel"], l["camp"], False, mobile=mob)
    mids = sorted(random.uniform(0, 1) for _ in range(n - 2))
    for m in mids: sess(l["id"], first + (l["created"] - first) * m, wc(["Direct", "Organic Search", "Email", "Social Organic"], [40, 30, 20, 10]), None, False, mobile=mob)
    last = wc(["same", "Direct", "Organic Search", "Email"], [20, 35, 25, 20])
    ch = l["channel"] if last == "same" else last
    sess(l["id"], l["created"] - dt.timedelta(seconds=random.randint(60, 600)), ch, l["camp"] if last == "same" else None, True, mobile=mob)
for l in leads:
    if l["mql"]:
        for _ in range(random.randint(1, 3)):
            ts = l["created"] + dt.timedelta(days=random.uniform(.2, 30))
            if ts <= NOW: sess(l["id"], ts, wc(["Direct", "Email"], [70, 30]), None, False, landing=random.choice(["/pricing", "/demo", "/features/site-management"]))
for _ in range(2500):
    d = START + dt.timedelta(days=random.randrange(DAYS)); ch = wc(["Organic Search", "Direct", "Google Ads", "LinkedIn Ads", "Meta Ads", "Social Organic", "Referral"], [38, 20, 16, 8, 10, 5, 3])
    cp = None
    if ch in PAID:
        act = [c["id"] for c in camps if c["channel"] == ch and c["start"] <= d <= (c["end"] or TODAY)]
        cp = random.choice(act) if act else None
        if not act: ch = "Direct"
    sess(None, at(d), ch, cp, False, mobile=.45)
sessions.sort(key=lambda s: s[2]); sessions = [(i + 1,) + s[1:] for i, s in enumerate(sessions)]

# ---------------------------------------------------------------- email sends
sends, unsub = [], set()
for c in sorted([c for c in camps if c["type"] == "email"], key=lambda c: c["start"]):
    ts0 = dt.datetime(c["start"].year, c["start"].month, c["start"].day, 8, 30)
    p = .2 if "Reactivation" in c["name"] else .09
    for l in leads:
        if l["created"] >= ts0 or l["status"] == "disqualified" or l["id"] in unsub or random.random() > p: continue
        bounced = random.random() < .02; eng = 1.5 if l["status"] in ("mql", "sql", "opportunity", "customer") else 1
        sent = ts0 + dt.timedelta(minutes=random.randint(0, 40)); op = cl = us = None
        if not bounced and random.random() < .38 * eng * (.7 if "Reactivation" in c["name"] else 1):
            op = sent + dt.timedelta(minutes=random.expovariate(1 / 240) + 1)
        if not bounced and random.random() < .045 * eng * (.5 if "Reactivation" in c["name"] else 1):
            cl = (op or sent) + dt.timedelta(minutes=random.uniform(1, 30))
            if op is not None and random.random() < .15: op = None      # click without a recorded open
        if not bounced and random.random() < .004: us = (cl or op or sent) + dt.timedelta(minutes=2); unsub.add(l["id"])
        sends.append((len(sends) + 1, c["id"], l["id"], sent, "bounced" if bounced else "delivered", op, cl, us))

# ---------------------------------------------------------------- output
lead_rows = [(l["id"], l["company"], l["email"], l["fn"], l["ln"], l["title"], l["created"], l["channel"], l["camp"], l["mql"] and l["mql"].replace(microsecond=0),
              l["sql"] and l["sql"].replace(microsecond=0), l["status"], l["dq"]) for l in leads]
fix = lambda x: x.replace(microsecond=0) if x else None
out = ["-- Marketing & growth of a construction-software scale-up. Generated by generators/marketing_growth.py", """
CREATE TABLE campaigns (
  campaign_id   INTEGER PRIMARY KEY,
  name          TEXT NOT NULL,
  channel       TEXT NOT NULL,
  campaign_type TEXT NOT NULL CHECK (campaign_type IN ('paid_media','event','webinar','email','partner')),
  objective     TEXT NOT NULL,
  start_date    DATE NOT NULL,
  end_date      DATE,
  budget_eur    NUMERIC(10,2),
  status        TEXT NOT NULL CHECK (status IN ('active','paused','ended'))
);
CREATE TABLE ad_spend_daily (
  spend_date  DATE NOT NULL,
  campaign_id INTEGER NOT NULL REFERENCES campaigns(campaign_id),
  impressions INTEGER NOT NULL,
  clicks      INTEGER NOT NULL,
  spend_eur   NUMERIC(10,2) NOT NULL,
  PRIMARY KEY (spend_date, campaign_id)
);
CREATE TABLE companies (
  company_id   INTEGER PRIMARY KEY,
  name         TEXT NOT NULL,
  domain       TEXT NOT NULL,
  segment      TEXT NOT NULL,
  size_band    TEXT NOT NULL CHECK (size_band IN ('1-10','11-50','51-200','201-1000','1000+')),
  country      TEXT NOT NULL,
  created_date DATE NOT NULL
);
CREATE TABLE leads (
  lead_id             INTEGER PRIMARY KEY,
  company_id          INTEGER NOT NULL REFERENCES companies(company_id),
  email               TEXT NOT NULL UNIQUE,
  first_name          TEXT NOT NULL,
  last_name           TEXT NOT NULL,
  job_title           TEXT,
  created_at          TIMESTAMP NOT NULL,
  source_channel      TEXT NOT NULL,
  campaign_id         INTEGER REFERENCES campaigns(campaign_id),
  mql_at              TIMESTAMP,
  sql_at              TIMESTAMP,
  status              TEXT NOT NULL CHECK (status IN ('new','mql','sql','opportunity','customer','disqualified')),
  disqualified_reason TEXT
);
CREATE TABLE web_sessions (
  session_id   INTEGER PRIMARY KEY,
  lead_id      INTEGER REFERENCES leads(lead_id),
  started_at   TIMESTAMP NOT NULL,
  channel      TEXT NOT NULL,
  campaign_id  INTEGER REFERENCES campaigns(campaign_id),
  landing_page TEXT NOT NULL,
  device       TEXT NOT NULL CHECK (device IN ('desktop','mobile','tablet')),
  pages_viewed INTEGER NOT NULL,
  duration_s   INTEGER NOT NULL,
  converted    BOOLEAN NOT NULL
);
CREATE TABLE email_sends (
  email_id        INTEGER PRIMARY KEY,
  campaign_id     INTEGER NOT NULL REFERENCES campaigns(campaign_id),
  lead_id         INTEGER NOT NULL REFERENCES leads(lead_id),
  sent_at         TIMESTAMP NOT NULL,
  status          TEXT NOT NULL CHECK (status IN ('delivered','bounced')),
  opened_at       TIMESTAMP,
  clicked_at      TIMESTAMP,
  unsubscribed_at TIMESTAMP
);
CREATE TABLE opportunities (
  opportunity_id INTEGER PRIMARY KEY,
  company_id     INTEGER NOT NULL REFERENCES companies(company_id),
  lead_id        INTEGER NOT NULL REFERENCES leads(lead_id),
  created_at     TIMESTAMP NOT NULL,
  stage          TEXT NOT NULL CHECK (stage IN ('Discovery','Demo','Proposal','Negotiation','Closed Won','Closed Lost')),
  amount_eur     NUMERIC(10,2) NOT NULL,
  owner          TEXT NOT NULL,
  closed_at      TIMESTAMP,
  lost_reason    TEXT
);
CREATE TABLE customers (
  customer_id    INTEGER PRIMARY KEY,
  company_id     INTEGER NOT NULL UNIQUE REFERENCES companies(company_id),
  opportunity_id INTEGER NOT NULL UNIQUE REFERENCES opportunities(opportunity_id),
  plan           TEXT NOT NULL CHECK (plan IN ('Starter','Growth','Scale','Enterprise')),
  mrr_eur        NUMERIC(10,2) NOT NULL,
  started_at     DATE NOT NULL,
  churned_at     DATE
);
""",
       ins("campaigns", ["campaign_id", "name", "channel", "campaign_type", "objective", "start_date", "end_date", "budget_eur", "status"],
           [(c["id"], c["name"], c["channel"], c["type"], c["objective"], c["start"].isoformat(), c["end"] and c["end"].isoformat(), c["budget"], c["status"]) for c in camps]),
       ins("ad_spend_daily", ["spend_date", "campaign_id", "impressions", "clicks", "spend_eur"], [(d.isoformat(), c, i, k, s) for d, c, i, k, s in sorted(spend, key=lambda r: (r[0], r[1]))]),
       ins("companies", ["company_id", "name", "domain", "segment", "size_band", "country", "created_date"], [(c["id"], c["name"], c["domain"], c["type"], c["band"], c["country"], c["created"].isoformat()) for c in companies]),
       ins("leads", ["lead_id", "company_id", "email", "first_name", "last_name", "job_title", "created_at", "source_channel", "campaign_id", "mql_at", "sql_at", "status", "disqualified_reason"],
           [(r[0], r[1], r[2], r[3], r[4], r[5], fix(r[6]), r[7], r[8], r[9], r[10], r[11], r[12]) for r in lead_rows]),
       ins("web_sessions", ["session_id", "lead_id", "started_at", "channel", "campaign_id", "landing_page", "device", "pages_viewed", "duration_s", "converted"], [(s[0], s[1], fix(s[2])) + s[3:] for s in sessions]),
       ins("email_sends", ["email_id", "campaign_id", "lead_id", "sent_at", "status", "opened_at", "clicked_at", "unsubscribed_at"], [(s[0], s[1], s[2], fix(s[3]), s[4], fix(s[5]), fix(s[6]), fix(s[7])) for s in sends]),
       ins("opportunities", ["opportunity_id", "company_id", "lead_id", "created_at", "stage", "amount_eur", "owner", "closed_at", "lost_reason"],
           [(o["id"], o["company"], o["lead"], fix(o["created"]), o["stage"], o["amount"], o["rep"], fix(o["closed"]), o["reason"]) for o in opps]),
       ins("customers", ["customer_id", "company_id", "opportunity_id", "plan", "mrr_eur", "started_at", "churned_at"],
           [(c["id"], c["company"], c["opp"], c["plan"], c["mrr"], c["start"].isoformat(), c["churn"] and c["churn"].isoformat()) for c in customers])]
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "datasets", "marketing_growth.sql")
open(path, "w").write("\n".join(out) + "\n")
print({k: n for k, n in [("campaigns", len(camps)), ("ad_spend", len(spend)), ("companies", len(companies)), ("leads", len(leads)), ("sessions", len(sessions)),
                          ("emails", len(sends)), ("opps", len(opps)), ("customers", len(customers))]})
