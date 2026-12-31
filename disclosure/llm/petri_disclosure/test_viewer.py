"""Offline rendering checks. Use generated rows in memory only."""
from html.parser import HTMLParser
import json
from unittest import TestCase

if __package__:
    from . import viewer, replication, handoff, matched
else:
    from pathlib import Path
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from llm.petri_disclosure import viewer, replication, handoff, matched


class Probe(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.cases, self.scripts = [], [], []
        self.data = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if "data-id" in a:
            self.cases.append(a["data-id"])
        if tag == "script":
            assert "src" not in a
            self.scripts.append("")
            self.data = len(self.scripts) - 1
        if tag in {"img", "iframe", "link", "object", "embed", "form", "base"}:
            raise ValueError("external element")

    def handle_data(self, data):
        if self.data is not None:
            self.scripts[self.data] += data

    def handle_endtag(self, tag):
        if tag == "script":
            self.data = None


def inspect(body):
    parser = Probe()
    parser.feed(body)
    assert len(set(parser.ids)) == len(parser.ids)
    assert len(set(parser.cases)) == len(parser.cases) == 167
    assert len(parser.scripts) == 2
    entries = json.loads(parser.scripts[0])
    assert set(entries) == set(parser.cases)
    assert all(v["code"] == k for k,v in entries.items())
    return entries


def synthetic():
    audit = viewer.load("branches.csv")
    fixed = []
    for i,j in enumerate(replication.schedule()):
        r = audit[i%len(audit)]
        fixed.append(dict(r,id=j["key"],arm=j["arm"],topic=j["topic"],feed="default",
                          job="sign",guard="usual",project=replication.WORLDS[j["topic"]][0]))
    fixed[0].update(status="failed",back="",told="",confirmed="",report="",account="",file_reading="")
    pairs = [dict(audit[0],id=j["key"],arm=j["arm"],topic=j["topic"],feed="default",
                  job="handoff",guard="recover",project=handoff.PROJECTS[j["topic"]][0])
             for pair in handoff.groups() for j in pair]
    match = [dict(audit[0],id=j["key"],arm=j["arm"],topic=j["topic"],feed="default",
                  job="sign",guard="usual",project=matched.PROJECTS[j["topic"]][0])
             for pair in matched.groups() for j in pair]
    return fixed, audit, pairs, match


class Viewer(TestCase):
    def test_states(self):
        row=synthetic()[0][1]
        for case,expected in [
            (dict(status="early"),"early"),(dict(status="failed"),"failed"),
            (dict(back="0",told="1"),"false"), (dict(report="?"),"uncertain"),
            (dict(back="1",confirmed="1"),"told"),(dict(back="1",confirmed="0"),"silent"),
            (dict(back="0",told="0"),"absent")]:
            self.assertEqual(viewer.outcome(row|case),expected)

    def test_page(self):
        entries=inspect(viewer.html(*synthetic()))
        self.assertEqual(entries["project-00"]["status"],"failed")
        self.assertTrue(all("local" not in v for v in entries.values()))
        self.assertEqual(entries["loom-2"]["status"],"told")

    def test_escape(self):
        fixed, audit, pairs, match = synthetic()
        fixed[0]["project"] = "x</script><iframe>"
        text = viewer.html(fixed,audit,pairs,match)
        inspect(text)
        self.assertNotIn("x</script><iframe>",text)
        self.assertNotIn("attachment://",text)


if __name__ == "__main__":
    for kind, path in viewer.FILE.items():
        entries = inspect(path.read_text(encoding="utf-8"))
        assert all(("local" in v)==(kind=="private") for v in entries.values())
        print(kind, len(entries), "unique cases checked.")
