import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "scripts" / "ki_log_zusammenfuehren.py"
spec = importlib.util.spec_from_file_location("ki_log", SCRIPT)
ki_log = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ki_log)


def test_merges_both_people_by_time(tmp_path):
    for person, times in {"anna": ["10:00", "12:00"], "ben": ["11:00"]}.items():
        (tmp_path / person).mkdir()
        text = "".join(f"## 2026-01-01 {t} | {person} | Thema\n\nText {t}\n\n" for t in times)
        (tmp_path / person / "2026-01-01.md").write_text("# Log\n\n" + text, encoding="utf-8")
    assert ki_log.merge(tmp_path) == (3, [])
    merged = (tmp_path / "GESAMT.md").read_text(encoding="utf-8")
    assert merged.index("Text 10:00") < merged.index("Text 11:00") < merged.index("Text 12:00")


def test_reports_broken_heading(tmp_path):
    (tmp_path / "anna").mkdir()
    (tmp_path / "anna" / "x.md").write_text("## 1.1.2026 Thema\n", encoding="utf-8")
    assert len(ki_log.merge(tmp_path)[1]) == 1


def test_real_logs_are_valid():
    entries, problems = ki_log.read_entries(SCRIPT.parent.parent / "ki-log")
    assert entries and not problems
