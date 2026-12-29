# Wholesale Distribution Company

## Procurement & Inventory Implementation

**Odoo 19 Community | December 2026**

## Project Overview

This project shows how Odoo ERP can help a wholesale electronics company manage purchases, inventory, vendor bills, and payments in one system.

The company and its data are fictional, but the system was set up, run, and tested in a real local Odoo environment. All payments are simulated.

The demo data and transactions were created in Odoo using Python scripts, then reviewed through the Odoo interface.

## Business Problem

The company uses separate spreadsheets to manage products, suppliers, purchases, and stock. This makes it difficult to track stock levels, avoid duplicate data, and match supplier bills with received goods.

The goal is to use Odoo to connect these business processes and keep the data in one place.

## Project Scope

- Document business requirements and map the current (AS-IS) and proposed (TO-BE) processes.
- Clean and import product and supplier data using Excel and CSV files.
- Set up 10 products, 3 suppliers, one warehouse, and 3 manual reordering rules.
- Run a complete Procure-to-Pay (P2P) process in Odoo.
- Test partial receipts, backorders, and billing based on received quantities.
- Check stock balances and document test results.
- Prepare a user manual.

## Business Workflow

```text
Request for Quotation (RFQ)
          ↓
Purchase Order (PO)
          ↓
Inventory Receipt
          ↓
Vendor Bill
          ↓
Payment
```

## Inventory and Reordering Rules

The reordering rules use minimum and maximum stock levels to help decide how much to buy.

| Product  | Opening Stock | Min | Max | Purchased | Final Stock |
| -------- | ------------: | --: | --: | --------: | ----------: |
| Laptop   |             3 |   5 |  20 |        17 |          20 |
| Keyboard |             5 |  10 |  50 |        45 |          50 |
| Mouse    |             8 |  15 |  60 |        52 |          60 |

The stock levels of the other seven products did not change.

## Test Results

The project was run and tested on 29 December 2026 using Odoo `19.0-20261223`.

| Result                                |  Actual |
| ------------------------------------- | ------: |
| Execution tests passed                |   15/15 |
| Final verification checks passed      |     8/8 |
| Confirmed purchase orders             |       2 |
| Completed receipts                    |       3 |
| Paid vendor bills                     |       2 |
| Units purchased                       |     114 |
| Total purchase amount (USD)           | $12,276 |
| Final stock quantity                  |     234 |
| Final stock value (USD)               | $17,420 |
| Unpaid balance on tested bills        |      $0 |
| Products with matching stock balances |   10/10 |

All recorded automated tests passed. An independent user training session and formal User Acceptance Testing (UAT) sign-off were not performed.

See the [acceptance report](reports/acceptance.md), [execution results](reports/evidence/execution.json), and [verification results](reports/evidence/verification.json).

## Screenshots

### Purchase Orders

![Confirmed purchase orders](screenshots/01_purchase_orders.png)

### Inventory Report

![Final stock report](screenshots/10_inventory_stock.png)

[View all project screenshots](screenshots/README.md).

## Project Documentation

| Document                  | Files                                                                             |
| ------------------------- | --------------------------------------------------------------------------------- |
| Project Documentation     | [PDF](docs/Project_Documentation.pdf) · [Word](docs/Project_Documentation.docx)   |
| Business Process Maps     | [AS-IS](process-maps/AS_IS.svg) · [TO-BE](process-maps/TO_BE.svg)                 |
| Product and Supplier Data | [Excel](data/Master_Data.xlsx)                                                    |
| Functional Test Cases     | [Excel](testing/Functional_Test_Cases.xlsx) · [CSV](testing/test_catalog.csv)     |
| End-User Manual           | [PDF](user-manual/End_User_Manual.pdf) · [Word](user-manual/End_User_Manual.docx) |
| Data Validation           | [JSON](reports/data_preflight.json)                                               |
| Issue Log                 | [CSV](reports/issue_log.csv)                                                      |
| Release Status            | [Report](reports/release_status.md)                                               |

## Tools and Technologies

- Odoo 19 Community (Purchase, Inventory and Invoicing)
- PostgreSQL 16
- Docker and Docker Compose
- Python 3.10 or later
- Microsoft Excel and CSV

## Run the Project Locally

Docker with Compose, Python, and internet access to Docker Hub are required for the initial setup.

Open a terminal in the project folder and run:

```powershell
python deployment/run.py init
python data/prepare.py
python deployment/run.py deploy
```

The setup creates local passwords in `.env`, prepares the data, starts PostgreSQL, sets up Odoo, creates the business records, and runs the tests.

Open [http://localhost:8069](http://localhost:8069), or use the port set in `WD_PORT` in `.env`.

- Username: `admin`
- Password: the value of `WD_ADMIN_PASSWORD` in `.env`

To start, check, or stop an existing setup:

```powershell
python deployment/run.py start
python deployment/run.py verify
python deployment/run.py stop
```

To view logs:

```powershell
python deployment/run.py logs
```

The `deploy` command is for the initial setup. Use `start` to reopen an existing system. Local passwords and runtime files are excluded from Git. Keep `.env` private and back up the data before removing any Docker volumes.

## Project Limitations

This is a local reference project, not a live client system. It uses sample data in USD, without taxes or real payments. Real business use requires further security, backup and recovery tests, and local accounting settings. The Docker image tags can change over time; the test results apply to the version used in the recorded run.

## References

- [Official Odoo 19 Documentation](https://www.odoo.com/documentation/19.0/)
- [Odoo Source Code](https://github.com/odoo/odoo/tree/19.0)
- [Official Odoo Docker Image](https://hub.docker.com/_/odoo)
