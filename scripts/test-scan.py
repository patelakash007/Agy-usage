"""Native scanner regression using synthetic metadata only; no user databases."""
import csv
import datetime
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile


def varint(value):
    out = bytearray()
    while value >= 128:
        out.append((value & 127) | 128)
        value >>= 7
    out.append(value)
    return bytes(out)


def field(number, value):
    return varint(number * 8) + varint(value)


def message(number, value):
    return varint(number * 8 + 2) + varint(len(value)) + value


def main():
    binary = Path(sys.argv[1]).resolve(strict=True)
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="agy-scan-") as temp:
        work = Path(temp)
        repo = work / "repo"
        stage = work / "stage"
        home = work / "home"
        dbs = home / ".gemini/antigravity-cli/conversations"
        repo.mkdir()
        (stage / "examples").mkdir(parents=True)
        dbs.mkdir(parents=True)
        commands = work / "bin"
        commands.mkdir()
        (commands / "sqlite3").symlink_to(shutil.which("sqlite3"))
        for name in ("history.csv", "cap_history.csv"):
            shutil.copyfile(root / "examples" / name, repo / name)

        timestamp = 1798405890
        zone = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
        day = datetime.datetime.fromtimestamp(timestamp, zone).strftime("%Y-%m-%d")
        header = (root / "examples/daily_history.csv").read_text().splitlines()[0]
        # Start with a saved row lower than the readable scan; also keep an
        # older day higher than the scan to exercise preservation of history.
        daily = (header + "\n"
                 + f"{day},2026-12-31 12:00:00,test,1,10,0,10,0,10,20,0,0,0,0,0\n"
                 + "2026-12-20,2026-12-31 12:00:00,test,9,900,0,0,0,0,900,0,0,0,0,0\n")
        (repo / "daily_history.csv").write_text(daily)
        usage = field(1, 1532) + field(2, 14076) + field(3, 160) + field(5, 1000)
        metadata = message(1, field(1, timestamp)) + message(9, usage)
        schema = "CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER, error_details TEXT, metadata BLOB)"
        for name in ("0-good%?.db", "1-locked.db", "2-good#'quoted.db"):
            with sqlite3.connect(dbs / name) as connection:
                connection.execute(schema)
                connection.execute("INSERT INTO steps VALUES(1,15,1,NULL,?)", (metadata,))
        (dbs / "3-corrupt.db").write_bytes(b"invalid sqlite database")
        lock = sqlite3.connect(dbs / "1-locked.db")
        lock.execute("BEGIN EXCLUSIVE")
        env = dict(os.environ, HOME=str(home), PATH=str(commands), TZ="UTC",
                   AGY_NOW="2026-12-31 12:00:00", AGY_NOW_SEC="1798713000")

        def run(expected_calls, partial):
            result = subprocess.run([binary, repo, stage], env=env, text=True,
                                    capture_output=True, timeout=30, check=True)
            assert ("some conversation databases were unavailable" in result.stderr) == partial
            with (repo / "daily_history.csv").open() as source:
                rows = {row["day"]: row for row in csv.DictReader(source)}
            assert int(rows[day]["calls"]) == expected_calls, (day, rows[day], result.stdout, result.stderr)
            assert int(rows[day]["total"]) == expected_calls * 15236
            assert int(rows["2026-12-20"]["calls"]) == 9
            assert int(rows["2026-12-20"]["total"]) == 900
            assert (stage / "index.html").stat().st_size > 0

        try:
            run(2, True)
        finally:
            lock.rollback()
            lock.close()
        (dbs / "3-corrupt.db").unlink()
        run(3, False)

        # An existing notes file must be readable before any saved file changes.
        findings = repo / "FINDINGS.md"
        saved_names = ("history.csv", "daily_history.csv", "cap_history.csv")
        saved_before = {name: (repo / name).read_bytes() for name in saved_names}
        staged_before = {path.name: path.read_bytes() for path in (stage / "examples").iterdir()}
        index_before = (stage / "index.html").read_bytes()

        def check_notes_failure(content, mode):
            findings.write_bytes(content)
            findings.chmod(mode)
            try:
                result = subprocess.run([binary, repo, stage], env=env, text=True,
                                        capture_output=True, timeout=30)
            finally:
                findings.chmod(0o600)
            assert result.returncode != 0, "Unreadable notes were accepted"
            assert "Cannot read FINDINGS.md" in result.stderr
            assert findings.read_bytes() == content, "Existing notes were replaced"
            assert {name: (repo / name).read_bytes() for name in saved_names} == saved_before
            assert {path.name: path.read_bytes() for path in (stage / "examples").iterdir()} == staged_before
            assert (stage / "index.html").read_bytes() == index_before

        check_notes_failure(b"Summary\n<!-- end quick status -->\nSynthetic notes\xff\n", 0o600)
        if os.geteuid() != 0:
            check_notes_failure(b"Summary\n<!-- end quick status -->\nSynthetic private notes\n", 0)

        tail = "<!-- end quick status -->\nSynthetic private notes\n"
        findings.write_text("Old summary\n" + tail)
        run(3, False)
        assert findings.read_text().endswith(tail), "Readable private notes were not preserved"

        # Validate original saved bytes before merging, even when a scan is usable.
        protected = (*saved_names, "FINDINGS.md")
        baseline = {name: (repo / name).read_bytes() for name in protected}
        public_before = {path.relative_to(stage): path.read_bytes()
                         for path in stage.rglob("*") if path.is_file()}
        for name in saved_names:
            text = baseline[name].decode()
            csv_header, body = text.split("\n", 1)
            first = body.splitlines()[0]
            cases = [
                csv_header + '\n"' + first + "\n" + first + "\n",
                csv_header + "\n" + first.rsplit(",", 1)[0] + "\n",
                csv_header + "\n" + first + ",extra\n",
                "wrong," + csv_header.split(",", 1)[1] + "\n" + body,
            ]
            if name == "daily_history.csv":
                cases.append(header + '\n2026-12-20,stamp,"test,1,10,0,0,0,0,10,0,0,0,0,0\n'
                             + "2026-12-21,stamp,test,9,9999,0,0,0,0,9999,0,0,0,0,0\n")
            for damaged in cases:
                (repo / name).write_text(damaged)
                before = {item: (repo / item).read_bytes() for item in protected}
                result = subprocess.run([binary, repo, stage], env=env, text=True,
                                        capture_output=True, timeout=30)
                assert result.returncode != 0, f"Malformed {name} was accepted"
                assert "Invalid saved CSV" in result.stderr, result.stderr
                assert {item: (repo / item).read_bytes() for item in protected} == before
                assert {path.relative_to(stage): path.read_bytes()
                        for path in stage.rglob("*") if path.is_file()} == public_before
                (repo / name).write_bytes(baseline[name])
        print("Native scanner: locked/corrupt database isolation, URI escaping, recovery, and saved totals passed")
        print("Notes: unreadable files abort without writes; readable private notes are preserved")
        print("Saved CSVs: malformed quotes, rows, and schemas abort without local or public writes")


if __name__ == "__main__":
    main()
