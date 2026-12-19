# LIVE LINK : https://nirmanix-erp.onrender.com/


# NIRMANIX Manufacturing ERP — Complete Local Edition

NIRMANIX is a Django-based manufacturing operations application designed around a garments factory demo workflow. This package replaces the earlier incomplete MVP and fixes the Django template issue by preparing table columns and row values in Python views (templates do not access `_meta`).

## Included modules
- Dashboard with live database KPIs, low-stock watch and recent work orders
- Finished products
- Raw materials and stock levels
- Bill of Materials (BOM), per-unit consumption and wastage allowance
- Suppliers
- Machines
- Production planning
- Work orders with BOM material issue and stock deduction
- Quality inspections with accepted/rejected quantity validation
- Finished goods receipt after QC finalization
- Purchase orders with partial/full receiving and weighted average material cost
- Stock movement ledger
- Production costing (material, labour, overhead)
- Machine maintenance
- Reports and CSV export
- Django admin and login/logout

## Requirements
- Windows 10/11
- Python 3.10 or newer
- Internet connection for the first installation of Django and Bootstrap CDN (the application itself runs locally)

## Install and run (Windows PowerShell)
Open the extracted `NIRMANIX-Manufacturing-ERP-Complete` folder in VS Code. Make sure the terminal is in the same folder as `manage.py`.

```powershell
py -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations manufacturing
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo
python manage.py runserver
```

Open:
- Application: http://127.0.0.1:8000/
- Admin: http://127.0.0.1:8000/admin/

If PowerShell activation is blocked, use Command Prompt instead:
```bat
.venv\Scripts\activate.bat
```

## Suggested first workflow
1. Sign in and review the Dashboard.
2. Open Suppliers, Raw Materials, Finished Products and Machines. Demo records are created by `seed_demo`.
3. Open Bill of Materials and verify the sample shirt recipe.
4. Open Work Orders. The sample work order is released but materials are not yet issued.
5. Click **Issue BOM**. The application checks all required quantities first, then deducts raw materials and writes stock movement ledger entries in one database transaction.
6. Use **Send to QC** to record produced quantity and move the order to QC pending.
7. Create a Quality Control inspection. `inspected = accepted + rejected` must hold.
8. Return to Work Orders and click **Finalize QC**. Accepted units are added to finished-goods stock and the work order is completed.
9. Create a Purchase Order and use **Receive** to receive a full or partial quantity into raw-material stock.
10. Add a Production Cost record to enter labour and overhead cost; material cost is populated when BOM materials are issued.
11. Review Reports & Analytics and export a CSV report.

## Important operational notes
- Work-order BOM material issue and purchase receipt are atomic database operations.
- Work-order finalization requires a QC inspection covering the produced quantity.
- The demo is a local development application. It is not certified or production-hardened for real factory use.
- Before deployment: use PostgreSQL, configure a secure secret key, set `DEBUG=False`, configure HTTPS/allowed hosts, add role-based permissions and audit trails, add automated tests, backups, and deployment monitoring.
- Do not share admin credentials or deploy with the default development secret key.
