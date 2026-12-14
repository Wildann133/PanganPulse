from types import SimpleNamespace
from pathlib import Path

import run_all


def args(**kw):
    base = dict(limit=None, skip_minio=False, skip_import=False, skip_clustering=False, dry_run=False)
    base.update(kw)
    return SimpleNamespace(**base)


def names(steps):
    return [s.name for s in steps]


def test_all_steps_planned_when_csv_exists(tmp_path):
    csv = tmp_path / "n.csv"
    csv.write_text("x")
    steps = run_all.build_steps(args(), python="py", root=Path("/r"), normalized_csv=csv)
    assert len(steps) == 5
    assert all(not s.skip_reason for s in steps)
    assert steps[0].command[1].endswith("init_db.py")


def test_import_and_summary_skipped_without_csv(tmp_path):
    steps = run_all.build_steps(args(), python="py", root=Path("/r"), normalized_csv=tmp_path / "tidak-ada.csv")
    skipped = [s.name for s in steps if s.skip_reason]
    assert skipped == ["Impor data harga ke MongoDB", "Bangun ringkasan bulanan (Dashboard)"]


def test_flags_change_commands(tmp_path):
    csv = tmp_path / "n.csv"
    csv.write_text("x")
    steps = run_all.build_steps(args(limit=500, skip_minio=True, skip_clustering=True),
                                python="py", root=Path("/r"), normalized_csv=csv)
    by = {s.name: s for s in steps}
    assert by["Impor data harga ke MongoDB"].command[-2:] == ["--limit", "500"]
    assert "--skip-minio" in by["Jalankan pipeline Perbandingan Wilayah"].command
    assert by["Hitung data Peta Klaster Harga"].skip_reason


def test_dry_run_exits_zero_and_runs_nothing(capsys, monkeypatch):
    monkeypatch.setattr(run_all.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("tidak boleh jalan")))
    assert run_all.main(["--dry-run", "--skip-minio"]) == 0
    assert "Buat koleksi dan indeks MongoDB" in capsys.readouterr().out


def test_stops_with_message_when_mongo_unreachable(capsys, monkeypatch):
    def boom(uri, timeout_ms=3000):
        raise RuntimeError("tidak bisa konek")
    monkeypatch.setattr(run_all, "check_mongo", boom)
    assert run_all.main([]) == 1
    assert "docker compose" in capsys.readouterr().out
