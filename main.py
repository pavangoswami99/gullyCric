import json, os
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.uix.popup import Popup
from kivy.utils import get_color_from_hex as C
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
import engine

H = dp(52)
GREEN, DARK, BLUE, ORANGE = C("#1B7F3B"), C("#102A1A"), C("#1565C0"), C("#E67E00")
RED, PURPLE, GREY, WHITE = C("#C62828"), C("#6A1B9A"), C("#546E7A"), C("#FFFFFF")


def btn(text, action=None, color=GREEN, **kw):
    b = Button(text=text, background_normal="", background_color=color,
               color=WHITE, bold=True, halign="center", **kw)
    b.bind(size=lambda w, v: setattr(w, "text_size", v), )
    b.valign = "middle"
    if action:
        b.bind(on_release=lambda _: action())
    else:
        b.background_down = ""
    return b


def this_over(events):
    over, legal = [], 0
    for e in events:
        if e["t"] != "ball":
            continue
        if legal == 6:
            over, legal = [], 0
        k, r = e["kind"], e["runs"]
        tag = {"Normal": "", "Wide": "Wd", "No ball": "Nb", "No ball + byes": "Nb+b",
               "Bye": "B", "Leg bye": "Lb"}[k]
        text = (str(r) if r or not tag else "") + tag
        over.append(text + ("W" if e.get("wicket") else ""))
        legal += not (k == "Wide" or k.startswith("No ball"))
    return "   ".join(over) or "-"


class Cricket(App):
    def build(self):
        Window.clearcolor = C("#F1F5F2")
        self.path = os.path.join(self.user_data_dir, "matches.json")
        self.matches = []
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                self.matches = json.load(f)
        self.box = BoxLayout(orientation="vertical", size_hint_y=None,
                             spacing=dp(8), padding=dp(10))
        self.box.bind(minimum_height=self.box.setter("height"))
        self.root_view = ScrollView()
        self.root_view.add_widget(self.box)
        self.clock, self.kind, self.wk = None, "Normal", {}
        Clock.schedule_interval(self.tick, 1)
        self.home()
        return self.root_view

    def save(self):
        with open(self.path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(self.matches, f)
        os.replace(self.path + ".tmp", self.path)

    def put(self, w, h=H):
        w.size_hint_y, w.height = None, h
        self.box.add_widget(w)
        return w

    def text(self, value, h=dp(34), color=DARK):
        return self.put(Label(text=value, color=color, halign="center"), h)

    def button(self, value, action, color=GREEN):
        return self.put(btn(value, action, color))

    def row(self, items, h=H):
        r = self.put(BoxLayout(spacing=dp(6)), h)
        for text, action, color in items:
            r.add_widget(btn(text, action, color))

    def field(self, hint, h=H, multi=False):
        return self.put(TextInput(hint_text=hint, multiline=multi), h)

    def pick(self, label, values):
        return self.put(Spinner(text=label, values=values, background_normal="",
                                background_color=GREY))

    def clear(self, title):
        self.box.clear_widgets()
        self.clock = None
        self.put(btn(title, color=DARK), dp(56))

    def popup(self, title, widgets, ok):
        body = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        p = Popup(title=title, content=body, size_hint=(.92, None),
                  height=dp(130) + H * (len(widgets) + 1))
        for w in widgets:
            body.add_widget(w)

        def done():
            p.dismiss()
            ok()

        body.add_widget(btn("OK", done))
        body.add_widget(btn("Cancel", p.dismiss, GREY))
        p.open()

    def home(self):
        self.kind, self.wk = "Normal", {}
        self.clear("CRICKET SCORER")
        self.button("+ New match", self.new_match, ORANGE)
        for m in reversed(self.matches):
            self.button(f"{m['name']}  |  {m['place']}", lambda m=m: self.score(m))
    def new_match(self):
        self.clear("NEW MATCH")
        name, place = self.field("Match name"), self.field("Location")
        overs = self.field("Overs, e.g. 10")
        a, b = self.field("Team A name"), self.field("Team B name")
        pa = self.field("Team A players, one per line (A bats first)", dp(160), True)
        pb = self.field("Team B players, one per line", dp(160), True)
        free = self.pick("Free hit: Yes", ["Free hit: Yes", "Free hit: No"])
        msg = self.text("", color=RED)

        def create():
            teams = [list(dict.fromkeys(x.strip() for x in p.text.splitlines() if x.strip()))
                     for p in (pa, pb)]
            names = [a.text.strip() or "Team A", b.text.strip() or "Team B"]
            if not overs.text.isdecimal() or int(overs.text) < 1:
                msg.text = "Enter overs as a number"
            elif min(map(len, teams)) < 2 or set(teams[0]) & set(teams[1]):
                msg.text = "2+ players each; no name in both teams"
            else:
                m = dict(name=name.text.strip() or "Match", place=place.text.strip(),
                         overs=int(overs.text), teams=teams, names=names,
                         free_hit=free.text.endswith("Yes"),
                         innings=[{"team": 0, "events": []}, {"team": 1, "events": []}])
                self.matches.append(m)
                self.save()
                self.score(m)

        self.button("Start match", create)
        self.button("Back", self.home)

    def score(self, m, error=""):
        i = 1 if engine.replay(m, 0)["done"] else 0
        s = engine.replay(m, i)
        bat, field = m["teams"][i], m["teams"][1 - i]
        self.clear(f"{m['names'][i]}   {s['runs']}/{s['wkts']}   "
                   f"({s['balls'] // 6}.{s['balls'] % 6}/{m['overs']} ov)")
        rate = s["runs"] * 6 / s["balls"] if s["balls"] else 0
        info = f"Run rate {rate:.2f}"
        if i:
            info += f"   |   Target {engine.replay(m, 0)['runs'] + 1}"
        self.text(info)
        self.clock = (self.text("", color=BLUE), s)
        self.tick()
        if s["free"]:
            self.put(btn("FREE HIT", color=ORANGE), dp(36))
        if error:
            self.put(btn(error, color=RED), dp(48))

        def act(t, **data):
            try:
                engine.add(m, i, t, **data)
                self.save()
                if t == "ball":
                    self.kind, self.wk = "Normal", {}
                self.score(m)
            except ValueError as err:
                self.score(m, str(err))

        def undo():
            j = 1 if m["innings"][1]["events"] else 0
            if m["innings"][j]["events"]:
                m["innings"][j]["events"].pop()
                self.save()
            self.kind, self.wk = "Normal", {}
            self.score(m)

        at = [n for n in s["ends"] if n]
        for k, n in enumerate(s["ends"]):
            if n:
                r, balls = s["bat"][n]
                self.text(f"{n}{' *' if k == 0 else ''}    {r} ({balls})")
        if s["done"]:
            if i:
                first = engine.replay(m, 0)
                self.put(btn("Match tied" if s["runs"] == first["runs"] else
                             f"{m['names'][int(s['runs'] > first['runs'])]} won", color=ORANGE))
                total = dict(first["points"])
                for n, p in s["points"].items():
                    total[n] = total.get(n, 0) + p
                if total:
                    best = max(total, key=total.get)
                    self.text(f"MVP: {best} ({total[best]} points)", color=PURPLE)
        else:
            if None in s["ends"]:
                avail = [p for p in bat if p not in s["ends"] and p not in s["out"]]
                sp = self.pick("Choose batter (striker first)", avail)
                sp.bind(text=lambda _, v: act("bat", name=v))
            if s["bowler"]:
                self.text(f"Bowler: {s['bowler']}")
            else:
                sp = self.pick("Choose bowler", [p for p in field if p != s["last"]])
                sp.bind(text=lambda _, v: act("bowl", name=v))
            self.text("This over:   " + this_over(m["innings"][i]["events"]))

            def choose(kind):
                self.kind = "Normal" if self.kind == kind else kind
                self.score(m)

            for kinds in (["Wide", "No ball", "No ball + byes"], ["Bye", "Leg bye"]):
                self.row([(k, lambda k=k: choose(k), ORANGE if self.kind == k else GREY)
                          for k in kinds])

            def wicket():
                w = Spinner(text="Bowled", values=["Bowled", "Caught", "LBW", "Stumped",
                            "Hit wicket", "Run out", "Obstructing", "Hit twice"])
                out = Spinner(text="Who is out? (run out)", values=at)
                who = Spinner(text="Fielder", values=field)

                def ok():
                    self.wk = {"wicket": w.text}
                    if w.text in ("Run out", "Obstructing"):
                        if out.text not in at:
                            self.wk = {}
                            return self.score(m, "Choose who is out")
                        self.wk["out"] = out.text
                    if who.text in field:
                        self.wk["fielder"] = who.text
                    self.score(m)

                self.popup("Wicket", [w, out, who], ok)

            label = f"{self.wk['wicket']} selected: now tap runs" if self.wk else "WICKET"
            self.button(label, wicket, RED)
            self.text("Tap runs to record the ball")

            def ball(r):
                act("ball", kind=self.kind, runs=r, **dict(self.wk))

            for nums in ((0, 1, 2, 3), (4, 5, 6)):
                self.row([(str(r), lambda r=r: ball(r),
                           {4: BLUE, 6: PURPLE}.get(r, GREEN)) for r in nums], dp(68))

            def retire():
                who = Spinner(text="Batter", values=at)
                how = Spinner(text="Retired hurt / ill",
                              values=["Retired hurt / ill", "Retired out"])
                self.popup("Retire batter", [who, how], lambda: act(
                    "retire", name=who.text, is_out=how.text == "Retired out"))

            t = "resume" if s["paused"] else "pause"
            self.row([("Swap strike", lambda: act("swap"), GREY),
                      (t.title() + " timer", lambda: act(t), GREY),
                      ("Retire", retire, GREY)])
            self.button("End innings", lambda: self.popup(
                "End this innings?", [], lambda: act("end")), RED)
        self.row([("Undo", undo, ORANGE), ("Scorecard", lambda: self.card(m), BLUE),
                  ("Matches", self.home, DARK)])

    def card(self, m):
        self.clear("SCORECARD")
        for i in (0, 1):
            s = engine.replay(m, i)
            self.put(btn(f"{m['names'][i]}  {s['runs']}/{s['wkts']}  (extras {s['extras']})"))
            for n, (r, balls) in s["bat"].items():
                state = "out" if n in s["out"] else "not out"
                self.text(f"{n}    {r} ({balls})    {state}")
            for n, (balls, runs, w) in s["bowl"].items():
                self.text(f"{n}    {balls // 6}.{balls % 6} ov, {runs} runs, {w} wkt", color=BLUE)
        self.button("Back to scoring", lambda: self.score(m), DARK)

    def tick(self, *_):
        if self.clock:
            label, s = self.clock
            m, sec = divmod(int(engine.seconds(s)), 60)
            label.text = f"Fielding time {m:02}:{sec:02}" + (" (paused)" if s["paused"] else "")


if __name__ == "__main__":
    Cricket().run()
