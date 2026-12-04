from src.tools.tgm_review import ch01_timeline as m


def test_events_are_sourced_and_ordered(tmp_path):
    ev = m.EVENTS
    assert all(e["source"].startswith("tgm") for e in ev)
    years = [e["year"] for e in ev]
    assert years == sorted(years)
    out = m.plot_timeline(tmp_path / "t.png")
    assert out.exists() and out.stat().st_size > 1000
