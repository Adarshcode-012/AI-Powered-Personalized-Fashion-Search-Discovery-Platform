import csv
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run_script(script_name):
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / script_name)],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    assert result.returncode == 0, (
        f"{script_name} failed:\nSTDOUT: {result.stdout}\nSTDERR: {result.stderr}"
    )


def read_csv_bytes(path):
    return path.read_bytes()


def test_raw_product_generation_is_deterministic(tmp_path):
    out_path = ROOT / "data" / "raw" / "products.csv"
    backup = tmp_path / "products_backup.csv"
    if out_path.exists():
        shutil.copy(out_path, backup)

    try:
        run_script("generate_raw_products.py")
        first = read_csv_bytes(out_path)
        run_script("generate_raw_products.py")
        assert first == read_csv_bytes(out_path), "generate_raw_products.py is not deterministic"
    finally:
        if backup.exists():
            shutil.copy(backup, out_path)
        else:
            out_path.unlink(missing_ok=True)


def test_user_generation_is_deterministic(tmp_path):
    out_path = ROOT / "data" / "processed" / "users.csv"
    backup = tmp_path / "users_backup.csv"
    shutil.copy(out_path, backup)

    run_script("generate_users.py")
    first = read_csv_bytes(out_path)
    run_script("generate_users.py")
    second = read_csv_bytes(out_path)

    assert first == second, "generate_users.py is not deterministic"
    shutil.copy(backup, out_path)


def test_synthetic_event_generation_is_deterministic(tmp_path):
    out_path = ROOT / "data" / "synthetic" / "events.csv"
    backup = tmp_path / "events_backup.csv"
    shutil.copy(out_path, backup)

    run_script("generate_synthetic_events.py")
    first = read_csv_bytes(out_path)
    run_script("generate_synthetic_events.py")
    second = read_csv_bytes(out_path)

    assert first == second, (
        "generate_synthetic_events.py is not deterministic — check that "
        "all randomness (including any UUID generation) goes through the "
        "seeded `random` module, not uuid.uuid4() (which uses os.urandom "
        "and ignores random.seed())."
    )
    shutil.copy(backup, out_path)


def test_synthetic_events_have_valid_event_types():
    events_path = ROOT / "data" / "synthetic" / "events.csv"
    valid_types = {
        "search", "impression", "click", "wishlist", "add_to_cart",
        "purchase", "query_reformulation", "filter_use", "sort_change",
        "session_exit",
    }
    with events_path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows, "events.csv should not be empty"
    invalid = {r["event_type"] for r in rows} - valid_types
    assert not invalid, f"Unexpected event types found: {invalid}"


def test_synthetic_events_reference_seeded_users_and_products():
    events_path = ROOT / "data" / "synthetic" / "events.csv"
    users_path = ROOT / "data" / "processed" / "users.csv"
    products_path = ROOT / "data" / "processed" / "products.csv"

    with users_path.open(newline="", encoding="utf-8") as f:
        valid_users = {r["user_id"] for r in csv.DictReader(f)}
    with products_path.open(newline="", encoding="utf-8") as f:
        valid_products = {r["product_id"] for r in csv.DictReader(f)}
    with events_path.open(newline="", encoding="utf-8") as f:
        events = list(csv.DictReader(f))

    for e in events:
        if e["user_id"]:
            assert e["user_id"] in valid_users, f"Unknown user_id {e['user_id']}"
        if e["product_id"]:
            assert e["product_id"] in valid_products, f"Unknown product_id {e['product_id']}"
