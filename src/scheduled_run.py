#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Wrapper for the Windows Task Scheduler jobs (set up 17 August 2026).

Runs one step of the daily routine, captures everything it printed, and writes
the result to two places:

  logs/automation-YYYY-MM.log   locally, full output, for reading back
  automation_log.json           on GitHub, last 60 runs, compact

The GitHub copy is what matters: it is the only part a fresh chat session can
read without access to this machine, so that's where the morning check looks.

Why a wrapper instead of scheduling the scripts directly: a scheduled task that
fails silently is worse than no scheduled task at all. This records the exit
code and the last lines of output for every run, including crashes, so a failed
night is visible the next morning instead of showing up as "the numbers look
odd".

Usage (called by Task Scheduler, not by hand):
    python src/scheduled_run.py morning|probe_start|probe_check|sync|selftest
"""
import os
import sys
import json
import base64
import subprocess
from datetime import datetime, date
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent.parent
load_dotenv(BASE / ".env")

GITHUB_REPO = os.getenv("GITHUB_REPO")
LOG_DIR = BASE / "logs"
MAX_ENTRIES = 60

# Each task is (script, args). Kept here rather than in the scheduled task
# itself so the schedule never has to be re-registered when a command changes.
TASKS = {
    "morning":     ("match_prices.py", []),
    # Optimize mode since 1 Sept: read every competitor's price from the
    # price-overview page and move each frozen article to just under its
    # cheapest rival. Replaces both the old probe (jump to full price, 90-min
    # wait, revert on failure) and the brief step experiment - we can now SEE
    # the competitor instead of guessing, so probe_check has nothing left to
    # do on these and simply reports "no probes in progress".
    # Limit raised 40 -> 200 on 3 Sept: optimize sorts on headroom to the
    # full price, and with 143 frozen articles the same 40 (the dear ones
    # where we already sit above the competitor, so the rule does nothing)
    # filled the daily slice every day. The 9 articles the rule COULD raise
    # sat at ranks 42-92 and were never reached ("0 verhoogd" for days).
    # 200 covers the whole frozen list; ~2.5 min instead of 44 s.
    "probe_start": ("probe_recovery.py", ["optimize", "200"]),
    "probe_check": ("probe_recovery.py", ["check"]),
    "sync":        ("sync_buybox.py", []),
}


def github_headers():
    return {"Authorization": f"Bearer {os.getenv('GITHUB_TOKEN')}",
            "Accept": "application/vnd.github+json"}


def push_log_entry(entry):
    """Append one entry to automation_log.json on GitHub, keeping the last MAX_ENTRIES."""
    api_url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/automation_log.json"
    headers = github_headers()
    try:
        r = requests.get(api_url, headers=headers, timeout=20)
        if r.status_code == 200:
            sha = r.json()["sha"]
            entries = json.loads(base64.b64decode(r.json()["content"]))
            if not isinstance(entries, list):
                entries = []
        else:
            sha, entries = None, []

        entries.append(entry)
        entries = entries[-MAX_ENTRIES:]

        payload = {
            "message": f"Automation log: {entry['task']} {entry['result']}",
            "content": base64.b64encode(
                json.dumps(entries, indent=2).encode("utf-8")).decode("utf-8"),
        }
        if sha:
            payload["sha"] = sha
        put = requests.put(api_url, headers=headers, json=payload, timeout=30)
        return put.status_code in (200, 201)
    except Exception as exc:
        # Never let logging failure mask the actual run - the local log still has it.
        print(f"[LOG] Could not push automation_log.json: {exc}")
        return False


def normalize_dated_csv():
    """
    Before the morning run: if Peter's upload landed under a DATED name
    (bol.com's download is called e.g. 20260820_bolcom_productinformatie.csv,
    seen 20 Aug), copy its content to the canonical name and remove the dated
    file. Without this the morning run silently reprices yesterday's list -
    the worst kind of failure, because nothing errors.

    Only acts when the dated file is the most recent of the two, so re-running
    never overwrites a newer canonical upload with an older dated one.

    Returns log lines (prefixed [CSV]) so run() can prepend them to the
    captured output - prints from this wrapper itself never reach the log,
    only the subprocess output does.
    """
    import re
    headers = github_headers()
    base_api = f"https://api.github.com/repos/{GITHUB_REPO}/contents"
    try:
        listing = requests.get(base_api + "/", headers=headers, timeout=20).json()
        dated = [f["name"] for f in listing if isinstance(f, dict) and
                 re.fullmatch(r"\d{8}_bolcom_productinformatie\.csv", f.get("name", ""))]
        if not dated:
            return []
        dated.sort()
        name = dated[-1]

        def last_commit_date(path):
            r = requests.get(f"https://api.github.com/repos/{GITHUB_REPO}/commits",
                             headers=headers, params={"path": path, "per_page": 1}, timeout=20)
            return r.json()[0]["commit"]["author"]["date"]

        if last_commit_date(name) < last_commit_date("bolcom_productinformatie.csv"):
            return [f"[CSV] Dated file {name} is older than the canonical CSV - left alone"]

        src = requests.get(f"{base_api}/{name}", headers=headers, timeout=20).json()
        dst = requests.get(f"{base_api}/bolcom_productinformatie.csv", headers=headers, timeout=20).json()
        put = requests.put(f"{base_api}/bolcom_productinformatie.csv", headers=headers,
                           json={"message": f"Dagexport overgenomen uit {name}",
                                 "content": src["content"], "sha": dst["sha"]}, timeout=30)
        if put.status_code in (200, 201):
            requests.delete(f"{base_api}/{name}", headers=headers,
                            json={"message": f"Remove dated duplicate {name} (copied to canonical name)",
                                  "sha": src["sha"]}, timeout=30)
            return [f"[CSV] Upload onder gedateerde naam {name} overgezet naar bolcom_productinformatie.csv"]
        return [f"[CSV] Overzetten van {name} mislukt: status {put.status_code}"]
    except Exception as exc:
        # Never block the morning run over this - worst case it runs with
        # yesterday's list, which the log makes visible anyway.
        return [f"[CSV] normalize_dated_csv failed: {exc}"]


# Winkel-dicht-venster (23/9, zelfde opzet als NL). Beide bol.com-accounts
# staan sinds 23/9 UIT (B-Living-bestelling komt 24/9 binnen; met 4-8 dagen
# levertijd zou een nieuwe order een onhaalbare leverdatum krijgen). Ons
# aanbod staat dan niet op bol.com, dus: de sync zou ALLE bevroren artikelen
# als "koopblok kwijt" zien en in een keer ontdooien (-> reset naar vol ->
# stapjes naar de bodem), en optimize zou verhogen zonder koopblok. Beide
# taken worden in dit venster overgeslagen; de snelstart draait door (die
# verlaagt alleen en bevriest niets). T/m 25/9 omdat de pc daarna uit is
# (vakantie t/m 2/10). Gaat de pc toch aan terwijl de winkel nog uit staat:
# einddatum verlengen.
# Hergebruikt 21/12 (Peters ja): levertijd in bol NL+BE tijdelijk 4-8 dagen
# i.p.v. 3-5 (leverancier dicht met de feestdagen). Snellere verkopers pakken
# dan koopblokken; de sync zou die bevroren artikelen loslaten en ze zouden
# zakken terwijl ze met de trage levertijd toch niet winnen. Einddatum is een
# voorlopige verre datum: zodra Peter meldt dat de levertijd weer 3-5 is,
# TOT op de dag DAARNA zetten (bol wijst koopblokken pas na ~een dag opnieuw
# toe). Peter uploadt in die periode geen export.
# 22/12 laat: Peter meldt levertijd weer 3-5 -> TOT 23/12 (t/m), eerste
# optimize en sync weer op 24/12.
# 27/12 (Peters ja): levertijd weer 4-8 dagen rond oud en nieuw. Peter zet
# hem wo 30/12 terug op 3-5 -> TOT 31/12 (t/m), optimize en sync weer vanaf
# 1/1/2027. Zet hij hem later terug: TOT mee opschuiven.
WINKEL_DICHT_VAN = date(2026, 12, 28)
WINKEL_DICHT_TOT = date(2026, 12, 31)
WINKEL_DICHT_REDEN = "levertijd tijdelijk 4-8 dagen (oud en nieuw)"
WINKEL_DICHT_TAKEN = ("probe_start", "sync")


def run(task_name):
    if task_name == "selftest":
        entry = {
            "task": "selftest",
            "started": datetime.now().isoformat(timespec="seconds"),
            "duration_s": 0,
            "exit_code": 0,
            "result": "ok",
            "summary": ["selftest - scheduler reached the script"],
        }
        LOG_DIR.mkdir(exist_ok=True)
        with open(LOG_DIR / f"automation-{datetime.now():%Y-%m}.log", "a", encoding="utf-8") as fh:
            fh.write(f"\n{'='*70}\n{entry['started']}  SELFTEST ok\n")
        push_log_entry(entry)
        print("selftest ok")
        return 0

    if task_name not in TASKS:
        print(f"Unknown task: {task_name}. Choose from: {', '.join(TASKS)}, selftest")
        return 2

    csv_notes = normalize_dated_csv() if task_name == "morning" else []

    script, args = TASKS[task_name]
    started = datetime.now()

    if task_name in WINKEL_DICHT_TAKEN and WINKEL_DICHT_VAN <= started.date() <= WINKEL_DICHT_TOT:
        regel = (f"[WINKEL DICHT] {task_name} overgeslagen: pauze vanaf {WINKEL_DICHT_VAN:%d-%m} "
                 f"({WINKEL_DICHT_REDEN}) - sync zou bevroren artikelen ontdooien, optimize zou "
                 f"verhogen zonder zeker koopblok. Bevroren prijzen blijven staan.")
        entry = {"task": task_name, "started": started.isoformat(timespec="seconds"), "duration_s": 0,
                 "exit_code": 0, "result": "ok", "summary": [regel]}
        LOG_DIR.mkdir(exist_ok=True)
        with open(LOG_DIR / f"automation-{started:%Y-%m}.log", "a", encoding="utf-8") as fh:
            fh.write(chr(10) + "=" * 70 + chr(10) + f"{entry['started']}  {task_name}  exit=0  0s" + chr(10)
                     + "=" * 70 + chr(10) + regel + chr(10))
        push_log_entry(entry)
        print(regel)
        return 0

    cmd = [sys.executable, str(BASE / "src" / script)] + args

    try:
        # CREATE_NO_WINDOW: the child must not open a console either. The
        # scheduler launches this wrapper via pythonw.exe (no window), but a
        # plain subprocess would still pop up a black window - which is exactly
        # what got closed on 20 Aug at 10:45, killing probe_start after 3 s
        # (exit 3221225786 = STATUS_CONTROL_C_EXIT, console closed).
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = subprocess.run(cmd, cwd=str(BASE), capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              timeout=45 * 60, creationflags=flags)
        output = (proc.stdout or "") + (proc.stderr or "")
        if csv_notes:
            output = "\n".join(csv_notes) + "\n" + output
        exit_code = proc.returncode
    except subprocess.TimeoutExpired:
        output = "TIMEOUT: script ran longer than 45 minutes and was killed"
        exit_code = -1
    except Exception as exc:
        output = f"CRASH: {exc}"
        exit_code = -2

    duration = int((datetime.now() - started).total_seconds())

    # Keep the lines that actually say something - the [MATCH]/[DONE]/[PROBE]
    # style result lines - so a fresh session can read the outcome without the
    # progress noise.
    interesting = [ln.strip() for ln in output.splitlines()
                   if ln.strip().startswith(("[CSV]", "[MATCH]", "[DONE]", "[PROBE]", "[KEPT]", "[VAKANTIE]", "[WINKEL DICHT]", "[FEED]", "[CACHE]",
                                             "[XML] B-Living", "[XML] Maken",
                                             "[REVERTED]", "[AUTO]", "[ERROR]", "[STOP]",
                                             "[GEWEIGERD]", "[LET OP]", "[AUDIT]", "[ABORT]",
                                             "[FLOOR]", "[WARN]", "TIMEOUT", "CRASH"))]

    entry = {
        "task": task_name,
        "started": started.isoformat(timespec="seconds"),
        "duration_s": duration,
        "exit_code": exit_code,
        "result": "ok" if exit_code == 0 else "FAILED",
        "summary": interesting[-25:],
    }

    LOG_DIR.mkdir(exist_ok=True)
    with open(LOG_DIR / f"automation-{started:%Y-%m}.log", "a", encoding="utf-8") as fh:
        fh.write(f"\n{'='*70}\n{entry['started']}  {task_name}  "
                 f"exit={exit_code}  {duration}s\n{'='*70}\n{output}\n")

    push_log_entry(entry)
    print(f"[{task_name}] exit={exit_code} in {duration}s")
    return exit_code


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    sys.exit(run(sys.argv[1]))
