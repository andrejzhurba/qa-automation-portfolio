import argparse
import sqlite3
from pathlib import Path


def audit(db):
    query = Path(__file__).with_name("audit.sql").read_text()
    return db.execute(query).fetchall()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Audit imported invoice and payment data"
    )
    parser.add_argument("database")
    args = parser.parse_args()
    db_path = Path(args.database).resolve()
    connection = sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)
    try:
        issues = audit(connection)
        for issue, entity in issues:
            print(f"{issue}: {entity}")
        print(f"{len(issues)} issue(s)")
    finally:
        connection.close()
