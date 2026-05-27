#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import csv
import os
import pymysql


def export_table(connection, table_name: str, output_path: str):
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT * FROM `{table_name}`")
        rows = cursor.fetchall()
        field_names = [d[0] for d in cursor.description]

    out_dir = os.path.dirname(output_path)
    if out_dir and not os.path.exists(out_dir):
        os.makedirs(out_dir, exist_ok=True)

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=field_names)
        writer.writeheader()
        writer.writerows(rows)


def main():
    conn = pymysql.connect(
        host="127.0.0.1",
        user="api_user",
        password="",
        database="cloud",
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )
    try:
        export_table(conn, "machine_room", os.path.join("projects", "drive", "scripts", "machine_room.csv"))
        export_table(conn, "oil_generator", os.path.join("projects", "drive", "scripts", "oil_generator.csv"))
        print("导出完成：projects/drive/scripts/machine_room.csv, projects/drive/scripts/oil_generator.csv")
    finally:
        conn.close()


if __name__ == "__main__":
    main()