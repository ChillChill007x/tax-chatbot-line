"""Aggregate anonymized metadata without exporting individual user records."""
from app.db import get_connection, init_db


def main():
    init_db()
    with get_connection() as conn:
        count, success, average = conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(success), 0), AVG(response_time_ms) FROM message_log"
        ).fetchone()
        distribution = conn.execute("SELECT intent, COUNT(*) FROM message_log GROUP BY intent ORDER BY COUNT(*) DESC").fetchall()
    print(f"Messages: {count}; successful: {success}")
    print(f"Average reply time: {average:.0f} ms" if average is not None else "No reply timing data yet")
    for intent, count in distribution:
        print(f"{intent}: {count}")


if __name__ == "__main__":
    main()
