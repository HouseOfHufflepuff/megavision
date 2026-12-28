"""
Live Fantrax data for the Mega league -- standings and per-player fantasy
points for every team's roster, pulled straight from Fantrax's internal API
using the browser's own logged-in session (via browser_cookie3, same
approach used for Google Sheets access). Nothing is cached to disk; every
call hits Fantrax fresh.

Used to compute the real "Fan Formula" (see common.py's
compute_fan_formula): the Standings component needs Fantrax's live rank,
and the Top XI / MBP components need real per-player fantasy points across
every team's roster.
"""
import browser_cookie3
import requests

# "908prhw8mdor759p" (the old value here) is "Mega 25-26 Fantasy Soccer Lg"
# -- LAST season, not this one. It was used for this entire site by mistake
# (schedule AND standings/rosters/Fan Formula all pulled from the wrong
# league) until caught and corrected. "9rv5verjmrz6rjuo" is the real
# "Mega 26-27 Fantasy Soccer Lg" (2026-08-21 to 2027-05-30) -- confirmed
# directly against https://www.fantrax.com/fantasy/league/9rv5verjmrz6rjuo
LEAGUE_ID = "9rv5verjmrz6rjuo"

# our team code -> Fantrax team ID, cross-referenced by team NAME against
# this league's own getLeagueInfo (team IDs are a completely different
# format/value from the old 25-26 league, not reusable). This league also
# has 12 "Juniors" reserve-squad teams (e.g. "HUFF Juniors") which are
# intentionally NOT in this map -- they're a separate bracket, not one of
# our 12 real teams, and Fantrax's own scoring period 1 is entirely
# Juniors-vs-Juniors games (see fetch_schedule).
FANTRAX_TEAM_ID = {
    "FAV": "23hm85gemrz6rjx5",
    "POW": "d01w4imsmrz6rjx5",
    "CRG": "4dgc8wkkmrz6rjx5",
    "DU": "2y4shiaemrz6rjx5",
    "HUF": "c2qvgb1omrz6rjx5",
    "NAC": "rb3j7yppmrz6rjx5",
    "QFC": "npzdfihcmrz6rjx5",
    "REN": "pf3vvmrcmrz6rjx5",
    "BHB": "y6h220iwmrz6rjx5",
    "TTS": "smzr62sgmrz6rjx5",
    "WTF": "8toaz9ikmrz6rjx5",
    "ASS": "kc8p9g8gmrz6rjx5",
}

# this league's 12 "Juniors" reserve-squad teams, one per real team, each
# its own separate Fantrax roster -- NOT a naming pattern off FANTRAX_TEAM_ID
# (e.g. "5th Ave Juniors" vs "5th Ave Argyle", "THOT Juniors" vs
# "Thottenham Thotspur"), so hardcoded by hand from getLeagueInfo's
# teamInfo, same as FANTRAX_TEAM_ID. For Best 11 purposes a Jr-owned player
# counts as owned by the Sr team -- see ALL_TEAM_ID_TO_CODE.
JUNIOR_TEAM_ID = {
    "FAV": "ejw2j4f3mrz6rjx5",
    "POW": "84c87qbdmrz6rjx5",
    "CRG": "rfot8g91mrz6rjx5",
    "DU": "7lc80yhamrz6rjx5",
    "HUF": "797y7t21mrz6rjx5",
    "NAC": "iv6z1sxgmrz6rjx4",
    "QFC": "9oyrf4i2mrz6rjx5",
    "REN": "7zzbwoaamrz6rjx5",
    "BHB": "lbngvz1imrz6rjx5",
    "TTS": "tp4p1lgamrz6rjx5",
    "WTF": "by2nv4otmrz6rjx5",
    "ASS": "yetxuljxmrz6rjx5",
}

# every Fantrax team id (Sr + Jr) -> our 12 codes, Jr treated as owned by Sr
ALL_TEAM_ID_TO_CODE = {v: k for k, v in FANTRAX_TEAM_ID.items()}
ALL_TEAM_ID_TO_CODE.update({v: k for k, v in JUNIOR_TEAM_ID.items()})

POSITION_MAP = {"701": "F", "702": "M", "703": "D", "704": "GK"}
POS_GROUP = {"F": "POS_701", "M": "POS_702", "D": "POS_703", "GK": "POS_704"}

# league formation for "Top XI"/"Best 11": 1 GK, 3 D, 4 M, 3 F (per the
# Rulez tab: "Starting formation is GK + top 10 outfield scorers")
FORMATION_SLOTS = {"GK": 1, "D": 3, "M": 4, "F": 3}

# Fantrax spells Brentford's short code differently from every other
# source in this codebase (FPL, FFS, our own CLUB_ALIASES tables all use
# "BRE"). Found 2026-09-11: this silently broke FFS-start matching for
# every Brentford player (ffs_scrape's club index is keyed "BRE", so a
# "BRF" lookup always missed, defaulting to "not starting" and getting
# crushed by rank_algo's start-certainty gate regardless of their real
# predicted-lineup status). Normalized at the read site so every caller of
# these fetch_* functions gets the same code everywhere else in the app.
CLUB_CODE_FIX = {"BRF": "BRE"}


def _club_code(scorer):
    raw = scorer.get("teamShortName", "")
    return CLUB_CODE_FIX.get(raw, raw)


def fetch_position_leaders(sess, pos, limit=10):
    """Top-scoring owned (ALL_TAKEN) players at `pos` ("GK"/"D"/"M"/"F"),
    ranked by fantasy points, straight off Fantrax's own player-stats page
    (the same data as
    fantasy/league/<id>/players;statusOrTeamFilter=ALL_TAKEN;positionOrGroup=POS_xxx)
    -- NOT reconstructed from roster pulls, so it matches exactly what's on
    that page. Each entry: name, real_club, team_code (Jr rosters folded
    into their Sr code), fpts."""
    body = {"msgs": [{"method": "getPlayerStats", "data": {
        "leagueId": LEAGUE_ID, "view": "STATS", "statusOrTeamFilter": "ALL_TAKEN",
        "positionOrGroup": POS_GROUP[pos], "maxResultsPerPage": limit, "pageNumber": 1,
    }}]}
    resp = sess.post("https://www.fantrax.com/fxpa/req", params={"leagueId": LEAGUE_ID}, json=body, timeout=30)
    resp.raise_for_status()
    data = resp.json()["responses"][0]["data"]
    out = []
    for row in data["statsTable"][:limit]:
        scorer = row["scorer"]
        team_cell = row["cells"][1]
        code = ALL_TEAM_ID_TO_CODE.get(team_cell.get("teamId"))
        try:
            fpts = float(row["cells"][6]["content"])
        except (KeyError, IndexError, TypeError, ValueError):
            fpts = 0.0
        out.append({
            "name": scorer["name"], "real_club": _club_code(scorer),
            "team_code": code, "team_owner_raw": team_cell.get("toolTip"), "fpts": fpts,
        })
    return out


def fetch_full_player_pool(sess, limit=400):
    """[{name, pos, club, code, ros_pct, fpts, fpg, games_started, injuries}]
    for every player Fantrax tracks at all 4 positions -- owned (ALL_TAKEN)
    and free agents (ALL_AVAILABLE) combined, season-to-date (only period 1
    has been played so far, so this doubles as "last week"). `code` is the
    owning Mega team if rostered, else None."""
    out = []
    for pos in POS_GROUP:
        for status in ("ALL_TAKEN", "ALL_AVAILABLE"):
            body = {"msgs": [{"method": "getPlayerStats", "data": {
                "leagueId": LEAGUE_ID, "view": "STATS", "statusOrTeamFilter": status,
                "positionOrGroup": POS_GROUP[pos], "maxResultsPerPage": limit, "pageNumber": 1,
            }}]}
            resp = sess.post("https://www.fantrax.com/fxpa/req", params={"leagueId": LEAGUE_ID}, json=body, timeout=30)
            data = resp.json()["responses"][0]["data"]
            for row in data["statsTable"]:
                scorer = row["scorer"]
                cells = row["cells"]
                team_cell = cells[1]
                try:
                    fpts = float(cells[6]["content"])
                except (KeyError, IndexError, TypeError, ValueError):
                    fpts = 0.0
                try:
                    fpg = float(cells[7]["content"])
                except (KeyError, IndexError, TypeError, ValueError):
                    fpg = 0.0
                try:
                    ros_pct = float(str(cells[8]["content"]).rstrip("%"))
                except (KeyError, IndexError, TypeError, ValueError):
                    ros_pct = None
                try:
                    games_started = int(cells[11]["content"])
                except (KeyError, IndexError, TypeError, ValueError):
                    games_started = 0
                injuries = [ic["tooltip"] for ic in (scorer.get("icons") or []) if ic.get("typeId") in INJURY_ICON_TYPE_IDS]
                out.append({
                    "name": scorer["name"], "pos": pos, "club": _club_code(scorer),
                    "code": ALL_TEAM_ID_TO_CODE.get(team_cell.get("teamId")),
                    "ros_pct": ros_pct, "fpts": fpts, "fpg": fpg,
                    "games_started": games_started, "injuries": injuries,
                })
    return out


def fetch_all_player_points(sess, limit=250):
    """{player_name: fpts} for every owned player league-wide, off the same
    player-stats endpoint as fetch_position_leaders. Season-to-date points
    earned by the PLAYER, independent of which of a team's two rosters
    (Sr/Jr) currently holds them -- unlike getTeamRosterInfo's per-roster
    "Fantasy Points" column, which only counts points scored while on that
    specific roster and reads 0 right after a Sr/Jr swap."""
    out = {}
    for pos in POS_GROUP:
        for p in fetch_position_leaders(sess, pos, limit=limit):
            out[p["name"]] = p["fpts"]
    return out


def _session():
    cj = browser_cookie3.chrome(domain_name="fantrax.com")
    sess = requests.Session()
    sess.cookies.update(cj)
    sess.headers.update({"User-Agent": "Mozilla/5.0"})
    return sess


def _post(sess, method, **data):
    body = {"msgs": [{"method": method, "data": {"leagueId": LEAGUE_ID, **data}}]}
    resp = sess.post("https://www.fantrax.com/fxpa/req", params={"leagueId": LEAGUE_ID}, json=body, timeout=20)
    resp.raise_for_status()
    return resp.json()["responses"][0]["data"]


def _public_json(sess, path):
    """Public fxea GET. Fantrax now answers these with an API-key error
    object instead of the old list/dict, so callers fall back to the
    logged-in fxpa POST."""
    resp = sess.get(f"https://www.fantrax.com/fxea/general/{path}", params={"leagueId": LEAGUE_ID}, timeout=20)
    resp.raise_for_status()
    payload = resp.json()
    if isinstance(payload, dict) and payload.get("error"):
        return None
    return payload


def _standings_rows(sess):
    """Normalized standings rows from the public GET, or from the logged-in
    POST getStandings table when the public endpoint requires an API key."""
    payload = _public_json(sess, "getStandings")
    if isinstance(payload, list):
        return payload
    data = _post(sess, "getStandings")
    table = next(
        (t for t in data.get("tableList") or [] if (t.get("caption") or "") == "Standings"),
        None,
    )
    rows = []
    for row in (table or {}).get("rows") or []:
        fixed = row.get("fixedCells") or []
        cells = row.get("cells") or []
        team = fixed[1] if len(fixed) > 1 else {}
        def cell(i):
            return cells[i].get("content") if i < len(cells) else None
        rank_raw = fixed[0].get("content") if fixed else None
        try:
            rank = int(rank_raw)
        except (TypeError, ValueError):
            rank = rank_raw
        try:
            points = float(cell(3))
        except (TypeError, ValueError):
            points = cell(3)
        try:
            fpts = float(cell(5))
        except (TypeError, ValueError):
            fpts = cell(5)
        try:
            win_pct = float(cell(4)) if cell(4) not in (None, "") else None
            if isinstance(cell(4), str) and cell(4).startswith("."):
                win_pct = float("0" + cell(4))
        except (TypeError, ValueError):
            win_pct = cell(4)
        rows.append({
            "teamId": team.get("teamId"),
            "teamName": team.get("content"),
            "rank": rank,
            "points": points,
            "totalPointsFor": fpts,
            "winPercentage": win_pct,
        })
    return rows


def fetch_standings(sess):
    """code -> {rank, record, points, win_pct}. Public endpoint, no auth needed."""
    by_team_id = {row["teamId"]: row for row in _standings_rows(sess)}
    out = {}
    for code, team_id in FANTRAX_TEAM_ID.items():
        row = by_team_id.get(team_id)
        if row:
            out[code] = {
                "rank": row["rank"],
                "record": row["points"],
                "fpts_for": row["totalPointsFor"],
                "win_pct": row["winPercentage"],
            }
    return out


def fetch_all_standings(sess):
    """The full 24-row standings (all 12 Sr teams + all 12 Jr teams),
    unfiltered, straight off getStandings. Right now the Sr teams haven't
    played a real scored matchup yet (still 0-0-0/rank 13, tied) -- only
    the Jr bracket's period-1 games have real results -- so the meaningful
    "top 12" on the standings page today is the Jr teams. Each row is
    tagged with our resolved code (Jr folds into its Sr code, same as
    fetch_position_leaders) so callers can use whichever has real signal."""
    out = []
    for row in _standings_rows(sess):
        out.append({
            "team_name": row["teamName"],
            "team_id": row["teamId"],
            "code": ALL_TEAM_ID_TO_CODE.get(row["teamId"]),
            "is_junior": row["teamId"] in JUNIOR_TEAM_ID.values(),
            "rank": row["rank"],
            "record": row["points"],
            "fpts_for": row["totalPointsFor"],
            "win_pct": row["winPercentage"],
        })
    out.sort(key=lambda r: r["rank"])
    return out


def fetch_gameweek_scores(sess, week):
    """[{away_code, away_name, away_score, home_code, home_name,
    home_score}] -- real final box scores for every matchup already played
    in this GW, straight from the standings page's own per-week table.

    Found 2026-09-07 after wrongly telling the user Fantrax doesn't expose
    historical weekly scores and reconstructing (badly -- 2 of 6 games
    wrong) from live player stats instead. It does expose them: POST
    getStandings (not the simpler public GET /fxea/general/getStandings,
    which is cumulative-only) returns a `tableList` with a `"Gameweek N"`
    entry per past week, rows shaped [away, fpts, home, fpts]. Use this,
    don't reconstruct scores from player-level data when this exists."""
    body = {"msgs": [{"method": "getStandings", "data": {"leagueId": LEAGUE_ID}}]}
    resp = sess.post("https://www.fantrax.com/fxpa/req", params={"leagueId": LEAGUE_ID}, json=body, timeout=20)
    resp.raise_for_status()
    data = resp.json()["responses"][0]["data"]
    table = next((t for t in data.get("tableList", []) if t.get("caption") == f"Gameweek {week}"), None)
    if not table:
        return []
    out = []
    for row in table.get("rows", []):
        cells = row["cells"]
        out.append({
            "away_code": ALL_TEAM_ID_TO_CODE.get(cells[0].get("teamId")),
            "away_name": cells[0]["content"],
            "away_score": float(cells[1]["content"]),
            "home_code": ALL_TEAM_ID_TO_CODE.get(cells[2].get("teamId")),
            "home_name": cells[2]["content"],
            "home_score": float(cells[3]["content"]),
        })
    return out


# getLeagueInfo's playoffs.lastRegularSeasonPeriod == 36; periods 37-38 are
# playoffs (TBD matchups until the regular season finishes, excluded).
# Fantrax scoring period 1 is entirely Juniors-vs-Juniors games -- Mega's
# own Community Shield/Super Cup event, played the same week as real-world
# EPL GW1 (0 of our 12 real teams play in it; confirmed and QA'd with the
# user). It's excluded from this schedule entirely (never gets a displayed
# GW number) since there are no real Sr-team matchups to show for it.
# Terms, fixed 2026-09-02 after a mislabeling mess: GW numbering now
# matches the real-world EPL gameweek exactly (not Fantrax's own period
# numbering) -- Fantrax period 2 is EPL GW2 (Mega's real first scored
# week, right after the Cup), so displayed week == Fantrax period, no
# offset. Do not reintroduce a "period - 1" shift here.
REGULAR_SEASON_PERIODS = range(2, 37)


def fetch_schedule(sess, periods=REGULAR_SEASON_PERIODS):
    """Real regular-season matchups for our 12 teams, straight from
    Fantrax's own scoring-period schedule (getLeagueInfo's "matchups") --
    NOT the Google Sheet's "League Schedule" tab, which was confirmed wrong
    (flipped home/away) and must never be used as a schedule source again.
    Public endpoint, no auth needed. Each entry: week (== the real EPL
    gameweek number, == the Fantrax period), home code, away code."""
    id_to_code = {v: k for k, v in FANTRAX_TEAM_ID.items()}
    games = []
    payload = _public_json(sess, "getLeagueInfo")
    if isinstance(payload, dict) and payload.get("matchups"):
        for period in payload["matchups"]:
            fantrax_period = period["period"]
            if fantrax_period not in periods:
                continue
            week = fantrax_period
            for m in period["matchupList"]:
                home, away = m.get("home", {}), m.get("away", {})
                if home.get("TBD") or away.get("TBD"):
                    continue
                home_code = id_to_code.get(home.get("id"))
                away_code = id_to_code.get(away.get("id"))
                if home_code and away_code:
                    games.append({"week": week, "home": home_code, "away": away_code})
        return games
    data = _post(sess, "getMatchups")
    for period in data.get("periods") or []:
        fantrax_period = period.get("number")
        if fantrax_period not in periods:
            continue
        for m in period.get("matchups") or []:
            home = m.get("homeTeam") or {}
            away = m.get("awayTeam") or {}
            home_code = id_to_code.get(home.get("id"))
            away_code = id_to_code.get(away.get("id"))
            if home_code and away_code:
                games.append({"week": fantrax_period, "home": home_code, "away": away_code})
    return games


def fetch_roster(sess, team_id):
    """List of {name, pos, fpts} for every rostered player (active + reserve)."""
    data = _post(sess, "getTeamRosterInfo", teamId=team_id, view="STATS")
    players = []
    for table in data.get("tables", []):
        header = table["header"]["cells"]
        score_idx = next((i for i, h in enumerate(header) if h.get("sortKey") == "SCORE"), None)
        for row in table["rows"]:
            pos_id = row.get("posId")
            scorer = row.get("scorer")
            if pos_id not in POSITION_MAP or not scorer:
                continue
            cells = row.get("cells", [])
            fpts = 0.0
            if score_idx is not None and score_idx < len(cells):
                try:
                    fpts = float(cells[score_idx]["content"])
                except (TypeError, ValueError, KeyError):
                    fpts = 0.0
            players.append({"name": scorer.get("name", "?"), "pos": POSITION_MAP[pos_id], "fpts": fpts})
    return players


def fetch_all_rosters(sess):
    """code -> list of {name, pos, fpts}."""
    return {code: fetch_roster(sess, team_id) for code, team_id in FANTRAX_TEAM_ID.items()}


# icon typeIds seen on a player's "scorer.icons" that indicate a real
# injury/availability concern, not just a news blurb (typeId "9" is a plain
# news note, e.g. "registered one shot" -- not an injury by itself)
INJURY_ICON_TYPE_IDS = {"1", "30", "7"}  # game-time decision / out / inactive


def fetch_full_roster(sess, team_id):
    """[{scorerId, name, pos, club, fpts, injuries: [tooltip,...]}] -- every
    player currently on this roster. Used for real add/drop/claim
    transactions (need scorerId), injury flagging (needs the raw status
    icons), and fpts-based "hot player" ranking."""
    data = _post(sess, "getTeamRosterInfo", teamId=team_id, view="STATS")
    out = []
    for table in data.get("tables", []):
        header = table.get("header", {}).get("cells", [])
        score_idx = next((i for i, h in enumerate(header) if h.get("sortKey") == "SCORE"), None)
        for row in table.get("rows", []):
            scorer = row.get("scorer") or {}
            sid = scorer.get("scorerId")
            pos_id = row.get("posId")
            if not sid or pos_id not in POSITION_MAP:
                continue
            cells = row.get("cells", [])
            fpts = 0.0
            if score_idx is not None and score_idx < len(cells):
                try:
                    fpts = float(cells[score_idx]["content"])
                except (TypeError, ValueError, KeyError):
                    fpts = 0.0
            injuries = [
                icon["tooltip"] for icon in (scorer.get("icons") or [])
                if icon.get("typeId") in INJURY_ICON_TYPE_IDS
            ]
            out.append({
                "scorerId": sid, "name": scorer.get("name", "?"),
                "pos": POSITION_MAP[pos_id], "club": _club_code(scorer),
                "fpts": fpts, "injuries": injuries,
            })
    return out


def compute_top_xi(rosters_by_code):
    """Pool every owned player league-wide, take the top-scoring 1 GK / 3 D
    / 4 M / 3 F by fantasy points. Returns (top_xi, mbp) where top_xi is a
    list of {name, pos, code, fpts} (11 entries) and mbp is the single
    highest-scoring owned player league-wide (name, code, fpts)."""
    pool = []
    for code, roster in rosters_by_code.items():
        for p in roster:
            pool.append({**p, "code": code})

    top_xi = []
    for pos, slots in FORMATION_SLOTS.items():
        candidates = sorted((p for p in pool if p["pos"] == pos), key=lambda p: -p["fpts"])
        top_xi.extend(candidates[:slots])

    mbp = max(pool, key=lambda p: p["fpts"]) if pool else None
    return top_xi, mbp


if __name__ == "__main__":
    sess = _session()
    print("Fetching live Fantrax standings...")
    standings = fetch_standings(sess)
    for code, s in sorted(standings.items(), key=lambda kv: kv[1]["rank"]):
        print(f"  {code:5} rank {s['rank']:2}  {s['record']:10}  {s['fpts_for']:8.1f} pts")

    print("\nFetching all 12 live rosters (this takes a few seconds)...")
    rosters = fetch_all_rosters(sess)
    for code, roster in rosters.items():
        print(f"  {code}: {len(roster)} scored players")

    top_xi, mbp = compute_top_xi(rosters)
    print("\nLive Top XI (1 GK / 3 D / 4 M / 3 F by fantasy points):")
    for p in top_xi:
        print(f"  {p['pos']:2} {p['name']:25} {p['code']:5} {p['fpts']:7.1f}")
    print(f"\nMBP (most valuable owned player): {mbp['name']} ({mbp['code']}) {mbp['fpts']:.1f} pts")
