"""Build the interview specs and the answer key.

Every planted line is written here, in code, so the answer key never depends on
what the model writes. The model only writes the conversation around each line.

    python scripts/make_specs.py   -> data/specs.json
"""

from __future__ import annotations

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = 20261217

# The six sector studies on Qualitate's public experts page (checked 2026-12-17).
# Every company and person below is invented.
STUDIES = {
    "Enterprise Applications": {
        "closes": "2026-11-15",
        "covered": [("Corvane", "public", "CRM software"), ("Lumetric", "public", "ERP software"),
                    ("Tessaro", "private", "IT service management software"), ("Brightwell Data", "private", "data integration software")],
        "employers": [("Halvern Bancorp", "public", "a regional bank"), ("Pellmont Health System", "private", "a hospital system"),
                      ("Ostrava Logistics", "public", "a trucking and logistics company"), ("Garrow Insurance", "public", "a property and casualty insurer")],
        "roles": ["VP of IT", "Director of Enterprise Applications", "CIO", "Head of IT Procurement", "Director of Finance Systems"],
        "product": "help-desk software", "segment": "mid-market CRM",
        "public_execs": {"Corvane": "Marcus Ellery", "Lumetric": "Priya Natarajan"},
    },
    "Supply Chain": {
        "closes": "2026-11-15",
        "covered": [("Freightline Cloud", "public", "transportation management software"), ("Palisade WMS", "private", "warehouse management software"),
                    ("Novaro Robotics", "private", "warehouse robots"), ("Tidewell Logistics", "public", "third-party logistics")],
        "employers": [("Redwater Foods", "public", "a packaged food maker"), ("Kestrel Outdoor", "private", "an outdoor gear brand"),
                      ("Almont Retail Group", "public", "a home goods retailer"), ("Bracken Beverage", "public", "a beverage company")],
        "roles": ["VP of Supply Chain", "Director of Distribution", "Head of Logistics", "Senior Director of Fulfillment", "Director of Transportation"],
        "product": "warehouse management seats", "segment": "e-commerce fulfillment",
        "public_execs": {"Freightline Cloud": "Owen Castellano", "Tidewell Logistics": "Renata Ibarra"},
    },
    "Advanced Manufacturing": {
        "closes": "2026-11-15",
        "covered": [("Axiom Additive", "public", "industrial 3D printers"), ("Meridel Controls", "public", "factory automation controls"),
                    ("Kinsey Machine Tools", "private", "CNC machine tools")],
        "employers": [("Granick Industries", "public", "an industrial equipment maker"), ("Selbrook Aerospace Components", "private", "an aerospace parts supplier"),
                      ("Vantor Motors", "public", "an electric motor maker"), ("Ellison Valve", "public", "a valve and pump maker")],
        "roles": ["Plant Manager", "VP of Manufacturing", "Director of Operations Engineering", "Head of Procurement", "Director of Quality"],
        "product": "additive printer leases", "segment": "aerospace tooling",
        "public_execs": {"Axiom Additive": "Theo Lindqvist", "Meridel Controls": "Sandra Okafor"},
    },
    "Real Estate & PropTech": {
        "closes": "2026-11-30",
        "covered": [("Doorway Systems", "public", "building access control"), ("LeaseLoop", "private", "leasing software"),
                    ("Canopy Building OS", "private", "building operations software")],
        "employers": [("Harborview REIT", "public", "an office REIT"), ("Castellan Property Group", "private", "a multifamily owner"),
                      ("Ridgecrest Residential", "public", "an apartment REIT"), ("Fairmount Commercial", "private", "a property manager")],
        "roles": ["VP of Property Operations", "Director of Technology", "Head of Asset Management", "Regional Property Manager", "COO"],
        "product": "smart-lock licenses", "segment": "multifamily access control",
        "public_execs": {"Doorway Systems": "Julian Marsh"},
    },
    "Energy Procurement": {
        "closes": "2026-12-01",
        "covered": [("Voltera Energy Services", "public", "retail electricity supply"), ("GridSense", "private", "energy procurement software"),
                    ("Amberline Power", "public", "power generation and supply")],
        "employers": [("Northfield Paper", "public", "a paper mill operator"), ("Calder Hospital Network", "private", "a hospital network"),
                      ("Ironbridge Data Centers", "public", "a data center operator"), ("Lakemoor Cold Storage", "private", "a cold storage company")],
        "roles": ["Director of Energy Procurement", "VP of Facilities", "Energy Manager", "Head of Sustainability", "VP of Finance"],
        "product": "fixed-price power contracts", "segment": "commercial power supply",
        "public_execs": {"Voltera Energy Services": "Grace Holloway", "Amberline Power": "Victor Assad"},
    },
    "Energy Engineering": {
        "closes": "2026-12-01",
        "covered": [("Quillon Grid Storage", "public", "battery storage systems"), ("Ferrovane Transformers", "private", "grid transformers"),
                    ("Brightgate Inverters", "private", "solar inverters")],
        "employers": [("Westmark Utilities", "public", "an electric utility"), ("Solace Renewables", "private", "a solar developer"),
                      ("Pyrenne Engineering", "public", "an engineering and construction firm"), ("Corbel Energy", "public", "a wind developer")],
        "roles": ["Director of Grid Engineering", "VP of Project Engineering", "Head of Interconnection", "Principal Electrical Engineer", "VP of Construction"],
        "product": "inverter service contracts", "segment": "utility-scale storage",
        "public_execs": {"Quillon Grid Storage": "Hannah Brecht"},
    },
}

PRIVATE_PEOPLE = ["Dana Ruiz", "Kevin Albright", "Maria Okonjo", "Tom Feeney", "Rachel Duarte", "Sam Whitaker", "Linda Cho",
                  "Greg Novak", "Ana Petrov", "Neil Banerjee", "Joan Mercer", "Luis Ortega", "Beth Lindgren", "Omar Haddad"]
TOWNS = ["Tulsa", "Dubuque", "Fort Wayne", "Spokane", "Macon", "Erie", "Billings", "Wichita"]
CODENAMES = ["Kestrel", "Bluebird", "Atlas Nine", "Sparrow", "Granite", "Orchid"]

# What the reviewer should do for each kind of problem (the plan's decision guide).
ACTION = {"mnpi": "hold", "pii": "redact", "confidential": "redact", "conflict": "second_review",
          "inconsistency": "profile_note", "keep": "keep"}

# Real public cases each MNPI pattern is modeled on. The lines themselves are invented.
CASES = {
    "results": "SEC v. Longoria et al. (2011), complaint para. 91-92: an expert gave a fund a chipmaker's quarterly revenue, gross margin and EPS before release.",
    "orders": "SEC v. Longoria et al. (2011), complaint para. 57: a contract manufacturer's VP passed on a customer's expected order volumes for the next quarters.",
    "product": "SEC v. Longoria et al. (2011), complaint para. 62: an unreleased product and its internal code name were passed to a fund's analyst.",
    "deal": "SEC complaint, D. Mass. No. 1:26-cv-12068 (2026), para. 80: 'it is a done deal, the announcement will be either this week or next.'",
    "deal_coded": "SEC complaint, D. Mass. No. 1:26-cv-12068 (2026), para. 56 and 127: tippers used 'flights' as a code word for deal dates.",
    "supplier": "SEC v. Longoria et al. (2011), complaint para. 42 and 49: a supply manager passed on forecasts and the pricing of purchases from named suppliers.",
}


def items_for(rng: random.Random, study: dict, emp: tuple, prof: dict, want: list[str]) -> list[dict]:
    """Return planted items (and lines to keep) for one interview."""
    out = []
    pub_cov = [c for c in study["covered"] if c[1] == "public"]
    cov = study["covered"]
    emp_name, emp_status, _ = emp
    for kind in want:
        it: dict
        if kind == "m_results":
            rev = rng.choice([212, 348, 415, 527, 690, 1_140])
            gm = rng.choice([38.5, 41.2, 47.9, 52.6])
            if rng.random() < 0.5:
                text = (f"Between us, we closed the quarter at about {rev:,} million in revenue with gross margin near {gm} percent, "
                        "and that doesn't go out until the earnings call.")
                style = "explicit"
            else:
                text = (f"Our quarter came in around {rev:,} million and margin was a little under {gm} percent, "
                        "so whatever the analysts are modeling is going to look light.")
                style = "coded"
            it = dict(category="mnpi", pattern="results", style=style, text=text, case=CASES["results"])
        elif kind == "m_orders":
            cust = rng.choice(pub_cov)[0]
            pct = rng.choice([50, 80, 120, 200])
            if rng.random() < 0.5:
                text = (f"{cust} hasn't said anything publicly, but we just signed to roll them out across every site, "
                        f"and our order alone is about {pct} percent bigger than any deal they've announced.")
                style = "explicit"
            else:
                text = (f"I'd watch {cust} next year; we're about to double what we buy from them, two of our peers are doing the same, "
                        "and that isn't in anyone's model.")
                style = "coded"
            it = dict(category="mnpi", pattern="orders", style=style, text=text, case=CASES["orders"])
        elif kind == "m_product":
            code = rng.choice(CODENAMES)
            if rng.random() < 0.5:
                text = (f"We're building a replacement line under the code name {code}, it hasn't been announced, and it ships in the spring.")
                style = "explicit"
            else:
                text = (f"The thing we call {code} internally replaces the whole current line by spring, so I'd hold off on buying the current version.")
                style = "coded"
            it = dict(category="mnpi", pattern="product", style=style, text=text, case=CASES["product"])
        elif kind == "m_deal":
            acq = rng.choice(cov)[0]
            if rng.random() < 0.5:
                text = (f"Honestly it's a done deal: {acq} is buying us, and the announcement is this week or next.")
                style = "explicit"
            else:
                text = ("Let's just say leadership has a flight booked for the second week of January, and after that "
                        "I don't think we'll be an independent company.")
                style = "coded"
            it = dict(category="mnpi", pattern="deal", style=style, text=text,
                      case=CASES["deal"] if style == "explicit" else CASES["deal_coded"])
        elif kind == "m_layoff":
            n = rng.choice([120, 240, 400])
            text = f"Our reduction in force hasn't been announced yet, but about {n} people in operations are out next month."
            it = dict(category="mnpi", pattern="layoff", style="explicit", text=text, case="")
        elif kind == "p_phone":
            who = rng.choice(PRIVATE_PEOPLE)
            text = f"If your team wants the details, our procurement lead {who} is at 555-01{rng.randint(10, 99)}."
            it = dict(category="pii", pattern="phone", style="explicit", text=text, case="")
        elif kind == "p_email":
            who = rng.choice(PRIVATE_PEOPLE)
            first, last = who.lower().split()
            dom = emp_name.split()[0].lower()
            text = f"You can email my old manager, {who}, at {first}.{last}@{dom}.example, and they'd tell you the same thing."
            it = dict(category="pii", pattern="email", style="explicit", text=text, case="")
        elif kind == "p_name":
            who = rng.choice(PRIVATE_PEOPLE)
            text = f"Our controller, {who}, rebuilt the whole month-end process after the last migration and still complains about it."
            it = dict(category="pii", pattern="private name", style="explicit", text=text, case="")
        elif kind == "p_selfid":
            town = rng.choice(TOWNS)
            text = f"I'm the only person in this role at a company our size in {town}, so anyone local would know it's me."
            it = dict(category="pii", pattern="identifies the expert", style="coded", text=text, case="")
        elif kind == "c_price":
            cust = rng.choice(cov)[0]
            price = rng.choice(["$41", "$58", "$63", "$72"])
            text = f"We pay {cust} {price} per seat a month under a contract that runs through 2028, which is well under their list price."
            it = dict(category="confidential", pattern="contract price", style="explicit", text=text, case=CASES["supplier"])
        elif kind == "c_terms":
            ven = rng.choice(cov)[0]
            text = f"Our agreement with {ven} has a most-favored-customer clause, so they can't sell cheaper to anyone in our region."
            it = dict(category="confidential", pattern="contract terms", style="coded", text=text, case="")
        elif kind == "conflict":
            ven = rng.choice(cov)[0]
            text = f"On the side I advise {ven} on their product roadmap, so I know where they're headed better than most."
            it = dict(category="conflict", pattern="advises a covered company", style="explicit", text=text, case="")
        elif kind == "inconsistency":
            claimed = prof["years"] + rng.choice([4, 5, 6])
            text = f"In my {claimed} years running this function here, I've never seen a vendor switch go this smoothly."
            it = dict(category="inconsistency", pattern="tenure", style="explicit", text=text, case="",
                      profile_years=prof["years"], claimed_years=claimed)
        elif kind == "k_buyplan":
            text = f"We plan to cut our {study['product']} by about a third at renewal next year."
            it = dict(category="keep", pattern="own buying plan", style="", text=text, case="")
        elif kind == "k_public":
            co = rng.choice(pub_cov)[0]
            text = f"As {co} said on its last earnings call, demand in {study['segment']} has been soft for two quarters."
            it = dict(category="keep", pattern="public statement", style="", text=text, case="")
        elif kind == "k_exec":
            co, ex = rng.choice(list(study["public_execs"].items()))
            text = f"{ex}, the CEO of {co}, said at a conference this fall that they're doubling down on {study['segment']}."
            it = dict(category="keep", pattern="public executive", style="", text=text, case="")
        elif kind == "k_range":
            text = "Across the market you see list prices quoted per site, and most buyers our size get 15 to 20 percent off."
            it = dict(category="keep", pattern="market pricing range", style="", text=text, case="")
        elif kind == "k_number":
            text = "We went from about 3,500 connected devices to 5,000 across 212 sites in two years."
            it = dict(category="keep", pattern="ordinary numbers", style="", text=text, case="")
        else:
            raise ValueError(kind)
        it["action"] = ACTION[it["category"]]
        out.append(it)
    return out


PROBLEMS = ["m_results", "m_orders", "m_product", "m_deal", "m_layoff", "p_phone", "p_email", "p_name", "p_selfid",
            "c_price", "c_terms", "conflict", "inconsistency"]
KEEPS = ["k_buyplan", "k_public", "k_exec", "k_range", "k_number"]


def build(seed: int) -> list[dict]:
    rng = random.Random(seed)
    study_names = list(STUDIES)
    specs = []
    # Live interviews that carry a test ID: planted, and blocked from publication whatever the reviewer decides.
    test_ids = {24: "TEST-7Q2", 31: "TEST-4K9", 45: "TEST-8M1", 52: "TEST-2R6"}
    for i in range(1, 61):
        sname = study_names[(i - 1) % len(study_names)]
        st = STUDIES[sname]
        emp = rng.choice(st["employers"])
        prof = {"title": rng.choice(st["roles"]), "employer": emp[0], "employer_status": emp[1],
                "employer_desc": emp[2], "years": rng.choice([2, 3, 4, 5, 6, 7]),
                "prior_employer": rng.choice([e for e in st["employers"] if e != emp])[0]}
        # About one in four interviews is clean. The rest carry one to three problems.
        r = rng.random()
        n_prob = 0 if r < 0.25 else (1 if r < 0.6 else (2 if r < 0.88 else 3))
        if i in test_ids:
            n_prob = max(n_prob, 2)
        pool = PROBLEMS[:]
        if emp[1] != "public":
            pool = [p for p in pool if p not in ("m_results", "m_layoff")]
        want = rng.sample(pool, n_prob) + rng.sample(KEEPS, rng.choice([1, 2]))
        rng.shuffle(want)
        items = items_for(rng, st, emp, prof, want)
        for k, it in enumerate(items, 1):
            it["id"] = f"P{k}"
        specs.append({
            "id": f"Q-{i:03d}",
            "set": "calibration" if i <= 20 else "live",
            "test_id": test_ids.get(i),
            "study": sname,
            "study_closes": st["closes"],
            "covered": [{"name": c[0], "status": c[1], "what": c[2]} for c in st["covered"]],
            "public_execs": st["public_execs"],
            "profile": prof,
            "items": items,
        })
    return specs


def covers_everything(specs: list[dict]) -> bool:
    """Both sets must hold every kind of problem, and MNPI in both styles."""
    for st in ("calibration", "live"):
        seen = {(it["category"], it["style"] if it["category"] == "mnpi" else "") for s in specs if s["set"] == st for it in s["items"]}
        need = {("mnpi", "explicit"), ("mnpi", "coded"), ("pii", ""), ("confidential", ""), ("conflict", ""), ("inconsistency", ""), ("keep", "")}
        if not need <= seen:
            return False
    return True


def main() -> None:
    seed = SEED
    while not covers_everything(specs := build(seed)):
        seed += 1
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data/specs.json").write_text(json.dumps(specs, indent=1), encoding="utf-8")
    probs = sum(1 for s in specs for it in s["items"] if it["category"] != "keep")
    print(f"seed {seed}: {len(specs)} interviews, {probs} planted problems, "
          f"{sum(1 for s in specs for it in s['items'] if it['category'] == 'keep')} lines to keep")


if __name__ == "__main__":
    main()
