#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
从两个CSV读取数据并写入目标MySQL：
- 目标库与表名称、结构与源完全一致（machine_room, oil_generator）

使用方式：
  python3 import_csv_to_mysql.py --host <目标主机> --user <用户> --password '<密码>' --database cloud 
可选： --port 3306

注意：先在目标库执行 schema.sql 以创建两张表。
"""

import csv
import argparse
import pymysql
from typing import List


def read_csv(path: str) -> List[dict]:
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader)


def insert_rows(conn, table: str, rows: List[dict]):
    if not rows:
        return
    cols = list(rows[0].keys())
    placeholders = ",".join(["%s"] * len(cols))
    sql = f"INSERT INTO `{table}` ({','.join([f'`{c}`' for c in cols])}) VALUES ({placeholders})"
    values = [tuple(row[c] if row[c] != '' else None for c in cols) for row in rows]
    with conn.cursor() as cur:
        cur.executemany(sql, values)
    conn.commit()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", required=True)
    parser.add_argument("--user", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--database", default="cloud")
    parser.add_argument("--port", type=int, default=3306)
    parser.add_argument("--csv_dir", default="projects/drive/scripts")
    args = parser.parse_args()

    conn = pymysql.connect(
        host=args.host,
        user=args.user,
        password=args.password,
        database=args.database,
        port=args.port,
        charset="utf8mb4",
    )
    try:
        mr = read_csv(f"{args.csv_dir}/machine_room.csv")
        og = read_csv(f"{args.csv_dir}/oil_generator.csv")
        insert_rows(conn, "machine_room", mr)
        insert_rows(conn, "oil_generator", og)
        print("导入完成：machine_room, oil_generator")
    finally:
        conn.close()


if __name__ == "__main__":
    main()