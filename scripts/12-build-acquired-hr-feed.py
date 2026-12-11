#!/usr/bin/env python3
"""Turn an Entra ID "Download users" export into the HR feed for the acquired company
(Cedarline Health Analytics, fictional), in the same columns as the Meridian HR feed.

  python3 12-build-acquired-hr-feed.py <entra-export.csv>

Keeps only the people: member users that are cloud-only (not synced from meridian.lab),
not guests, not admin/service/test accounts, with a first and last name.
The tenant's UPNs/domain are NOT copied: email becomes first.last@cedarline.lab.
Departments, titles and managers are assigned deterministically so every run gives the same result:
the acquired staff are folded into Meridian's departments and report to existing Meridian managers.
Output: /opt/iiq-hr/acquired_hr_feed.csv
"""
import csv, hashlib, re, sys
from collections import Counter

SRC = sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)
OUT = "/opt/iiq-hr/acquired_hr_feed.csv"
MERIDIAN = "/opt/iiq-hr/meridian_hr_feed.csv"
COMPANY, DOMAIN, LOCATION, CLOSE_DATE = "Cedarline Health Analytics", "cedarline.lab", "Madison", "2026-12-01"
SKIP_WORDS = re.compile(r"admin|svc|service|test|sync|break.?glass|emergency|on-premises|directory|guest|demo|lab|bot|account|mailbox|room|shared|noreply", re.I)

# Meridian department: (weight, cost center, titles)  - same departments/titles as the Meridian feed
DEPTS = {
 "Clinical Operations": (20, "CC-1100", ["Registered Nurse", "Clinical Coordinator", "Medical Assistant", "Care Navigator"]),
 "Patient Access": (10, "CC-1200", ["Patient Access Representative", "Scheduling Specialist", "Insurance Verifier"]),
 "Revenue Cycle": (10, "CC-1300", ["Medical Coder", "Billing Specialist", "Claims Analyst", "Collections Specialist"]),
 "Pharmacy": (5, "CC-1400", ["Pharmacist", "Pharmacy Technician"]),
 "Customer Support": (8, "CC-2100", ["Support Specialist", "Senior Support Specialist"]),
 "Finance": (6, "CC-3100", ["Accountant", "Financial Analyst", "Payroll Specialist", "AP Specialist"]),
 "Human Resources": (4, "CC-3200", ["HR Business Partner", "Recruiter", "Benefits Specialist", "HR Coordinator"]),
 "Legal and Compliance": (3, "CC-3300", ["Compliance Analyst", "Privacy Officer", "Paralegal"]),
 "Internal Audit": (1, "CC-3400", ["IT Auditor", "Internal Auditor"]),
 "Infrastructure": (5, "CC-4100", ["Windows Server Engineer", "Linux Engineer", "Network Engineer", "Cloud Engineer"]),
 "Identity Security": (2, "CC-4200", ["IAM Analyst", "Security Analyst", "SOC Analyst"]),
 "Payments Apps": (5, "CC-4300", ["Software Engineer", "QA Engineer", "Business Analyst"]),
 "Service Desk": (5, "CC-4400", ["Service Desk Analyst", "Desktop Technician"]),
 "Sales and Marketing": (6, "CC-5100", ["Account Executive", "Marketing Specialist", "Sales Operations Analyst"]),
 "Facilities": (3, "CC-6100", ["Facilities Technician", "Logistics Coordinator"]),
}
BUCKETS = [d for d, (w, _, _) in DEPTS.items() for _ in range(w)]

def h(s, salt):  # stable pseudo-random number from the Entra object id
    return int(hashlib.sha256((salt + s).encode()).hexdigest(), 16)

# a Meridian manager per department = the manager most active staff in that department report to
with open(MERIDIAN, newline="") as fh:
    mer = list(csv.DictReader(fh))
fields = list(mer[0].keys())
mgr = {d: Counter(r["managerId"] for r in mer if r["department"] == d and r["status"] == "Active").most_common(1)[0][0]
       for d in DEPTS}

with open(SRC, newline="", encoding="utf-8-sig") as fh:
    src = list(csv.DictReader(fh))

skipped, people = Counter(), []
for u in src:
    name = (u.get("displayName") or "").strip()
    upn = u.get("userPrincipalName") or ""
    if (u.get("userType") or "").lower() != "member" or "#EXT#" in upn.upper():
        skipped["guest / not a member"] += 1; continue
    if (u.get("onPremisesSyncEnabled") or "").strip().lower() in ("true", "yes"):
        skipped["synced from meridian.lab"] += 1; continue
    if SKIP_WORDS.search(name) or SKIP_WORDS.search(upn.split("@")[0]):
        skipped["admin / service / test account"] += 1; continue
    if "," in name:
        last, first = [p.strip() for p in name.split(",", 1)]
    else:
        parts = name.split()
        first, last = (parts[0], " ".join(parts[1:])) if len(parts) >= 2 else ("", "")
    if not re.search(r"[A-Za-z]", first) or not re.search(r"[A-Za-z]", last):
        skipped["no first + last name"] += 1; continue
    people.append((u.get("id") or upn, first, last))

people.sort(key=lambda p: p[0])          # stable order by Entra object id -> stable employee IDs
rows, used = [], set()
for i, (oid, first, last) in enumerate(people, start=1):
    dept = BUCKETS[h(oid, "dept") % len(BUCKETS)]
    _, cc, titles = DEPTS[dept]
    title = titles[h(oid, "title") % len(titles)]
    local = re.sub(r"[^a-z.]", "", f"{first}.{last}".lower().replace(" ", ".")) or f"user{i}"
    base, n = local, 2
    while local in used:
        local, n = f"{base}{n}", n + 1
    used.add(local)
    r = {k: "" for k in fields}
    r.update({"employeeId": f"A{i:05d}", "firstName": first, "lastName": last, "displayName": f"{first} {last}",
              "email": f"{local}@{DOMAIN}", "department": dept, "jobTitle": title,
              "jobCode": "J-" + "".join(w[0] for w in title.split()).upper(), "location": LOCATION,
              "costCenter": cc, "managerId": mgr[dept], "employeeType": "Employee", "status": "Active",
              "hireDate": CLOSE_DATE, "terminationDate": "", "company": COMPANY})
    rows.append(r)

with open(OUT, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=fields)
    w.writeheader(); w.writerows(rows)

print(f"Entra export rows: {len(src)}")
for k, v in skipped.most_common():
    print(f"  skipped {v:4} {k}")
print(f"Acquired staff written: {len(rows)}  ->  {OUT}")
print(f"Employee IDs: {rows[0]['employeeId']} .. {rows[-1]['employeeId']}" if rows else "none")
print("By department:", dict(Counter(r["department"] for r in rows).most_common()))
