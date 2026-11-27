"""
EA Sports FC 27 player ratings (overall, potential, transfer value), live,
across all leagues -- players move clubs/leagues, so ratings are looked up
wherever a player currently is, not restricted to the Premier League.

Not sourced from EA's own site or sofifa.com/futwiz.com directly -- those
disallow ClaudeBot in robots.txt. EA's public drop-api
(https://drop-api.ea.com/rating/ea-sports-fc) still serves the previous
generation (FC25 portraits, ~17.8k players) as of 2026-11-27, so it is
not the current game. This pulls a community-maintained FC 27 CSV on
GitHub (LakshmiKanth11/EA_FC_ANALYSIS, itself from EA's ratings dump:
19,789 players, edition=fc27, snapshot 2026-09-12). GitHub raw has no
bot restriction.

Always fetched live over plain HTTP -- nothing cached to disk here.

The module name is still fc26_ratings.py so existing imports keep working.
"""
import csv
import io
import unicodedata
import urllib.request
from datetime import date, datetime

# FC 27 dataset. Path has a literal space before DASHBOARD.
CSV_URL = (
    "https://raw.githubusercontent.com/LakshmiKanth11/EA_FC_ANALYSIS/main/"
    "EA_FC_PLAYERS_DATASET_AND_%20DASHBOARD/data/players.csv"
)

def _to_int(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def _to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _fold(s):
    """Strip accents/diacritics for matching: 'Konaté' -> 'konate'."""
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode("ascii").lower()


def _age_from_birthdate(raw):
    if not raw:
        return None
    raw = str(raw).strip()
    for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            born = datetime.strptime(raw[:10], fmt).date()
            today = date.today()
            return today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        except ValueError:
            continue
    return None


def _is_women(row):
    gender = row.get("gender") or ""
    if isinstance(gender, dict):
        gender = gender.get("label") or ""
    return _fold(str(gender)).startswith("women")


def _positions(row):
    """FC 27 uses position + alternate_positions. FC 26 used player_positions."""
    primary = (row.get("position") or row.get("player_positions") or "").replace(",", " ")
    alts = (row.get("alternate_positions") or "").replace(",", " ")
    tokens = [t.strip() for t in (primary + " " + alts).split() if t.strip()]
    seen = []
    for t in tokens:
        if t not in seen:
            seen.append(t)
    return ", ".join(seen)


def _overall(row):
    for key in ("overall_rating", "overall", "overallRating"):
        v = _to_float(row.get(key))
        if v is not None:
            return v
    return None


def _last_name_tokens(row, full_name, short_name):
    tokens = set()
    legal = (row.get("last_name") or "").strip()
    if legal:
        tokens.add(_fold(legal.split()[-1]))
        for tok in legal.replace("-", " ").split():
            if len(tok) >= 3:
                tokens.add(_fold(tok))
    if full_name:
        tokens.add(_fold(full_name.split()[-1]))
    if short_name:
        tokens.add(_fold(short_name.split()[-1]))
    return {t for t in tokens if t}


def fetch_all_players():
    """List of {last_names, full_name, overall, potential, value_eur, club,
    positions} for every men's player in the live FC 27 dataset, any league.
    Women's Football is dropped so those surnames cannot steal an EPL match."""
    req = urllib.request.Request(CSV_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read().decode("utf-8")
    reader = csv.DictReader(io.StringIO(data))
    players = []
    for row in reader:
        if _is_women(row):
            continue
        overall = _overall(row)
        if overall is None:
            continue
        first = (row.get("first_name") or "").strip()
        last = (row.get("last_name") or "").strip()
        common = (row.get("common_name") or "").strip()
        short_name = common or (row.get("short_name") or "").strip() or f"{first} {last}".strip()
        full_name = (row.get("long_name") or "").strip() or f"{first} {last}".strip() or short_name
        if not full_name:
            continue
        last_names = _last_name_tokens(row, full_name, short_name)
        if not last_names:
            continue
        players.append({
            "last_names": last_names,
            "full_name": full_name,
            "short_name": short_name,
            "overall": overall,
            "potential": _to_float(row.get("potential")),
            "value_eur": _to_float(row.get("value_eur")),
            "club": row.get("club") or row.get("club_name") or "",
            "positions": _positions(row),
            "age": _to_int(row.get("age")) or _age_from_birthdate(row.get("birthdate")),
            "height_cm": _to_int(row.get("height_cm") or row.get("height")),
            "weight_kg": _to_int(row.get("weight_kg") or row.get("weight")),
            "pace": _to_float(row.get("pace")),
        })
    return players


def build_lookup(players):
    """last name (lower) -> list of candidate player dicts."""
    lookup = {}
    for p in players:
        for last_name in p["last_names"]:
            lookup.setdefault(last_name, []).append(p)
    return lookup


def match(lookup, last_name, first_initial=None, club_hint=None):
    """Resolve a last name to a single player dict, disambiguating
    same-surname players by first initial and then (if still ambiguous --
    common once the lookup spans every league, not just one) by club name.
    Returns None if there's no match. If the surname is still shared after
    first-initial and club hints, returns the highest-rated candidate."""
    candidates = lookup.get(_fold(last_name))
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]
    if first_initial:
        candidates = [c for c in candidates if _fold(c["short_name"].strip()[:1]) == _fold(first_initial)
                      or _fold(c["full_name"].strip()[:1]) == _fold(first_initial)] or candidates
        if len(candidates) == 1:
            return candidates[0]
    if club_hint:
        narrowed = [c for c in candidates if _fold(club_hint) in _fold(c["club"]) or _fold(c["club"]) in _fold(club_hint)]
        if len(narrowed) == 1:
            return narrowed[0]
        if narrowed:
            candidates = narrowed
    # still ambiguous -- highest-rated candidate, so a lower-league
    # same-surname player does not beat the real one (Erling vs Markus Haaland).
    return max(candidates, key=lambda c: c["overall"])


if __name__ == "__main__":
    print(f"Fetching live FC 27 ratings from {CSV_URL} ...")
    players = fetch_all_players()
    print(f"Got {len(players)} men's players across all leagues.")
    lookup = build_lookup(players)
    dupes = {k: len(v) for k, v in lookup.items() if len(v) > 1}
    print(f"{len(dupes)} surnames shared by more than one player (need first-initial disambiguation).")
    haaland = match(lookup, "haaland")
    print(f"Sanity check -- Haaland overall: {haaland['overall'] if haaland else None} (FC 27 launch card is 91)")
