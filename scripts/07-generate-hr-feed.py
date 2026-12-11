#!/usr/bin/env python3
# 07-generate-hr-feed.py - builds the synthetic "Meridian Health Partners" HR feed (4,500 people)
# that IIQ treats as its authoritative source. Seeded, so every run produces the same people.
# Output: /opt/iiq-hr/meridian_hr_feed.csv
import csv, os, random, datetime
random.seed(4500)
OUT = "/opt/iiq-hr/meridian_hr_feed.csv"
TOTAL = 4500
FIRST = """James Mary Robert Patricia John Jennifer Michael Linda David Elizabeth William Barbara Richard Susan Joseph
Jessica Thomas Sarah Charles Karen Christopher Lisa Daniel Nancy Matthew Betty Anthony Sandra Mark Margaret Donald Ashley
Steven Kimberly Andrew Emily Paul Donna Joshua Michelle Kenneth Carol Kevin Amanda Brian Melissa George Deborah Timothy
Stephanie Ronald Rebecca Jason Laura Edward Sharon Jeffrey Cynthia Ryan Kathleen Jacob Amy Gary Angela Nicholas Shirley
Eric Brenda Jonathan Emma Stephen Anna Larry Pamela Justin Nicole Scott Samantha Brandon Katherine Benjamin Christine
Samuel Debra Gregory Rachel Alexander Carolyn Patrick Janet Frank Maria Raymond Olivia Jack Heather Dennis Helen Jerry
Catherine Tyler Diane Aaron Julie Jose Victoria Adam Joyce Nathan Lauren Henry Kelly Zachary Christina Douglas Ruth Peter
Joan Kyle Virginia Noah Judith Ethan Evelyn Jeremy Hannah Walter Andrea Christian Megan Keith Cheryl Roger Jacqueline
Terry Martha Austin Madison Sean Teresa Gerald Gloria Carl Sara Harold Janice Dylan Ann Arthur Kathryn Lawrence Abigail
Jordan Sophia Jesse Frances Bryan Jean Billy Alice Bruce Judy Gabriel Isabella Joe Julia Logan Grace Alan Amber Juan
Denise Albert Danielle Willie Marilyn Elijah Beverly Wayne Charlotte Randy Natalie Vincent Theresa Mason Diana Roy Brittany
Ralph Doris Bobby Kayla Russell Alexis Bradley Lori Philip Marie Eugene Priya Wei Aisha Mohammed Fatima Luis Carmen Hiro
Yuki Omar Leila Ravi Anjali Chen Mei Kwame Ama Diego Sofia Mateo Valentina Ivan Olga Tariq Noor Jamal Imani""".split()
LAST = """Smith Johnson Williams Brown Jones Garcia Miller Davis Rodriguez Martinez Hernandez Lopez Gonzalez Wilson Anderson
Thomas Taylor Moore Jackson Martin Lee Perez Thompson White Harris Sanchez Clark Ramirez Lewis Robinson Walker Young Allen
King Wright Scott Torres Nguyen Hill Flores Green Adams Nelson Baker Hall Rivera Campbell Mitchell Carter Roberts Gomez
Phillips Evans Turner Diaz Parker Cruz Edwards Collins Reyes Stewart Morris Morales Murphy Cook Rogers Gutierrez Ortiz
Morgan Cooper Peterson Bailey Reed Kelly Howard Ramos Kim Cox Ward Richardson Watson Brooks Chavez Wood James Bennett Gray
Mendoza Ruiz Hughes Price Alvarez Castillo Sanders Patel Myers Long Ross Foster Jimenez Powell Jenkins Perry Russell
Sullivan Bell Coleman Butler Henderson Barnes Gonzales Fisher Vasquez Simmons Romero Jordan Patterson Alexander Hamilton
Graham Reynolds Griffin Wallace Moreno West Cole Hayes Bryant Herrera Gibson Ellis Tran Medina Aguilar Stevens Murray Ford
Castro Marshall Owens Harrison Fernandez McDonald Woods Washington Kennedy Wells Vargas Henry Chen Freeman Webb Tucker
Guzman Burns Crawford Olson Simpson Porter Hunter Gordon Mendez Silva Shaw Snyder Mason Dixon Munoz Hunt Hicks Holmes
Palmer Wagner Black Robertson Boyd Rose Stone Salazar Fox Warren Mills Meyer Rice Schmidt Garza Daniels Ferguson Nichols
Stephens Soto Weaver Ryan Gardner Payne Grant Dunn Kelley Spencer Hawkins Arnold Pierce Vazquez Hansen Peters Santos Hart
Bradley Knight Elliott Cunningham Duncan Armstrong Hudson Carroll Lane Riley Andrews Alvarado Ray Delgado Berry Perkins
Hoffman Johnston Matthews Pena Richards Contreras Willis Carpenter Lawrence Sandoval Okafor Novak Nakamura Singh Kowalski
Osei Haddad Ivanova Lindqvist Moreau Rossi Yamamoto Abubakar Mensah Kaur Gupta Shah Park Choi Wu Zhang Huang Ali Khan""".split()

# department: (share of headcount, cost center, job titles [manager title first])
DEPTS = {
 "Clinical Operations":   (0.20, "CC-1100", ["Clinical Operations Manager","Registered Nurse","Clinical Coordinator","Medical Assistant","Care Navigator"]),
 "Patient Access":        (0.10, "CC-1200", ["Patient Access Manager","Patient Access Representative","Scheduling Specialist","Insurance Verifier"]),
 "Revenue Cycle":         (0.10, "CC-1300", ["Revenue Cycle Manager","Medical Coder","Billing Specialist","Claims Analyst","Collections Specialist"]),
 "Pharmacy":              (0.05, "CC-1400", ["Pharmacy Manager","Pharmacist","Pharmacy Technician"]),
 "Customer Support":      (0.08, "CC-2100", ["Support Manager","Support Specialist","Senior Support Specialist"]),
 "Finance":               (0.06, "CC-3100", ["Finance Manager","Accountant","Financial Analyst","Payroll Specialist","AP Specialist"]),
 "Human Resources":       (0.04, "CC-3200", ["HR Manager","HR Business Partner","Recruiter","Benefits Specialist","HR Coordinator"]),
 "Legal and Compliance":  (0.03, "CC-3300", ["Compliance Manager","Compliance Analyst","Privacy Officer","Paralegal","Counsel"]),
 "Internal Audit":        (0.01, "CC-3400", ["Audit Manager","IT Auditor","Internal Auditor"]),
 "Infrastructure":        (0.05, "CC-4100", ["Infrastructure Manager","Windows Server Engineer","Linux Engineer","AD Engineer","Network Engineer","Cloud Engineer"]),
 "Identity Security":     (0.02, "CC-4200", ["Security Manager","PAM Engineer","IAM Analyst","Security Analyst","SOC Analyst"]),
 "Payments Apps":         (0.05, "CC-4300", ["Application Manager","Application Owner","Software Engineer","QA Engineer","Business Analyst"]),
 "Service Desk":          (0.05, "CC-4400", ["Service Desk Manager","Service Desk Analyst","Desktop Technician"]),
 "Sales and Marketing":   (0.06, "CC-5100", ["Sales Manager","Account Executive","Marketing Specialist","Sales Operations Analyst"]),
 "Facilities":            (0.03, "CC-6100", ["Facilities Manager","Facilities Technician","Security Officer","Logistics Coordinator"]),
}
LOCATIONS = ["Chicago HQ"]*5 + ["Nashville"]*3 + ["Denver"]*2 + ["Phoenix"]*2 + ["Remote"]*2
# the 7 people already in meridian.lab AD (Repo 2) - same names/titles so IIQ can correlate them
EXISTING = [("Ana","Reyes","PAM Engineer","Identity Security"),("Daniel","Okafor","Security Manager","Identity Security"),
            ("Mei","Chen","AD Engineer","Infrastructure"),("Sanjay","Patel","Windows Server Engineer","Infrastructure"),
            ("Lena","Novak","Linux Engineer","Infrastructure"),("Rafael","Silva","Application Owner","Payments Apps"),
            ("Kara","Brooks","IT Auditor","Internal Audit")]

# reserve the existing AD logins so they keep their exact names (a.reyes, m.chen, ...)
used_logins, rows, n = {f"{a[0]}.{b}".lower() for a, b, _, _ in EXISTING}, [], 1000
def new_person(first, last, dept, title, mgr, etype="Employee", status="Active", login=None):
    global n
    n += 1
    if login is None:
        base = f"{first[0]}.{last}".lower()
        login, i = base, 2
        while login in used_logins:
            login, i = f"{base}{i}", i + 1
        used_logins.add(login)
    hire = datetime.date(2026,11,1) - datetime.timedelta(days=random.randint(30, 365*15))
    term = ""
    if status == "Terminated":
        term = (hire + datetime.timedelta(days=random.randint(60, 2000)))
        term = min(term, datetime.date(2026,11,15)).isoformat()
    r = {"employeeId": f"E{n:05d}", "firstName": first, "lastName": last, "displayName": f"{first} {last}",
         "email": f"{login}@meridian.lab", "department": dept, "jobTitle": title,
         "jobCode": "J-" + "".join(w[0] for w in title.split()).upper(), "location": random.choice(LOCATIONS),
         "costCenter": DEPTS[dept][1] if dept in DEPTS else "CC-0001", "managerId": mgr, "employeeType": etype,
         "status": status, "hireDate": hire.isoformat(), "terminationDate": term, "company": "Meridian Health Partners"}
    rows.append(r)
    return r

def rand_name():
    return random.choice(FIRST), random.choice(LAST)

ceo = new_person("Evelyn", "Hart", "Finance", "Chief Executive Officer", "")
ceo["department"], ceo["costCenter"] = "Executive", "CC-0001"
for dept, (share, cc, titles) in DEPTS.items():
    f, l = rand_name()
    head = new_person(f, l, dept, "VP " + dept, ceo["employeeId"])
    size = round(TOTAL * share)
    managers = []
    for _ in range(max(1, size // 9)):
        f, l = rand_name()
        managers.append(new_person(f, l, dept, titles[0], head["employeeId"]))
    for ef, el, et, ed in EXISTING:
        if ed == dept:
            mgr = managers[0]["employeeId"]
            login = f"{ef[0]}.{el}".lower()
            new_person(ef, el, ed, et, head["employeeId"] if et.endswith("Manager") else mgr, login=login)
    while sum(1 for r in rows if r["department"] == dept) < size:
        f, l = rand_name()
        roll = random.random()
        etype = "Contractor" if roll < 0.08 else "Employee"
        s = random.random()
        status = "Terminated" if s < 0.03 else ("Leave of Absence" if s < 0.05 else "Active")
        new_person(f, l, dept, random.choice(titles[1:]), random.choice(managers)["employeeId"], etype, status)

# top up to exactly TOTAL
while len(rows) < TOTAL:
    d = random.choice(list(DEPTS))
    f, l = rand_name()
    mgrs = [r for r in rows if r["department"] == d and r["jobTitle"] == DEPTS[d][2][0]]
    new_person(f, l, d, random.choice(DEPTS[d][2][1:]), random.choice(mgrs)["employeeId"])

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

from collections import Counter
print(f"Wrote {len(rows)} people to {OUT}")
print("By status:   ", dict(Counter(r["status"] for r in rows)))
print("By type:     ", dict(Counter(r["employeeType"] for r in rows)))
print("Departments: ", len(set(r["department"] for r in rows)))
print("Existing AD people included:", [r["email"] for r in rows if (r["firstName"], r["lastName"]) in {(a, b) for a, b, _, _ in EXISTING}])
# end
