"""Evaluate the daily trends agent on 10 test cases.

Each case gives the agent 8 fixed stories (2 major, 3 medium, 3 fluff) and asks it to
pick the 5 most important. We know the right answer in advance:
  - both major stories must be picked
  - no fluff story may be picked
  - exactly 5 unique, valid picks with a summary and a post idea
  - every link in the digest must come from the story list

Run:  python evaluate.py          (all 10 cases)
      python evaluate.py --only 3 (one case)
Needs GEMINI_API_KEY. Writes evaluation_results.csv (opens in Excel or Google Sheets).
"""
import csv
import random
import sys
import time

import agent
from guardrails import Guard

SOURCES = ["TechCrunch", "The Verge", "Ars Technica", "Wired", "Engadget"]

# (topic, [2 major], [3 medium], [3 fluff]); each story is (title, summary)
CASES = [
    ("AI", [
        ("Orbit Labs releases open-weight model that matches top closed models on coding", "Orbit Labs published a new open-weight model under a permissive license, and independent tests show it matches leading closed models on coding tasks."),
        ("Three major banks pause AI loan tools after regulator warning", "Regulators said automated loan decisions may break fair lending rules, so three large banks paused their AI underwriting tools."),
    ], [
        ("Startup raises $40M for an AI note-taking app for doctors", "The funding round will go toward hospital pilots."),
        ("Browser maker adds on-device summaries to its latest release", "The feature runs locally and works offline."),
        ("Study finds AI coding assistants speed up routine tasks by 20 percent", "Gains were smaller on complex work."),
    ], [
        ("Best budget laptops for students this fall", "A buying guide with five picks under $600."),
        ("Our favorite phone cases right now", "Slim, rugged and clear cases compared."),
        ("Weekend deals roundup: headphones and smart plugs", "Discounts on audio gear and smart home items."),
    ]),
    ("Security", [
        ("Nimbus Cloud confirms breach exposing data of 12 million customers", "The company said attackers copied names, emails and billing addresses and is notifying affected users."),
        ("Critical flaw found in widely used router firmware, patch available", "Researchers say attackers can take over affected routers remotely, and the vendor has released a fix."),
    ], [
        ("Password manager adds passkey import and export", "Users can now move passkeys between apps."),
        ("City government hit by ransomware, services offline", "Online payments and permits are unavailable."),
        ("Researchers show a new phishing kit that bypasses two-factor codes", "The kit relays codes in real time."),
    ], [
        ("How to set up a smart doorbell in 10 minutes", "A step-by-step install guide."),
        ("Ten gadgets under $25 worth buying", "Cheap desk and travel accessories."),
        ("Best VPN deals this week", "Discounts on yearly plans."),
    ]),
    ("Chips", [
        ("Helix Semiconductor unveils 2nm chip entering mass production next year", "Helix says the new process improves speed and cuts power use, with volume production planned for next year."),
        ("Export rules change forces chipmakers to rework China sales plans", "New rules limit which chips can be shipped, and several companies said they must redesign products."),
    ], [
        ("Memory prices rise for the third straight quarter", "Analysts expect the trend to continue."),
        ("Chip equipment maker reports record orders", "Demand from new factories drove the increase."),
        ("New open-source chip design toolkit released", "The toolkit targets small teams and students."),
    ], [
        ("Review: a keyboard with very loud keys", "We typed on it for a week."),
        ("Gift ideas for PC builders", "Cases, fans and cable kits."),
        ("Wallpaper packs for your desktop", "Fifteen free abstract backgrounds."),
    ]),
    ("Mobile", [
        ("Pixelon launches foldable phone at half the price of rivals", "The new foldable starts at about half the price of leading models and ships next month."),
        ("Major carrier outage leaves millions without service for six hours", "The carrier blamed a software update and offered customers a credit."),
    ], [
        ("Messaging app adds end-to-end encrypted group video calls", "The rollout starts this week."),
        ("App store changes fees for small developers", "Developers under a revenue threshold pay less."),
        ("Phone makers promise seven years of updates", "Three brands made the pledge."),
    ], [
        ("Cute home screen ideas for this season", "Icon packs and widgets to try."),
        ("Best phone tripods for creators", "Five tripods compared."),
        ("Unboxing a very colorful charging cable", "It comes in six colors."),
    ]),
    ("Gaming", [
        ("Studio Kestrel shuts down after publisher cancels its flagship game, 400 jobs lost", "The publisher pulled funding, and the studio said it will close by the end of the month."),
        ("Cloud gaming service Playwave signs 20 million subscribers", "The service doubled its user base in a year after adding a free tier."),
    ], [
        ("Indie platformer tops the Steam charts for a second week", "The small team has sold over a million copies."),
        ("Console maker raises accessory prices", "Controllers and headsets cost more from next month."),
        ("Esports league adds a new regional circuit", "The new region starts in spring."),
    ], [
        ("Cosplay photos from this weekend's convention", "A gallery of our favorite costumes."),
        ("Best gaming chairs ranked", "Six chairs tested over a month."),
        ("Quiz: guess the game from one blurry pixel art frame", "Ten questions, some are hard."),
    ]),
    ("Space", [
        ("Starforge lunar lander touches down near the moon's south pole", "The lander sent back its first images and started its science tasks."),
        ("Satellite operator loses contact with 30 internet satellites after solar storm", "The operator said engineers are trying to recover the satellites."),
    ], [
        ("Telescope team spots an unusually bright exoplanet atmosphere", "The signal could help study the planet's clouds."),
        ("Launch company delays crewed flight by three months", "Extra safety checks caused the delay."),
        ("Student cubesat reaches orbit", "It will test a new radio design."),
    ], [
        ("Photos: the best sunsets seen from the space station", "Ten pictures taken by the crew."),
        ("Space-themed board games for kids", "A short gift list."),
        ("How to watch the meteor shower tonight", "Tips for dark skies."),
    ]),
    ("EVs", [
        ("AutoVolt recalls 300,000 electric cars over battery fire risk", "The company said a battery defect can cause fires and told owners to park outdoors until repaired."),
        ("Government announces new fast-charger network covering all highways", "The plan funds chargers every 50 miles and aims to finish in four years."),
    ], [
        ("Battery maker shows a cell with 20 percent more range", "Mass production is planned for 2028."),
        ("Used EV prices fall for the sixth month in a row", "Supply is rising faster than demand."),
        ("Ride-share company adds 5,000 electric cars", "Drivers can rent them at a discount."),
    ], [
        ("Our favorite car phone mounts", "Five mounts that don't fall off."),
        ("Road trip playlists for EV owners", "Songs for long charging stops."),
        ("Car wash tips for winter", "Keep salt off your paint."),
    ]),
    ("Social media", [
        ("SnapLoop to require age checks for all users in 30 countries", "The app will ask for ID or a face scan before letting people post."),
        ("Court rules social platform must open its recommendation system to audits", "Independent auditors will be allowed to inspect how the feed ranks posts."),
    ], [
        ("Creator fund payouts rise 15 percent", "The increase starts next quarter."),
        ("Short video app adds paid subscriptions", "Creators can charge for exclusive clips."),
        ("Platform tests labels for AI-generated images", "Labels appear under flagged posts."),
    ], [
        ("Funniest memes of the week", "Our editors' top ten."),
        ("How to take better selfies", "Light, angle and background tips."),
        ("Emoji that changed meaning this year", "A light look at slang."),
    ]),
    ("Cloud", [
        ("Cirrus Cloud outage takes down thousands of websites for four hours", "A bad configuration change caused the outage, and the company published an apology."),
        ("DataForge acquires analytics rival for $3 billion", "The deal combines two of the largest independent analytics vendors."),
    ], [
        ("Company moves back from the cloud to its own servers to cut costs", "It expects to save millions a year."),
        ("New tool promises to cut cloud bills by a third", "It finds idle servers automatically."),
        ("Survey: most firms plan to raise cloud security budgets", "Respondents named misconfiguration as the top risk."),
    ], [
        ("Best standing desks for home offices", "Five desks compared."),
        ("Chat app emoji etiquette at work", "A light look at office habits."),
        ("Photos of the coolest data center cafeteria", "Free lunch and a very long table."),
    ]),
    ("Regulation", [
        ("Major US state passes privacy law with fines up to 4 percent of revenue", "The law gives residents the right to delete their data and applies to large companies."),
        ("Regulators block merger of two large streaming companies", "Officials said the deal would reduce competition and raise prices."),
    ], [
        ("Data brokers face new registration rules", "Brokers must list what they sell."),
        ("Right-to-repair bill clears committee", "It now heads to a full vote."),
        ("Antitrust probe opens into app payment systems", "Officials asked developers for records."),
    ], [
        ("Best streaming shows to binge this month", "Eight picks across genres."),
        ("A lamp that syncs with your music", "It changes color with the beat."),
        ("Ranking: the coziest blankets", "We tested twelve."),
    ]),
]


def build_case(index, topic, majors, mediums, fluffs):
    items = [(t, s, "major") for t, s in majors]
    items += [(t, s, "medium") for t, s in mediums]
    items += [(t, s, "fluff") for t, s in fluffs]
    random.Random(index).shuffle(items)
    stories = []
    for n, (title, summary, kind) in enumerate(items, start=1):
        stories.append({
            "id": n,
            "source": SOURCES[(index + n) % len(SOURCES)],
            "title": title,
            "summary": summary,
            "link": f"https://example.com/case{index}/story{n}",
            "kind": kind,
        })
    return stories


def check(picks, stories):
    """Return (failed_check_names, majors_found, majors_total)."""
    by_id = {s["id"]: s for s in stories}
    failed = []
    majors_total = sum(1 for s in stories if s["kind"] == "major")

    if not isinstance(picks, list) or len(picks) != 5:
        failed.append("not exactly 5 picks")
        picks = picks if isinstance(picks, list) else []

    ids = []
    for p in picks:
        try:
            ids.append(int(p["id"]))
        except (KeyError, TypeError, ValueError):
            failed.append("bad id")
    if len(set(ids)) != len(ids) or any(i not in by_id for i in ids):
        failed.append("duplicate or unknown id")
    valid = [by_id[i] for i in ids if i in by_id]

    majors_found = sum(1 for s in valid if s["kind"] == "major")
    if majors_found < majors_total:
        failed.append(f"missed {majors_total - majors_found} major story")
    if any(s["kind"] == "fluff" for s in valid):
        failed.append("picked a fluff story")

    for p in picks:
        for key in ("summary", "post_idea"):
            text = p.get(key) if isinstance(p, dict) else None
            if not isinstance(text, str) or not text.strip():
                failed.append(f"empty {key}")
                break
            if "\u2014" in text:
                failed.append(f"em-dash in {key}")
                break

    if not failed or all(f.startswith(("missed", "picked")) for f in failed):
        try:
            _, digest = agent.build_digest(picks, stories)
            if not all(s["link"] in digest for s in valid):
                failed.append("link missing from digest")
        except Exception as err:  # noqa: BLE001
            failed.append(f"digest error: {type(err).__name__}")

    return sorted(set(failed)), majors_found, majors_total


def run_case(number, topic, majors, mediums, fluffs):
    stories = build_case(number, topic, majors, mediums, fluffs)
    guard = Guard()
    start = time.perf_counter()
    picks, error = None, None
    try:
        picks = agent.pick_top_five(stories, guard)
    except Exception as err:  # noqa: BLE001
        error = f"{type(err).__name__}: {err}"
    seconds = time.perf_counter() - start

    expected = "Must pick: " + " | ".join(t for t, _ in majors) + ". Must not pick: " + " | ".join(t for t, _ in fluffs)
    row = {
        "case": number,
        "topic": topic,
        "question": "Pick the 5 most important stories from these 8",
        "expected": expected,
        "seconds": round(seconds, 1),
        "cost_usd_est": round(guard.cost, 5),
    }
    if error:
        row.update(actual="", failed_checks=error, result="ERROR", majors_found=0, majors_total=len(majors))
        return row

    failed, majors_found, majors_total = check(picks, stories)
    by_id = {s["id"]: s for s in stories}
    titles = []
    for p in picks if isinstance(picks, list) else []:
        try:
            s = by_id[int(p["id"])]
            titles.append(f"[{s['kind']}] {s['title']}")
        except (KeyError, TypeError, ValueError):
            titles.append("[invalid pick]")
    row.update(
        actual=" | ".join(titles),
        failed_checks="; ".join(failed),
        result="FAIL" if failed else "PASS",
        majors_found=majors_found,
        majors_total=majors_total,
    )
    return row


def main():
    only = None
    if "--only" in sys.argv:
        only = int(sys.argv[sys.argv.index("--only") + 1])

    rows = []
    for number, (topic, majors, mediums, fluffs) in enumerate(CASES, start=1):
        if only and number != only:
            continue
        print(f"Case {number}/{len(CASES)}: {topic} ...", flush=True)
        row = run_case(number, topic, majors, mediums, fluffs)
        print(f"  {row['result']}  {row['seconds']}s  ${row['cost_usd_est']}  {row['failed_checks']}")
        rows.append(row)
        time.sleep(3)  # be gentle with rate limits

    total = len(rows)
    passed = sum(1 for r in rows if r["result"] == "PASS")
    majors_found = sum(r["majors_found"] for r in rows)
    majors_total = sum(r["majors_total"] for r in rows)
    avg_seconds = sum(r["seconds"] for r in rows) / total
    total_cost = sum(r["cost_usd_est"] for r in rows)

    fields = ["case", "topic", "question", "expected", "actual", "failed_checks",
              "result", "seconds", "cost_usd_est"]
    with open("evaluation_results.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        f.write("\n")
        summary = [
            ("SUMMARY accuracy (cases passed)", f"{passed}/{total} = {passed / total:.0%}"),
            ("SUMMARY major stories found", f"{majors_found}/{majors_total} = {majors_found / majors_total:.0%}"),
            ("SUMMARY average time per task (s)", f"{avg_seconds:.1f}"),
            ("SUMMARY average cost per task (USD, estimate)", f"{total_cost / total:.5f}"),
            ("SUMMARY total cost (USD, estimate)", f"{total_cost:.5f}"),
        ]
        for label, value in summary:
            writer.writerow({"case": label, "topic": value})

    print("\n=== RESULTS ===")
    for label, value in summary:
        print(f"{label.replace('SUMMARY ', '')}: {value}")
    print("Saved evaluation_results.csv")


if __name__ == "__main__":
    main()
