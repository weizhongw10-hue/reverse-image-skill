"""Count submissions per original image in a task-local SQLite file."""
import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path


def fingerprint(path):
    sha = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            sha.update(block)
    return sha.hexdigest()


def count(ledger, originals, reserve=None, limit=2):
    """Each call consumes at most one slot per distinct source. Never submit an image."""
    if not originals or limit < 1 or (reserve is not None and not reserve.strip()):
        raise ValueError('需要原图、正数上限和有效的提交编号')
    refs = {fingerprint(path): Path(path).name for path in originals}
    with closing(sqlite3.connect(ledger, timeout=15)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('''CREATE TABLE IF NOT EXISTS uses (
                      submission TEXT, sha TEXT, name TEXT,
                      logged_at TEXT DEFAULT CURRENT_TIMESTAMP,
                      PRIMARY KEY (submission, sha))''')
        if reserve and db.execute('SELECT 1 FROM uses WHERE submission=?', (reserve,)).fetchone():
            raise ValueError('提交编号已登记。请先核对上次请求与成图，避免重复提交')
        rows = []
        for sha, name in refs.items():
            ids = [r[0] for r in db.execute('SELECT submission FROM uses WHERE sha=? ORDER BY rowid', (sha,))]
            if reserve:
                if len(ids) >= limit:
                    raise ValueError(f'{name} 已达到 {limit} 次上限，本组未登记')
                db.execute('INSERT INTO uses VALUES (?, ?, ?, CURRENT_TIMESTAMP)', (reserve, sha, name))
                ids.append(reserve)
            rows.append(dict(original=name, sha256=sha, submissions=ids, remaining=max(0, limit-len(ids))))
        return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ledger', type=Path)
    parser.add_argument('originals', type=Path, nargs='+')
    parser.add_argument('--reserve', help='登记本次提交的唯一编号。省略则只查次数')
    parser.add_argument('--limit', type=int, default=2)
    a = parser.parse_args()
    try:
        print(json.dumps(count(a.ledger, a.originals, a.reserve, a.limit), ensure_ascii=False, indent=2))
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.error(str(exc))
