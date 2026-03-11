import types

from src.main import build_parser, _interactive_fill_args


def test_interactive_mode_fills_url(monkeypatch):
    parser = build_parser()
    args = parser.parse_args([])

    answers = iter(["url", "https://example.com/jobs", "10"])
    monkeypatch.setattr("builtins.input", lambda _prompt='': next(answers))

    filled = _interactive_fill_args(args)
    assert filled.url == "https://example.com/jobs"
    assert filled.max_records == 10


def test_interactive_mode_fills_file_blank_max(monkeypatch):
    parser = build_parser()
    args = parser.parse_args([])

    answers = iter(["file", "/tmp/jobs.csv", ""])
    monkeypatch.setattr("builtins.input", lambda _prompt='': next(answers))

    filled = _interactive_fill_args(args)
    assert filled.file == "/tmp/jobs.csv"
    assert filled.max_records == 0
