from pathlib import Path

from models.account import Account
from models.extract import Extract
from services.entries_service import get_entries
from services.export_service import get_csv_entries, save_as_file, archive_files
from services.accounts_service import load_accounts_from_csv, load_accounts_dict_from_csv, load_items_from_csv, load_items_dict_from_csv, load_all_parties_from_csv

company_name = 'Unit-2'
company_abbreviation = 'U2'

suppliers_path = "sources/masters/Supplier.csv"
customers_path = "sources/masters/Customer.csv"

source_path = f"sources/{company_abbreviation}"
coa_dict_path = f"{source_path}/masters/account_dict.csv"
coa_path = f"{source_path}/masters/chart_of_accounts.csv"
items_list_path = f"{source_path}/masters/item_list.csv"
items_dict_path = f"{source_path}/masters/item_dict.csv"

# Dynamically discover all the .xlsx files in the sources directory and exclude temporary files (those starting with '~').
sources_dir = Path(source_path)
source_excels = [
    str(p)
    for pattern in ('*.xls', '*.xlsx')
    for p in sorted(sources_dir.glob(pattern))
    if not p.name.startswith('~')
]

invalid_accounts = []
invalid_items = []

parties = load_all_parties_from_csv(suppliers_path, customers_path)
accounts = load_accounts_from_csv(coa_path)
accounts_dict = load_accounts_dict_from_csv(coa_dict_path)
items_list = load_items_from_csv(items_list_path)
items_dict = load_items_dict_from_csv(items_dict_path)

extracts: list[Extract] = []

def get_extract_from_excel(source_excel: str):
  extract = get_entries(source_excel, accounts, accounts_dict, parties, items_list, items_dict, company_name, company_abbreviation) # pyright: ignore[reportArgumentType]

  if any(extract.invalid_accounts):
    for account in extract.invalid_accounts:
      if account not in invalid_accounts:
        invalid_accounts.append(account)

  if hasattr(extract, "invalid_items") and any(extract.invalid_items):
    for item in extract.invalid_items:
        if item not in invalid_items:
            invalid_items.append(item)

  return extract


def save_extracts_to_file(extract: Extract, accounts: list[Account]):
  je, pe, pi = get_csv_entries(extract.entries, accounts)
  je_filename = save_as_file(je, f"journal_entries_{extract.source_filename}")
  pe_filename = save_as_file(pe, f"payment_entries_{extract.source_filename}")
  pi_filename = save_as_file(pi, f"purchase_invoices_{extract.source_filename}")

  zip_path = archive_files([je_filename, pe_filename, pi_filename], extract.source_filename)

  return je_filename, pe_filename, pi_filename, zip_path


if __name__ == "__main__":
  for source_excel in source_excels:
    extract = get_extract_from_excel(source_excel)
    extracts.append(extract)

  if any(invalid_accounts):
    print("Some accounts that are not part of the Chart of Accounts were found. Skipping saving to files")
    save_as_file(invalid_accounts, f"accounts_not_found")

  if any(invalid_items):
    print("Some items that are not part of the Item List were found.")
    save_as_file(invalid_items, "items_not_found")

  if not invalid_accounts and not invalid_items:
    for extract in extracts:
        save_extracts_to_file(extract, accounts)
  else:
      print("Skipping saving main files due to invalid entries.")
