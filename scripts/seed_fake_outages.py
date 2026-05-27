#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Seed `power_outage_events` with demo data for the dashboard / area-detail
alarm widgets. The default window runs from 14 days before execution through
2026-06-10.

Buckets:
  * resolved  — outage_end < now              (history rows)
  * active    — outage_start <= now <= end    (lights up the bell)
  * upcoming  — outage_start > now            (planned maintenance windows)

Targets multiple cities/districts/units so dashboards & area views see variety.
Atomic: all inserts run in one transaction; existing rows are DELETEd in the
same transaction so a failed run leaves the original data untouched.

Requires GRANTs on cloud.power_outage_events: SELECT, INSERT, DELETE.
"""

import argparse
import random
from datetime import datetime, timedelta
from typing import List, Dict

import pymysql

DB_CFG = dict(
    host="localhost",
    user="api_user",
    password="",
    database="cloud",
    charset="utf8mb4",
    cursorclass=pymysql.cursors.DictCursor,
    autocommit=False,
)

WINDOW_END = datetime(2026, 6, 10, 23, 59, 59)

CITY_DISTRICT_TARGETS = [
    ("西安", "未央区"),
    ("西安", "雁塔区"),
    ("西安", "高新区"),
    ("西安", "港务区"),
    ("西安", "长安区"),
    ("西安", "经开区"),
    ("西安", "阎良区"),
    ("西安", "莲湖区"),
    ("咸阳", "秦都区"),
    ("咸阳", "渭城区"),
    ("咸阳", "兴平市"),
    ("商洛", "商州区"),
    ("安康", "汉滨区"),
]


def fetch_room_pool(conn) -> List[Dict]:
    rooms: List[Dict] = []
    with conn.cursor() as cur:
        for city, district in CITY_DISTRICT_TARGETS:
            cur.execute(
                """
                SELECT room_name, district, city, maintenance_unit
                FROM machine_room
                WHERE city=%s AND district=%s
                ORDER BY RAND()
                LIMIT 5
                """,
                (city, district),
            )
            rooms.extend(cur.fetchall())
    random.shuffle(rooms)
    return rooms


def random_dt(start: datetime, end: datetime) -> datetime:
    delta = end - start
    seconds = random.randint(0, int(delta.total_seconds()))
    return start + timedelta(seconds=seconds)


def make_record(room: Dict, bucket: str, now: datetime, window_start: datetime) -> Dict:
    if bucket == "resolved":
        start = random_dt(window_start, now - timedelta(hours=8))
        end = start + timedelta(hours=random.choice([2, 3, 4, 6, 8, 10, 14, 22]))
        if end >= now:
            end = now - timedelta(minutes=random.randint(30, 240))
    elif bucket == "active":
        start = random_dt(now - timedelta(hours=18), now - timedelta(minutes=30))
        end = now + timedelta(hours=random.choice([4, 6, 12, 24, 48, 72, 120]))
        if end > WINDOW_END:
            end = WINDOW_END - timedelta(hours=random.randint(1, 24))
    elif bucket == "upcoming":
        start = random_dt(now + timedelta(hours=4), WINDOW_END - timedelta(hours=8))
        end = start + timedelta(hours=random.choice([2, 3, 4, 6, 10, 16, 24]))
        if end > WINDOW_END:
            end = WINDOW_END - timedelta(hours=random.randint(1, 6))
    else:
        raise ValueError(f"Unknown bucket {bucket!r}")
    return dict(
        room_name=room["room_name"],
        outage_start=start.strftime("%Y-%m-%d %H:%M:%S"),
        outage_end=end.strftime("%Y-%m-%d %H:%M:%S"),
        district=room["district"],
        city=room["city"],
        unit=room["maintenance_unit"],
    )


def build_records(rooms: List[Dict], counts: Dict[str, int], now: datetime, window_start: datetime) -> List[Dict]:
    needed = sum(counts.values())
    if len(rooms) < needed:
        raise RuntimeError(
            f"机房候选 ({len(rooms)}) 少于目标行数 ({needed})，请扩大 CITY_DISTRICT_TARGETS"
        )
    records: List[Dict] = []
    cursor = 0
    for bucket, n in counts.items():
        for _ in range(n):
            records.append(make_record(rooms[cursor], bucket, now, window_start))
            cursor += 1
    random.shuffle(records)
    return records


def write(conn, records: List[Dict]) -> None:
    """One transaction: DELETE existing + INSERT new. Rolls back on any failure."""
    with conn.cursor() as cur:
        cur.execute("DELETE FROM power_outage_events")
        cur.executemany(
            """
            INSERT INTO power_outage_events
              (room_name, outage_start, outage_end, district, city, unit)
            VALUES
              (%(room_name)s, %(outage_start)s, %(outage_end)s,
               %(district)s, %(city)s, %(unit)s)
            """,
            records,
        )
    conn.commit()


def sql_literal(value: str) -> str:
    return "'" + str(value).replace("\\", "\\\\").replace("'", "''") + "'"


def write_sql_file(path: str, records: List[Dict], now: datetime) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"-- Demo outage data regenerated at {now}; display deadline {WINDOW_END}\n")
        f.write("USE cloud;\n")
        f.write("START TRANSACTION;\n")
        f.write("DELETE FROM power_outage_events;\n")
        f.write("ALTER TABLE power_outage_events AUTO_INCREMENT = 1;\n")
        for record in records:
            values = [
                sql_literal(record["room_name"]),
                sql_literal(record["outage_start"]),
                sql_literal(record["outage_end"]),
                sql_literal(record["district"]),
                sql_literal(record["city"]),
                sql_literal(record["unit"]),
            ]
            f.write(
                "INSERT INTO power_outage_events "
                "(room_name, outage_start, outage_end, district, city, unit) "
                f"VALUES ({', '.join(values)});\n"
            )
        f.write("COMMIT;\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed demo outage events")
    parser.add_argument("--seed", type=int, default=20260525)
    parser.add_argument("--resolved", type=int, default=14)
    parser.add_argument("--active", type=int, default=12)
    parser.add_argument("--upcoming", type=int, default=16)
    parser.add_argument(
        "--now",
        default=None,
        help="Reference time, format: YYYY-mm-dd HH:MM:SS. Defaults to current local time.",
    )
    parser.add_argument("--sql-out", default=None, help="Write generated records to a SQL file.")
    parser.add_argument("--no-db", action="store_true", help="Only generate SQL; do not write MySQL.")
    args = parser.parse_args()

    random.seed(args.seed)
    counts = {"resolved": args.resolved, "active": args.active, "upcoming": args.upcoming}
    now = datetime.strptime(args.now, "%Y-%m-%d %H:%M:%S") if args.now else datetime.now().replace(microsecond=0)
    window_start = (now - timedelta(days=14)).replace(hour=0, minute=0, second=0)

    if now >= WINDOW_END:
        raise RuntimeError(f"当前时间 {now} 已晚于展示截止时间 {WINDOW_END}，无法生成当前告警")

    conn = pymysql.connect(**DB_CFG)
    try:
        rooms = fetch_room_pool(conn)
        records = build_records(rooms, counts, now, window_start)
        if args.sql_out:
            write_sql_file(args.sql_out, records, now)
            print(f"SQL文件已生成: {args.sql_out}")
        if args.no_db:
            print(f"跳过写库: total={len(records)}, now={now}, deadline={WINDOW_END}")
            return

        try:
            write(conn, records)
        except Exception:
            conn.rollback()
            raise

        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    SUM(outage_start <= %s AND outage_end >= %s) AS active_now,
                    SUM(outage_end < %s)                          AS resolved,
                    SUM(outage_start > %s)                        AS upcoming,
                    COUNT(*)                                      AS total,
                    MIN(outage_start) AS first_start,
                    MAX(outage_end)   AS last_end
                FROM power_outage_events
                """,
                (now, now, now, now),
            )
            stats = cur.fetchone()
        print(
            f"写入完成: total={stats['total']}, "
            f"active_now={stats['active_now']}, "
            f"resolved={stats['resolved']}, "
            f"upcoming={stats['upcoming']}, "
            f"now={now}, "
            f"window={stats['first_start']} ~ {stats['last_end']}"
        )
    finally:
        conn.close()


if __name__ == "__main__":
    main()
