import time
import json
import requests
from .database_service import get_cursor, close_cursor

# ------------------ Raw Debtors ------------------
def get_raw_debtors():
    cur = get_cursor(dictionary=True)
    cur.execute("""
        SELECT GSTIN_NO
        FROM gstin_details
        WHERE GSTIN_NO IS NOT NULL
    """)
    rows = cur.fetchall()
    close_cursor(cur)
    return rows

# ------------------ GST API ------------------
def get_debtor_gst_details(gstins: list[str]) -> list[dict]:
    all_gst_data: list[dict] = []
    GST_API_URL = "https://erp.splcg.com/api/method/india_compliance.gst_india.utils.gstin_info.get_gstin_info"
    HEADERS = {
        "Accept": "application/json",
        "Accept-Language": "en-US,en;q=0.6",
        "Connection": "keep-alive",
        "Authorization": "token 84d701de21d2334:1b36f03aee9572b",
        "Cookie": "sid=Guest"
    }

    total = len(gstins)
    batch_size = 5

    # Process all GSTINs in batches
    for batch_start in range(0, total, batch_size):
        batch = gstins[batch_start: batch_start + batch_size]

        for i, gstin in enumerate(batch, start=batch_start + 1):
            print(f"{i}/{total}: ", end="")

            if not gstin or "gstin" in gstin.lower():
                print(f"Skipping invalid GSTIN entry: {gstin}")
                continue

            gstin = gstin.strip().split("_")[0]
            print(f"Calling GST API for: {gstin}... ", end="")

            try:
                response = requests.post(
                    GST_API_URL,
                    headers=HEADERS,
                    data={"gstin": gstin},
                    timeout=15
                )
                if response.status_code == 200:
                    all_gst_data.append({
                        "gstin": gstin,
                        "data": response.json().get("message", {}),
                        "exception": None
                    })
                    print("successfully fetched data")
                else:
                    all_gst_data.append({
                        "gstin": gstin,
                        "error": f"API failed with status {response.status_code}"
                    })
                    print("Failed to get GST data")
            except Exception as e:
                all_gst_data.append({
                    "gstin": gstin,
                    "exception": str(e),
                    "data": None
                })
            time.sleep(2)  # Sleep between API calls

    return all_gst_data

# ------------------ JSON Storage ------------------
def save_debtors_master(all_gst_data):
    with open("debtors.json", "w", encoding="utf-8") as f:
        json.dump(all_gst_data, f, indent=4)
    print("\nALL GST DATA stored in debtors.json")

def load_debtors() -> list[dict]:
    try:
        with open("debtors.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return []

# ------------------ Database Tables ------------------
def create_debtors_tables():
    cur = get_cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS debtors_master (
            id INT AUTO_INCREMENT PRIMARY KEY,
            gstin VARCHAR(20) NOT NULL UNIQUE,
            business_name VARCHAR(255) NOT NULL,
            gst_category VARCHAR(150) NOT NULL,
            status VARCHAR(50) NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS debtors_address (
            id INT AUTO_INCREMENT PRIMARY KEY,
            debtor_id INT NOT NULL,
            is_permanent BOOLEAN NOT NULL DEFAULT 0,
            address_line1 VARCHAR(255) NOT NULL,
            address_line2 VARCHAR(255),
            city VARCHAR(100),
            state VARCHAR(100),
            pincode VARCHAR(10),
            country VARCHAR(100)
        )
    """)
    close_cursor(cur)

# ------------------ Insert Debtors ------------------
def insert_debtors(debtors: list[dict]):
    cur = get_cursor()
    # Filter out invalid or duplicate GSTINs
    seen = set()
    valid_debtors = []
    for d in debtors:
        gstin = d.get('gstin')
        if gstin and gstin.strip() != "" and gstin not in seen:
            seen.add(gstin)
            valid_debtors.append(d)

    if not valid_debtors:
        print("No valid GSTINs to insert.")
        close_cursor(cur)
        return

    cur.executemany("""
        INSERT IGNORE INTO debtors_master (gstin, business_name, gst_category, status)
        VALUES (%s, %s, %s, %s)
    """, [
        (
            debtor.get('gstin').strip(),
            debtor.get('data', {}).get('business_name', 'N/A'),
            debtor.get('data', {}).get('gst_category', 'N/A'),
            debtor.get('data', {}).get('status', 'N/A')
        ) for debtor in valid_debtors
    ])
    close_cursor(cur)

# ------------------ Main Sanitization ------------------
def create_sanitized_debtors_masters():
    raw_debtors = get_raw_debtors()
    existing_debtors = load_debtors()

    existing_gstins = [debtor.get('gstin') for debtor in existing_debtors if debtor.get('gstin')]
    new_gstins = [row[0] for row in raw_debtors if row[0] and row[0] not in existing_gstins]

    print(f"🔍 New GSTINs found: {len(new_gstins)}")

    if not new_gstins:
        print("No new GSTINs to process.")
        return

    new_debtors = get_debtor_gst_details(new_gstins)
    insert_debtors(new_debtors)

    all_debtors = existing_debtors + new_debtors
    save_debtors_master(all_debtors)
