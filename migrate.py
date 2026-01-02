from services.database.load_entries import load_into_db
from services.database.sanitize_entries import create_sanitized_debtors_masters

def main():
    load_into_db()
    create_sanitized_debtors_masters()

if __name__ == "__main__":
    main()
