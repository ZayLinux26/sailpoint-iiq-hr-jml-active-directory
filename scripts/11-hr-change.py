#!/usr/bin/env python3
"""Simulate HR events in the Meridian HR feed (/opt/iiq-hr/meridian_hr_feed.csv) for JML demos.

  hr-change.py joiner <First> <Last> "<Department>" "<Job Title>"
  hr-change.py mover  <EmployeeId> "<New Department>" "<New Job Title>"
  hr-change.py leaver <EmployeeId>
  hr-change.py show   <EmployeeId>

A timestamped backup of the feed is written to /opt/iiq-hr/backup/ before every change.
"""
import csv, os, shutil, sys, datetime
from collections import Counter

FEED = "/opt/iiq-hr/meridian_hr_feed.csv"
BACKUP = "/opt/iiq-hr/backup"
today = datetime.date.today().isoformat()

with open(FEED, newline="") as fh:
    rows = list(csv.DictReader(fh))
fields = list(rows[0].keys())
by_id = {r["employeeId"]: r for r in rows}

def dept_profile(dept):
    """Most common manager / location / cost center among active staff in a department."""
    active = [r for r in rows if r["department"] == dept and r["status"] == "Active"]
    if not active:
        sys.exit(f"No active staff in department '{dept}'. Departments: {sorted({r['department'] for r in rows})}")
    top = lambda k: Counter(r[k] for r in active).most_common(1)[0][0]
    return {"managerId": top("managerId"), "location": top("location"), "costCenter": top("costCenter")}

def show(r, label):
    keys = ["employeeId", "displayName", "department", "jobTitle", "managerId", "status", "hireDate", "terminationDate"]
    print(f"{label:7}" + " | ".join(f"{k}={r.get(k, '')}" for k in keys))

def save():
    os.makedirs(BACKUP, exist_ok=True)
    dst = os.path.join(BACKUP, f"meridian_hr_feed.{datetime.datetime.now():%Y%m%d-%H%M%S}.csv")
    shutil.copy2(FEED, dst)
    with open(FEED, "w", newline="") as fh:   # rewrite in place keeps owner/permissions
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"Saved. Backup: {dst}. Rows now: {len(rows)}")

cmd = sys.argv[1] if len(sys.argv) > 1 else ""
if cmd == "joiner" and len(sys.argv) == 6:
    first, last, dept, title = sys.argv[2:6]
    new_id = "E%05d" % (max(int(r["employeeId"][1:]) for r in rows) + 1)
    r = {k: "" for k in fields}
    r.update(dept_profile(dept))
    r.update({"employeeId": new_id, "firstName": first, "lastName": last, "displayName": f"{first} {last}",
              "email": f"{first[0]}{last}".lower() + "@meridian.lab", "department": dept, "jobTitle": title,
              "employeeType": "Employee", "status": "Active", "hireDate": today,
              "company": rows[0].get("company", "Meridian Health Partners")})
    if "jobCode" in r and not r["jobCode"]:
        r["jobCode"] = by_id[r["managerId"]].get("jobCode", "") if r["managerId"] in by_id else ""
    rows.append(r); show(r, "NEW"); save()
elif cmd == "mover" and len(sys.argv) == 5:
    r = by_id.get(sys.argv[2]) or sys.exit("No such employeeId")
    show(r, "BEFORE")
    r.update(dept_profile(sys.argv[3])); r["department"] = sys.argv[3]; r["jobTitle"] = sys.argv[4]
    show(r, "AFTER"); save()
elif cmd == "leaver" and len(sys.argv) == 3:
    r = by_id.get(sys.argv[2]) or sys.exit("No such employeeId")
    show(r, "BEFORE")
    r["status"] = "Terminated"; r["terminationDate"] = today
    show(r, "AFTER"); save()
elif cmd == "show" and len(sys.argv) == 3:
    show(by_id.get(sys.argv[2]) or sys.exit("No such employeeId"), "ROW")
else:
    sys.exit(__doc__)
