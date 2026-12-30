"""Scoring rules. Every total is rebuilt from the saved events."""
import time

BOWLER_WICKETS = {"Bowled", "Caught", "LBW", "Stumped", "Hit wicket"}
ALLOWED = {"Wide": {"Run out", "Stumped", "Hit wicket", "Obstructing"},
           "No ball": {"Run out", "Obstructing", "Hit twice"},
           "No ball + byes": {"Run out", "Obstructing", "Hit twice"}}


def replay(match, i):
    inn = match["innings"][i]
    s = dict(runs=0, wkts=0, balls=0, extras=0, ends=[None, None],
             bowler=None, last=None, free=False, bat={}, bowl={},
             points={}, out=set(), secs=0, ended=False, since=None, paused=False, done=False)
    size = len(match["teams"][inn["team"]])
    target = replay(match, 0)["runs"] + 1 if i == 1 else None

    def pts(name, n):
        s["points"][name] = s["points"].get(name, 0) + n

    for e in inn["events"]:
        t = e["t"]
        if s["since"] is None and not s["paused"]:
            s["since"] = e["ts"]
        if t == "pause" and not s["paused"]:
            s["secs"] += e["ts"] - s["since"]
            s["since"], s["paused"] = None, True
        elif t == "resume":
            s["since"], s["paused"] = e["ts"], False
        elif t == "bat":
            s["ends"][s["ends"].index(None)] = e["name"]
            s["bat"].setdefault(e["name"], [0, 0])
        elif t == "bowl":
            s["bowler"] = e["name"]
        elif t == "swap":
            s["ends"].reverse()
        elif t == "retire":
            s["ends"][s["ends"].index(e["name"])] = None
            if e["is_out"]:  # counts as a wicket, but not for the bowler
                s["wkts"] += 1
                s["out"].add(e["name"])
        elif t == "end":
            s["ended"] = True
        elif t == "ball":
            kind, r = e["kind"], e["runs"]
            striker, bowler = s["ends"][0], s["bowler"]
            penalty = 1 if kind == "Wide" or kind.startswith("No ball") else 0
            off_bat = r if kind in ("Normal", "No ball") else 0
            s["runs"] += r + penalty
            s["extras"] += r + penalty - off_bat
            legal = penalty == 0
            s["balls"] += legal
            b = s["bat"][striker]
            b[0] += off_bat
            b[1] += kind != "Wide"
            pts(striker, off_bat + {4: 1, 6: 2}.get(off_bat, 0))
            fig = s["bowl"].setdefault(bowler, [0, 0, 0])  # balls, runs, wickets
            fig[0] += legal
            fig[1] += 0 if kind in ("Bye", "Leg bye") else (
                1 if kind == "No ball + byes" else r + penalty)
            if r % 2:
                s["ends"].reverse()
            w = e.get("wicket")
            if w:
                gone = e.get("out") or striker
                s["wkts"] += 1
                s["out"].add(gone)
                s["ends"][s["ends"].index(gone)] = None
                if w in BOWLER_WICKETS:
                    fig[2] += 1
                    pts(bowler, 20)
                if w in ("Caught", "Run out", "Stumped") and e.get("fielder"):
                    pts(e["fielder"], 8)
            if match["free_hit"]:
                s["free"] = kind.startswith("No ball") or (s["free"] and kind == "Wide")
            if legal and s["balls"] % 6 == 0:
                s["ends"].reverse()
                s["last"], s["bowler"] = bowler, None
        s["done"] = (s["ended"] or s["wkts"] >= size - 1 or s["balls"] >= match["overs"] * 6
                     or (target is not None and s["runs"] >= target))
        if s["done"] and s["since"] is not None:
            s["secs"] += e["ts"] - s["since"]
            s["since"] = None
    return s


def add(match, i, t, **data):
    """Add an event. Raises ValueError if it breaks a rule."""
    s = replay(match, i)
    if s["done"]:
        raise ValueError("This innings is over")
    if s["paused"] and t != "resume":
        raise ValueError("Press Resume first")
    if t == "bat":
        n = data["name"]
        if None not in s["ends"] or n in s["ends"] or n in s["out"]:
            raise ValueError("That batter cannot come in now")
    if t == "retire" and data["name"] not in s["ends"]:
        raise ValueError("Choose a batter who is at the crease")
    if t == "bowl" and data["name"] == s["last"]:
        raise ValueError("Same bowler cannot bowl two overs in a row")
    if t == "ball":
        if None in s["ends"] or s["bowler"] is None:
            raise ValueError("Choose both batters and the bowler")
        kind, w = data["kind"], data.get("wicket")
        if w:
            if kind in ALLOWED and w not in ALLOWED[kind]:
                raise ValueError(f"{w} is not possible on {kind}")
            if s["free"] and w not in ALLOWED["No ball"]:
                raise ValueError(f"{w} is not possible on a free hit")
            if w not in ("Run out", "Obstructing"):
                data["out"] = s["ends"][0]
                if data["runs"] and w != "Stumped":
                    raise ValueError("Set runs to 0 for this wicket")
    match["innings"][i]["events"].append(dict(t=t, ts=time.time(), **data))


def seconds(s):
    return s["secs"] + (time.time() - s["since"] if s["since"] is not None else 0)
