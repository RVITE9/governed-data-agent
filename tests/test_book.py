"""The book's catalog chapters must match config/."""

import importlib.util
from pathlib import Path

BOOK = Path(__file__).resolve().parent.parent / "book"


def test_generated_chapters_are_current():
    spec = importlib.util.spec_from_file_location("book_generate", BOOK / "generate.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    out = BOOK / "src" / "generated"
    for name, build in (("metrics.md", gen.metrics), ("quality.md", gen.quality), ("roles.md", gen.roles)):
        assert (out / name).read_text(encoding="utf-8") == build(), (
            f"{name} is out of date: run python book/generate.py"
        )
