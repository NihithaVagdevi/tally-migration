import sys
import difflib
from typing import List, Any
import pandas as pd
import mariadb
import os
import traceback

# ================= CONFIG =================
EXCEL_PATH = r"C:\Users\nihit\Downloads\U2AddressBook-Debtors.xlsx"

DB_HOST = "localhost"
DB_PORT = 3306
DB_USER = "root"
DB_PASS = "mariadb-pw"
DB_NAME = "address_book"
TABLE_NAME = "gstin_details"

TARGET_COLUMNS = [
    "Party_name",
    "Addrees_Line_1",
    "Addrees_Line_2",
    "Addrees_Line_3",
    "Addrees_Line_4",
    "Addrees_Line_5",
    "Country_Origin",
    "State",
    "Pin_Code",
    "Contact_Person",
    "Phone_No_1",
    "Phone_No_2",
    "Phone_No_3",
    "Email_1",
    "Email_2",
    "TIN_No",
    "GSTIN_No",
    "PAN_No",
]

# ================= HELPERS =================
def normalize(s: str) -> str:
    return "".join(ch.lower() for ch in (s or "") if ch.isalnum())

def guess_mapping(df_cols: Any, target_cols: List[str]):
    df_cols_list = list(df_cols)
    lower_map = {c.lower(): c for c in df_cols_list}
    norm_map = {normalize(c): c for c in df_cols_list}
    mapping = {}

    for tgt in target_cols:
        tgt_lower = tgt.lower()
        tgt_norm = normalize(tgt)

        if tgt_lower in lower_map:
            mapping[tgt] = lower_map[tgt_lower]
            continue

        candidates = [c for c in df_cols_list if tgt_lower in c.lower() or c.lower() in tgt_lower]
        if candidates:
            mapping[tgt] = sorted(candidates, key=len)[0]
            continue

        if tgt_norm and tgt_norm in norm_map:
            mapping[tgt] = norm_map[tgt_norm]
            continue

        close = difflib.get_close_matches(tgt, df_cols_list, n=1, cutoff=0.55)
        if close:
            mapping[tgt] = close[0]
            continue

        mapping[tgt] = ""

    return mapping

# ================= DB =================
def create_database_if_needed():
    conn = mariadb.connect(
        user=DB_USER,
        password=DB_PASS,
        host=DB_HOST,
        port=DB_PORT
    )
    cur = conn.cursor()
    cur.execute(
        f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` "
        "CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci"
    )
    conn.commit()
    cur.close()
    conn.close()
    print(f"[OK] Database `{DB_NAME}` ready.")

def create_table_if_needed(cur):
    col_defs = []
    for col in TARGET_COLUMNS:
        if col == "Pin_Code":
            col_defs.append(f"`{col}` VARCHAR(60)")
        else:
            col_defs.append(f"`{col}` VARCHAR(100)")

    create_sql = f"""
    CREATE TABLE IF NOT EXISTS `{TABLE_NAME}` (
        id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
        {', '.join(col_defs)},
        PRIMARY KEY (id),
        UNIQUE KEY uniq_gstin (`GSTIN_No`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """
    cur.execute(create_sql)

def insert_rows(cur, rows):
    cols_sql = ", ".join(f"`{c}`" for c in TARGET_COLUMNS)
    placeholders = ", ".join("?" for _ in TARGET_COLUMNS)
    sql = f"""
        INSERT IGNORE INTO `{TABLE_NAME}`
        ({cols_sql})
        VALUES ({placeholders})
    """
    cur.executemany(sql, rows)

# ================= MAIN =================
def load_into_db():
    print("=== Import started ===")

    if not os.path.isfile(EXCEL_PATH):
        print(f"[ERROR] Excel file not found: {EXCEL_PATH}")
        sys.exit(1)

    #  KEY FIX: correct header row
    df = pd.read_excel(
        EXCEL_PATH,
        header=8,           # <-- IMPORTANT
        dtype=str,
        engine="openpyxl"
    )

    #  Clean column names
    df.columns = (
        df.columns
        .str.strip()
        .str.replace(" ", "_")
        .str.replace("-", "_")
        .str.replace(".", "", regex=False)
    )

    #  Clean values
    df = df.fillna("").astype(str)
    df = df.map(lambda x: x.strip() if isinstance(x, str) else x)

    print(f"[OK] Rows read: {len(df)}")
    print("Excel headers:")
    for c in df.columns:
        print(" -", c)

    mapping = guess_mapping(df.columns, TARGET_COLUMNS)

    print("\nColumn Mapping:")
    for k, v in mapping.items():
        print(f"{k:20} <- {v or '[NOT FOUND]'}")

    rows = []
    for i in range(len(df)):
        row = []
        for tgt in TARGET_COLUMNS:
            src = mapping.get(tgt, "")
            row.append(df.at[i, src] if src else "")
        rows.append(row)

    print("\nPreview first 5 rows:")
    for r in rows[:5]:
        print(r)

    create_database_if_needed()

    conn = mariadb.connect(
        user=DB_USER,
        password=DB_PASS,
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME
    )
    cur = conn.cursor()

    create_table_if_needed(cur)
    conn.commit()

    print(f"\nInserting {len(rows)} rows...")
    insert_rows(cur, rows)
    conn.commit()

    print("[OK] Insert completed")

    cur.close()
    conn.close()
    print("=== Import finished ===")


if __name__ == "__main__":
    try:
        load_into_db()
    except Exception as e:
        print("[FATAL ERROR]", e)
        traceback.print_exc()
