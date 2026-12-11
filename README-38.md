<a id="top"></a>

<div align="center">

# SailPoint IdentityIQ: HR-Driven Joiner, Mover, Leaver into Active Directory

**HR changes one row. IdentityIQ does the rest: 4,922 Active Directory accounts, built, moved and shut off from two HR feeds, with nobody touching AD.**

![SailPoint IdentityIQ](https://img.shields.io/badge/SailPoint_IdentityIQ-8.2p1-0033A1?style=for-the-badge)
![Red Hat](https://img.shields.io/badge/RHEL-9.9-EE0000?style=for-the-badge&logo=redhat&logoColor=white)
![Apache Tomcat](https://img.shields.io/badge/Tomcat-9.0.124-F8DC75?style=for-the-badge&logo=apachetomcat&logoColor=black)
![MySQL](https://img.shields.io/badge/MySQL-8.0.46-4479A1?style=for-the-badge&logo=mysql&logoColor=white)
![OpenJDK](https://img.shields.io/badge/OpenJDK-11-437291?style=for-the-badge&logo=openjdk&logoColor=white)
![Active Directory](https://img.shields.io/badge/Active_Directory-IQService-003366?style=for-the-badge&logo=windows&logoColor=white)
![Microsoft Entra ID](https://img.shields.io/badge/Microsoft_Entra_ID-Export-0078D4?style=for-the-badge&logo=microsoft&logoColor=white)
![Python](https://img.shields.io/badge/Python-3-3776AB?style=for-the-badge&logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)

[![Identities](https://img.shields.io/badge/HR_identities-5%2C039-2DA44E?style=for-the-badge)](#results)
[![AD accounts](https://img.shields.io/badge/AD_accounts_built_by_IIQ-4%2C922-2DA44E?style=for-the-badge)](#results)
[![JML](https://img.shields.io/badge/Joiner_Mover_Leaver-Proven_end_to_end-2DA44E?style=for-the-badge)](#results)
[![What broke](https://img.shields.io/badge/Things_that_broke-14-CF222E?style=for-the-badge)](#what-broke-and-how-i-fixed-it)

*Part 4 of the Meridian PAM and IGA Program. Previous: [Safes, LDAP RBAC and REST onboarding](https://github.com/ZayLinux26/cyberark-safes-rbac-rest-onboarding). Next: IIQ roles, SoD and certifications (planned)*

</div>

---

I installed SailPoint IdentityIQ 8.2 from the zip on a bare Red Hat server, patched it to 8.2p1, and made HR the only thing that decides who gets an Active Directory account. Two HR feeds go in: 4,500 synthetic Meridian employees and 538 staff from an acquired company, built from a real Entra ID export with the tenant scrubbed out. When HR adds a person, IdentityIQ creates their AD account and puts them in their department group. When HR moves them, the group swaps. When HR terminates them, the account is disabled, stamped and moved to a Disabled OU. Then I ran that same process for everyone at once and got 4,922 AD accounts with exactly the counts the HR files predicted.

This is the part of identity governance most companies get wrong first. Accounts get created from tickets, transfers keep their old access, and terminated people stay enabled for weeks because nobody told AD. Here, the HR feed is the source of truth and every change in AD traces back to a row in it. It was built in live systems over five sessions, each number below was checked against AD with PowerShell, and the design keeps custom code small on purpose, because the next project is migrating this to SailPoint Identity Security Cloud.

**Org scenario.** Meridian Health Partners is a fictional healthcare company with 16 departments, about 4,500 people and a domain called `meridian.lab`. It just bought Cedarline Health Analytics (also fictional), whose 538 staff now report into Meridian departments.

**Builds on.** [Part 1: CyberArk greenfield install and DR Vault](https://github.com/ZayLinux26/cyberark-self-hosted-pam-install) built the lab host, `meridian.lab`, DNS and the enterprise CA. [Part 2](https://github.com/ZayLinux26/cyberark-safes-rbac-rest-onboarding) added APP01 and the Meridian people and groups. This part adds IIQ01, an IdentityIQ server, and points it at the same domain.

> [!NOTE]
> SailPoint software, the IIQ zip and patch jar, and any license files are not in this repo. Everything here is configuration, scripts and evidence.

## Contents

- [What this gives a company](#what-this-gives-a-company)
- [What was asked for, and where it is](#what-was-asked-for-and-where-it-is)
- [Results](#results)
- [Architecture](#architecture)
- [Lab environment](#lab-environment)
- [Build walkthrough](#build-walkthrough)
- [What broke and how I fixed it](#what-broke-and-how-i-fixed-it)
- [Findings](#findings)
- [Design decisions](#design-decisions)
- [Configuration reference](#configuration-reference)
- [Honest wall](#honest-wall)
- [What I'd do next](#what-id-do-next)
- [Repo layout](#repo-layout)
- [Screenshot index](#screenshot-index)

---

## What this gives a company

| Enterprise problem | What this build does about it | Proof |
|---|---|---|
| New hires wait days for an account because someone has to read a ticket | HR adds a row. One refresh later the AD account exists, enabled, in the right OU and department group, with a random 20-character starting password | [29](screenshots/29-joiner-before-hr-new-hire.png), [30](screenshots/30-joiner-refresh-result.png), [31](screenshots/31-joiner-after-ad-account-created.png) |
| People change jobs and keep the old access forever | A department change in HR swaps the AD group, title and department. The old group is removed, not left behind | [33](screenshots/33-mover-hr-transfer.png), [34](screenshots/34-mover-after-ad-group-swapped.png) |
| Terminated people stay enabled in AD | HR status Terminated makes the identity inactive, which fires a Leaver event: account disabled, description stamped with the date, moved to `OU=Disabled`, groups gone | [35](screenshots/35-iiq-leaver-lifecycle-event.png), [36](screenshots/36-leaver-before-hr-terminated.png), [37](screenshots/37-leaver-after-ad-disabled-moved.png) |
| Nobody can say which AD accounts belong to which employee | Every account carries the employee ID in `employeeID` and in its CN, and is linked to one IIQ identity | [31](screenshots/31-joiner-after-ad-account-created.png), [42](screenshots/42-cedarline-ad-accounts-created.png) |
| An acquisition brings a second HR system and a pile of accounts nobody owns | The acquired company becomes a second authoritative source in the same schema. Service, admin, test, guest and already-synced accounts are filtered out before they ever become people | [39](screenshots/39-acquired-hr-feed-built.png), [40](screenshots/40-cedarline-hr-source-and-mappings.png), [42](screenshots/42-cedarline-ad-accounts-created.png) |
| Managers are wrong or missing, so approvals and reviews go nowhere | Manager comes from HR. 4,499 of 4,500 Meridian people have one (the CEO doesn't), and 483 are flagged as managers | [21](screenshots/21-iiq-identity-health-check-after-fix.png) |
| The IGA service account is a Domain Admin | `svc-iiq-ad` can only write inside `OU=IIQ-Managed`. IIQ can't touch the rest of the domain | [23](screenshots/23-ad-iiq-managed-ou-and-service-account.png) |

### Compliance mapping

| Framework | Control | How this build meets it |
|---|---|---|
| NIST SP 800-53 r5 | AC-2 Account Management | Accounts are created, modified and disabled from HR events only. Each AD account maps to one identity and one employee ID |
| NIST SP 800-53 r5 | AC-2(3) Disable Accounts | Terminated in HR means disabled in AD at the next refresh, with the date written to the account |
| NIST SP 800-53 r5 | AC-6 Least Privilege | IIQ's AD service account is delegated on one OU subtree. Birthright access is one department group, nothing else |
| NIST SP 800-53 r5 | PS-4 Personnel Termination | Leaver workflow disables and quarantines the account in `OU=Disabled` instead of deleting it, so evidence is kept |
| NIST SP 800-53 r5 | PS-5 Personnel Transfer | Mover removes the old department group in the same refresh that adds the new one |
| SOX ITGC | User provisioning and termination | HR-driven provisioning with a reproducible audit trail: HR feed backup per change, IIQ task results, AD description stamp |
| PCI DSS v4.0 | 8.2.6 / 8.2.5 Inactive and terminated users | Terminated users are disabled by policy, not by ticket |
| HIPAA Security Rule | 164.308(a)(3)(ii)(B) and (C) Workforce clearance and termination | Access is tied to the HR record and removed when employment ends |
| ISO 27001:2022 | A.5.16 Identity management, A.5.18 Access rights | One identity per person from an authoritative source, access derived from role |

---

## What was asked for, and where it is

| Requirement | Where it was delivered |
|---|---|
| Install SailPoint IdentityIQ 8.2 with the 8.2p1 patch | [Phase 1](#phase-1-iiq01-on-rhel-99) and [Phase 2](#phase-2-identityiq-82-then-the-82p1-patch) |
| Authoritative HR source, about 5,000 identities | [Phase 3](#phase-3-the-meridian-hr-feed), [Phase 8](#phase-8-the-acquired-company). 4,501 Meridian plus 538 Cedarline = 5,039 |
| The "acquired company" users from Zay's own directory | **Revised.** The plan said the old personal AD VM. I used an Entra ID user export instead, because it was already current and the VM wasn't running. The tenant domain and UPNs are not copied into the lab. See [D15](#design-decisions) |
| Joiner, Mover, Leaver into AD `meridian.lab` | [Phase 6](#phase-6-joiner-mover-leaver) |
| Leave hooks for the IIQ to CyberArk bridge (CA-* groups) | **Ready, not built.** The role pattern is the hook: a CA-* group becomes one more IT role on Meridian AD. The 7 Part 2 people who already own `CA-*` group memberships were deliberately left out of the backfill so their existing accounts can be correlated in Part 6. See [D14](#design-decisions) |
| Keep it easy to migrate to Identity Security Cloud later | [D11](#design-decisions) and the [Honest wall](#honest-wall). Roles, identity attributes and sources map one to one onto ISC concepts. Custom code is 6 small BeanShell rules, 1 workflow and 1 form |

---

## Results

| Test | Result | Evidence |
|---|---|---|
| IIQ installed and patched | 8.2p1 on RHEL 9.9, Tomcat 9.0.124, MySQL 8.0.46, OpenJDK 11.0.25. Backups taken before the patch | [04](screenshots/04-iiq01-stack-java-tomcat-mysql.png), [08](screenshots/08-iiq-about-after-patch-8.2p1.png) |
| Meridian HR loaded | 4,500 rows aggregated, 4,500 identities created in 6 min 36 s | [17](screenshots/17-iiq-hr-aggregation-after-fix.png), [18](screenshots/18-iiq-identity-refresh-after-fix.png) |
| Identity health | 4,505 identities (4,500 HR, spadmin, 4 workgroups). 109 inactive, which matches the 109 Terminated rows exactly. 4,499 with a manager, 483 marked as managers | [21](screenshots/21-iiq-identity-health-check-after-fix.png) |
| IIQ reaches AD | Test connection green through IQService on APP01. 16 department groups aggregated | [24](screenshots/24-iiq-meridian-ad-test-connection.png), [26](screenshots/26-iiq-ad-group-aggregation-result.png) |
| Joiner | Jordan Reyes (E05501), Finance, Financial Analyst. AD account `jreyes05501` created enabled in `OU=People` with `IIQ-Dept-Finance` | [29](screenshots/29-joiner-before-hr-new-hire.png), [31](screenshots/31-joiner-after-ad-account-created.png) |
| Mover | Same person to Internal Audit, IT Auditor. AD department and title updated, groups now `IIQ-Dept-Internal-Audit` only | [34](screenshots/34-mover-after-ad-group-swapped.png) |
| Leaver | Enabled `False`, description `Disabled by SailPoint IIQ (Leaver) 2026-12-05`, DN in `OU=Disabled`, no groups | [36](screenshots/36-leaver-before-hr-terminated.png), [37](screenshots/37-leaver-after-ad-disabled-moved.png) |
| Backfill everyone | 4,496 identities examined in 34 min 58 s. 4,384 AD accounts in `OU=People` | [38](screenshots/38-backfill-refresh-result.png) |
| Does 4,384 add up? | 4,309 Active + 82 Leave of Absence = 4,391 people who should have access, minus the 7 Part 2 people held back = **4,384**. Terminated people got no account | [38](screenshots/38-backfill-refresh-result.png) |
| Acquired company | Entra export of 571 users became 538 people (22 synced from meridian.lab, 9 admin/service/test, 2 guests dropped) | [39](screenshots/39-acquired-hr-feed-built.png) |
| Acquired company in AD | `OU=People` went from 4,384 to **4,922**. Accounts with an `A` employee ID: **538**, one per person | [42](screenshots/42-cedarline-ad-accounts-created.png) |

![37: Leaver after](screenshots/37-leaver-after-ad-disabled-moved.png)
<sub>Screenshot 37: The whole point of the project in one screen. HR marked Jordan Reyes terminated, and without anyone opening AD the account is disabled, dated, moved to the Disabled OU and stripped of its group.</sub>

![42: Cedarline accounts in AD](screenshots/42-cedarline-ad-accounts-created.png)
<sub>Screenshot 42: 4,922 accounts in OU=People, and exactly 538 of them belong to the acquired company. The numbers match the HR files to the person.</sub>

---

## Architecture

The full record, with every decision and failure mode, is in [ARCHITECTURE.md](ARCHITECTURE.md).

### Component view

```mermaid
flowchart LR
    subgraph Sources["Authoritative sources (files on IIQ01)"]
        MHR["meridian_hr_feed.csv<br/>4,501 rows, E01001..E05501"]
        CHR["acquired_hr_feed.csv<br/>538 rows, A00001..A00538"]
    end
    ENTRA["Entra ID tenant<br/>one-time user export"] -. "CSV, scrubbed by script 12,<br/>raw file shredded" .-> CHR
    subgraph Lab["CALAB-HOST01, LabNAT 192.168.50.0/24"]
        subgraph IIQ01["IIQ01 .50, RHEL 9.9"]
            TOM["Tomcat 9<br/>IdentityIQ 8.2p1"]
            DB[("MySQL 8<br/>127.0.0.1 only")]
        end
        APP01["APP01 .40<br/>IQService :5050"]
        DC01["DC01 .10<br/>AD DS meridian.lab<br/>OU=IIQ-Managed"]
        HOST["Host PowerShell<br/>ssh, PowerShell Direct"]
    end
    MHR --> TOM
    CHR --> TOM
    TOM --- DB
    TOM -- "TCP 5050, only from .50" --> APP01
    APP01 -- "LDAP / ADSI as svc-iiq-ad" --> DC01
    HOST -- "SSH key" --> IIQ01
    HOST -- "PowerShell Direct" --> DC01
```

### Sequence: one HR change becomes an AD change

```mermaid
sequenceDiagram
    participant HR as HR feed (CSV)
    participant AGG as HR aggregation task
    participant ID as IIQ identity
    participant REF as JML refresh task
    participant ROLE as Role engine
    participant LE as Leaver event
    participant IQS as IQService (APP01)
    participant AD as AD (DC01)
    HR->>AGG: Row added, changed or set to Terminated
    AGG->>ID: Update HR link attributes
    REF->>ID: Refresh attributes (department, title, manager, inactive)
    REF->>ROLE: Re-evaluate Birthright - Dept roles
    alt Joiner
        ROLE->>IQS: Create account from create policy, add IIQ-Dept group
    else Mover
        ROLE->>IQS: Add new group, remove old group, sync dept and title
    else Leaver (active to inactive)
        ROLE->>IQS: Remove department group
        REF->>LE: Trigger "Meridian Leaver - Trigger" is true
        LE->>IQS: Disable, then set description and AC_NewParent
    end
    IQS->>AD: Apply as svc-iiq-ad
```

### Lifecycle: from HR status to AD state

```mermaid
stateDiagram-v2
    [*] --> NoAccount: HR row added
    NoAccount --> Enabled: Active or Leave of Absence, refresh provisions Birthright role
    Enabled --> Enabled: Mover, department changes, group swaps
    Enabled --> Disabled: HR status Terminated, identity inactive, Leaver workflow
    NoAccount --> NoAccount: Terminated before first refresh, nothing is created
    Disabled --> [*]: Kept in OU=Disabled for evidence (deletion is a later, separate decision)
```

### Trust boundaries

| Boundary | Direction | Protocol | What crosses |
|---|---|---|---|
| HR files to IIQ | File read on IIQ01 | Local file, tomcat-owned | HR rows. No passwords. Backups in `/opt/iiq-hr/backup` |
| IIQ to IQService | IIQ01 out to APP01 | TCP 5050, Windows Firewall allows only 192.168.50.50 | Provisioning requests, including the new user's initial password |
| IQService to AD | APP01 to DC01 | LDAP / ADSI, GC 3268 | Creates, modifies, disables, moves as `svc-iiq-ad` |
| IIQ to MySQL | Local | TCP 3306 on 127.0.0.1 | IIQ data. DB passwords stored encrypted in `iiq.properties` |
| Admin to IIQ | Host browser to IIQ01 | HTTP 8080 (lab, no TLS, see F1) | spadmin session |
| Entra to the lab | One time, by hand | CSV download | User list. Converted and shredded on IIQ01. Tenant domain never written to lab data |

### Who owns what

| Object or attribute | Single writer |
|---|---|
| Name, department, title, manager, status, hire and termination dates | HR feed |
| IIQ identity attributes | Identity refresh, from HR mappings. Nobody edits them in the UI |
| AD account existence, OU and department group in `OU=IIQ-Managed` | IIQ (via the Birthright roles and the Leaver workflow) |
| AD `department` and `title` | IIQ target mappings, from HR |
| AD accounts outside `OU=IIQ-Managed` (Part 1 and 2 people, admins) | Not IIQ. `svc-iiq-ad` can't write there |
| Initial password | Generated per user in the create policy, never stored or shown |

### Failure modes

| If this fails | What happens | Fails |
|---|---|---|
| HR file missing or empty | Aggregation fails or finds nothing. With `filterEmptyRecords` on, an empty file does not mean "everyone left". Production would add a row-count threshold (see next steps) | Closed, needs a guardrail |
| IQService or APP01 down | Provisioning requests fail and retry. No AD changes. HR changes wait | Closed |
| DC01 down | Same as above | Closed |
| MySQL down | IIQ is down. AD keeps its current state | Closed |
| Refresh task not run | Joiners don't get accounts and leavers stay enabled until it runs. This is the real risk in the lab (no schedule yet, F8) | Open |

---

## Lab environment

| System | IP | Role here |
|---|---|---|
| CALAB-HOST01 | Azure E8s_v3 | Hyper-V host for every VM. Admin work runs from its PowerShell |
| DC01 | 192.168.50.10 | AD DS, DNS, enterprise CA for `meridian.lab` |
| APP01 | 192.168.50.40 | IQService 8.2 (service `IQService-Instance1`, port 5050) |
| IIQ01 | 192.168.50.50 | New. RHEL 9.9, 4 vCPU, 12 GB, 120 GB disk, IdentityIQ 8.2p1 on Tomcat 9 and MySQL 8 |

The CyberArk servers from Parts 1 and 2 stay off during IIQ sessions to free RAM.

| AD object | Purpose |
|---|---|
| `OU=IIQ-Managed,DC=meridian,DC=lab` | Everything IIQ owns. Outside `OU=Meridian` on purpose, so Entra Cloud Sync from Part 2 doesn't pull 5,000 people into the tenant |
| `OU=People` / `OU=Disabled` / `OU=Groups` / `OU=Service Accounts` | Active accounts, leavers, department groups, `svc-iiq-ad` |
| `svc-iiq-ad` | IIQ's AD account. Full control on the `IIQ-Managed` subtree only, via `dsacls` |
| `IIQ-Dept-<Department>` (16) | One birthright group per department, for example `IIQ-Dept-Legal-and-Compliance` |

| IIQ object | Purpose |
|---|---|
| Meridian HR, Cedarline HR | Authoritative DelimitedFile sources |
| Meridian AD | Active Directory - Direct application, scoped to `OU=IIQ-Managed` |
| AD - Dept (16 IT roles) | One AD group each |
| Birthright - Dept (16 business roles) | Auto-assigned by department when the identity is active, requires the matching IT role |
| Meridian Leaver (lifecycle event, rule, workflow) | Disable and move on termination |
| Tasks | Meridian HR - Account Aggregation, Cedarline HR - Account Aggregation, Meridian - JML Refresh all, Meridian - JML Refresh one person, Cedarline - JML Refresh, Meridian AD - Group Aggregation |

---

## Build walkthrough

### Phase 1: IIQ01 on RHEL 9.9

1. **Created the VM** with [scripts/01-new-iiq01-vm.ps1](scripts/01-new-iiq01-vm.ps1): Gen 2, 4 vCPU, 12 GB static, 120 GB, on the LabNAT switch. It saves the DR Vault and stops PSM01 first, because the host didn't have 12 GB free with everything running. [01](screenshots/01-iiq01-vm-created.png)
2. **Installed RHEL 9.9** as Server without GUI, static IP .50, DNS pointing at DC01, root SSH on. [02](screenshots/02-rhel-installation-summary.png)
3. **Switched to SSH from the host** with a key, because paste doesn't work in the VM console over my Mac RDP session. Registered with a Red Hat developer subscription, updated, added the DNS A record on DC01. [03](screenshots/03-iiq01-first-ssh-login.png)

### Phase 2: IdentityIQ 8.2, then the 8.2p1 patch

1. **Stack.** OpenJDK 11 from AppStream, Tomcat 9 from Apache as a systemd service with a 2 to 6 GB heap ([02](scripts/02-install-tomcat9.sh)), MySQL 8 bound to 127.0.0.1 with READ-COMMITTED isolation and a 2 GB buffer pool ([03](scripts/03-install-mysql8.sh)).

   ![04: Stack versions](screenshots/04-iiq01-stack-java-tomcat-mysql.png)
   <sub>Screenshot 04: The whole stack on one box: Java 11.0.25, Tomcat 9.0.124, MySQL 8.0.46, both services active, and the IIQ zip and patch jar copied over.</sub>

2. **Unpacked IIQ** into `webapps/identityiq` ([04](scripts/04-unpack-iiq82.sh)).
3. **Created the database without SailPoint's default passwords.** SailPoint's create script uses `identityiq` / `identityiq` for the database login. Script [05](scripts/05-create-iiq-db-and-init.sh) swaps in two random passwords, writes them only to a root-only file, encrypts them with `iiq encrypt` into `iiq.properties`, then imports `init.xml` and `init-lcm.xml`. 216 tables. [05](screenshots/05-iiq-login-page.png), [06](screenshots/06-iiq-first-login-home.png)
4. **Changed the spadmin password** right after first login.
5. **Patched to 8.2p1** with [06](scripts/06-apply-iiq-82p1-patch.sh): stop Tomcat, dump the database and tar the web app, unpack the patch, put `iiq.properties` back, run the 8.2p1 table upgrade, `iiq patch 8.2p1`, start. [07](screenshots/07-iiq-about-before-patch.png), [08](screenshots/08-iiq-about-after-patch-8.2p1.png)

### Phase 3: The Meridian HR feed

1. **Generated the HR file** with [scripts/07-generate-hr-feed.py](scripts/07-generate-hr-feed.py): 4,500 people, 16 departments, a real org chart from the CEO (E01001) down, 4,309 Active, 82 Leave of Absence, 109 Terminated, 326 contractors. It's seeded, so it produces the same people every time. The 7 people from Part 2 are in it with their real logins. [09](screenshots/09-hr-feed-generated.png)
2. **Built the Meridian HR application** from [config/08](config/08-meridian-hr-application.xml): DelimitedFile, authoritative, `employeeId` as the identity attribute. [10](screenshots/10-iiq-meridian-hr-application.png)
3. **Mapped identity attributes**: employee ID, first and last name, email, display name, department, job title, location, cost center, employee type, HR status, hire and termination dates. [11](screenshots/11-iiq-identity-mappings.png)
4. **Manager correlation** on `managerId` to Employee ID. [12](screenshots/12-iiq-manager-correlation.png)
5. **Inactive** comes from rule [config/09](config/09-rule-inactive-from-hr-status.xml): Terminated is inactive. Leave of Absence keeps access ([D6](#design-decisions)). [13](screenshots/13-iiq-inactive-rule-mapping.png)
6. **First aggregation and refresh** looked fine until I counted: 4,334 identities, not 4,500. That's [What broke #1](#1-167-people-disappeared-on-the-first-load). [14](screenshots/14-iiq-hr-aggregation-result.png), [15](screenshots/15-iiq-identity-refresh-result.png)
7. **After the fix**, 4,500 created and 4,501 examined. Then managers were still zero ([#3](#3-4499-people-and-not-one-manager)). After that fix: 4,499 with a manager. [17](screenshots/17-iiq-hr-aggregation-after-fix.png), [18](screenshots/18-iiq-identity-refresh-after-fix.png), [21](screenshots/21-iiq-identity-health-check-after-fix.png)

### Phase 4: IQService and a fenced-off corner of AD

1. **Installed IQService on APP01**, not on the domain controller. Automatic start, port 5050, firewall rule that only accepts IIQ01. [22](screenshots/22-iqservice-installed-app01.png)
2. **Created `OU=IIQ-Managed`** with People, Disabled, Groups and Service Accounts, and `svc-iiq-ad` with full control on that subtree only. [23](screenshots/23-ad-iiq-managed-ou-and-service-account.png)
3. **Built the Meridian AD application from XML** after the GUI kept dropping my settings ([#4](#4-the-ad-connector-screen-forgot-what-i-typed)). [scripts/08](scripts/08-build-meridian-ad-app.py) pulls IIQ's own Active Directory - Direct template out of the ConnectorRegistry so the schemas are SailPoint's, and fills in IQService, forest, domain and search DNs. [scripts/09](scripts/09-fill-ad-password.py) asks for the service account password at the prompt and writes a one-time import file only tomcat can read. Saved once in the UI to encrypt it.

   ![24: Test connection](screenshots/24-iiq-meridian-ad-test-connection.png)
   <sub>Screenshot 24: First green light between IdentityIQ and Active Directory, after a night of the GUI rejecting the same values.</sub>

### Phase 5: Groups, roles and the account create policy

1. **Created 16 department groups** in `OU=Groups,OU=IIQ-Managed`, one per HR department. [25](screenshots/25-ad-department-groups-created.png)
2. **Aggregated groups and accounts.** 16 groups. One account, `svc-iiq-ad` itself, as the baseline: nobody else exists yet. [26](screenshots/26-iiq-ad-group-aggregation-result.png), [27](screenshots/27-iiq-ad-account-aggregation-baseline.png)
3. **Replaced the account create policy.** The AD template ships with 30 empty fields marked "review required", which would have stopped every create for a human. [config/11](config/11-meridian-ad-create-account-form.xml) is a 12-field form, loaded by rule [config/12](config/12-rule-set-ad-create-policy.xml):
   - `sAMAccountName`: first initial plus last name (letters only, up to 15) plus the employee number, for example `jreyes05501`. Unique by design, no lookup needed.
   - CN: `Display Name (E05501)`, so two people with the same name never collide.
   - UPN `sam@meridian.lab`, a random 20-character password from `SecureRandom`, employee ID, department, title, and a description of `Created by SailPoint IIQ (Joiner)`.

   [28](screenshots/28-iiq-ad-create-account-policy.png)
4. **Built 32 roles** with [scripts/10](scripts/10-build-birthright-roles.py) into [config/13](config/13-birthright-roles.xml): 16 IT roles "AD - Dept" that each mean one group, and 16 business roles "Birthright - Dept" assigned by a script selector (department matches and the identity is not inactive).

### Phase 6: Joiner, Mover, Leaver

HR changes are simulated with [scripts/11-hr-change.py](scripts/11-hr-change.py), which edits the HR file like an HR system export would and backs it up first. Each test is: change HR, run HR aggregation, run the refresh task, check AD with PowerShell.

1. **Joiner.** `hr-change.py joiner Jordan Reyes Finance 'Financial Analyst'` added E05501. The first refresh failed ([#7](#7-maximum-refresh-exceptions-reached)). After the fix, one provisioning request and a new enabled account in the right place.

   ![29: Joiner before](screenshots/29-joiner-before-hr-new-hire.png)
   <sub>Screenshot 29: HR adds Jordan Reyes to Finance. AD's People OU has zero accounts in it at this moment.</sub>

   ![31: Joiner after](screenshots/31-joiner-after-ad-account-created.png)
   <sub>Screenshot 31: One refresh later: jreyes05501, enabled, in OU=People, in IIQ-Dept-Finance. Nobody opened AD.</sub>

   AD showed the title as "Finance", which was wrong ([#8](#8-every-job-title-said-finance)). Fixed and confirmed as "Financial Analyst". [30](screenshots/30-joiner-refresh-result.png), [32](screenshots/32-iiq-jobtitle-source-and-ad-target.png)

2. **Mover.** `hr-change.py mover E05501 'Internal Audit' 'IT Auditor'`. The Birthright - Finance role dropped off, Birthright - Internal Audit came on, and the refresh removed the old group in the same pass it added the new one. [33](screenshots/33-mover-hr-transfer.png)

   ![34: Mover after](screenshots/34-mover-after-ad-group-swapped.png)
   <sub>Screenshot 34: Department, title and group all moved with the person. IIQ-Dept-Finance is gone, not left behind as leftover access.</sub>

3. **Leaver.** [config/14](config/14-leaver-rule-and-workflow.xml) has an IdentityTrigger rule (was active, now inactive) and a workflow that disables the account first, then sets the description and `AC_NewParent` to `OU=Disabled`. The lifecycle event ties them together, and the refresh task got "Process events" ticked. [35](screenshots/35-iiq-leaver-lifecycle-event.png)

   ![36: Leaver before](screenshots/36-leaver-before-hr-terminated.png)
   <sub>Screenshot 36: HR sets Jordan Reyes to Terminated. Before the refresh, AD still shows the account enabled in Internal Audit. This is the gap most companies live in.</sub>

   ![37: Leaver after](screenshots/37-leaver-after-ad-disabled-moved.png)
   <sub>Screenshot 37: After the refresh: disabled, dated, moved, no groups.</sub>

### Phase 7: Everyone at once

With JML proven on one person, I ran the same task against all of Meridian. Task "Meridian - JML Refresh all" uses the filter `!(name.in({"E03978","E04043","E04044","E04045","E04253","E04254","E04358"}))` to skip the 7 Part 2 people, who already have accounts in `OU=Meridian` and would otherwise get a second one ([D14](#design-decisions)).

![38: Backfill](screenshots/38-backfill-refresh-result.png)
<sub>Screenshot 38: 4,496 identities in 35 minutes. The task says "Provisioning requests: 1", which is wrong (see #10). AD says 4,384, which is exactly right.</sub>

### Phase 8: The acquired company

1. **Exported users from the Entra admin center.** "Download users" is a bulk operation in Entra, and the file comes from Bulk operation results, not the browser downloads bar ([#14](#14-download-users-downloaded-nothing)).
2. **Converted it** with [scripts/12-build-acquired-hr-feed.py](scripts/12-build-acquired-hr-feed.py): kept member, cloud-only, real-name accounts, gave them IDs A00001 to A00538 and `first.last@cedarline.lab` addresses, and folded them into Meridian departments with Meridian managers. Department and title come from a hash of the Entra object ID, so every run gives the same answer. The raw export was shredded on IIQ01 right after.

   ![39: Acquired feed](screenshots/39-acquired-hr-feed-built.png)
   <sub>Screenshot 39: 571 Entra accounts became 538 people. The 33 that weren't people (synced, admin, service, test, guest) never reached IIQ.</sub>

3. **Added Cedarline HR** as a second authoritative source in the same columns ([config/15](config/15-acquired-hr-application.xml)), and copied all 15 identity mappings to it with rule [config/16](config/16-rule-copy-identity-mappings.xml) instead of 15 rounds of clicking. [40](screenshots/40-cedarline-hr-source-and-mappings.png)
4. **Aggregated and refreshed** with a filter of `name.startsWith("A")`. The existing roles and create policy worked unchanged for a second company. [41](screenshots/41-cedarline-hr-aggregation-result.png), [42](screenshots/42-cedarline-ad-accounts-created.png)

---

## What broke and how I fixed it

### 1. 167 people disappeared on the first load

- **Saw:** Aggregation said 4,500 scanned, 4,333 created, 167 updated. Refresh examined 4,334. The HR file had 4,500 people.
- **Diagnosed:** "Updated" on a first-ever load made no sense. I re-ran the generator and counted display names: 166 names were shared by 167 extra rows.
- **Cause:** The schema's display attribute was `displayName`, and IIQ names a new identity from it. When the second "Jennifer Smith" arrived, IIQ found an identity already called Jennifer Smith and attached her HR account to the first one. Two employees, one identity.
- **Fix:** Display attribute changed to `employeeId`. Deleted the 4,333 HR identities with a lab-only rule ([config/10](config/10-rule-lab-reset-hr-identities.xml), spadmin and protected identities skipped), re-aggregated: 4,500 created.
- **Lesson:** In any real company two people share a name. The identity name has to be the one value HR guarantees is unique.

<table><tr>
<td><img src="screenshots/15-iiq-identity-refresh-result.png" alt="15: 4,334 examined"><br><sub>Screenshot 15: Before: 4,334 identities from 4,500 people.</sub></td>
<td><img src="screenshots/18-iiq-identity-refresh-after-fix.png" alt="18: 4,501 examined"><br><sub>Screenshot 18: After: 4,501 (4,500 plus spadmin).</sub></td>
</tr></table>

[16](screenshots/16-iiq-reset-duplicate-identities.png) shows the reset rule deleting the merged set.

### 2. IIQ rejected its own manager correlation tag

- **Saw:** Importing the HR application failed: `Element type "ManagerCorrelationFilter" must be declared`.
- **Cause:** I wrote the manager correlation into the application XML in a form the 8.2 DTD doesn't accept.
- **Fix:** Removed it from the XML and set manager correlation on the application's Correlation tab.
- **Lesson:** Build the object once in the UI, export it, and copy that shape. Don't write IIQ XML from memory.

### 3. 4,499 people and not one manager

- **Saw:** After the fix in #1, the health check showed 4,505 identities, 109 inactive, and 0 with a manager.
- **Diagnosed:** The HR file was right (E01002 reports to E01001). I first decided the correlation filter had the wrong case, `employeeID` versus `employeeId`, and had Zay export and edit the application. Then I zoomed into the screenshot and the identity attribute really was `employeeID`. The filter was correct. That edit was never imported and was deleted. My mistake, and it cost a detour.
- **Cause:** The built-in Manager identity attribute had no source mapping. Correlation can only use a manager value that something writes into the identity.
- **Fix:** Mapped Manager to `Meridian HR: managerId` and refreshed. 4,499 with a manager. The CEO is the one without. [20](screenshots/20-iiq-manager-attribute-mapping.png)
- **Lesson:** Read case-sensitive values at full zoom before diagnosing. And in IIQ, correlation config is not the same thing as an attribute mapping.

<table><tr>
<td><img src="screenshots/19-iiq-identity-health-check.png" alt="19: zero managers"><br><sub>Screenshot 19: Before: everyone loaded, no managers.</sub></td>
<td><img src="screenshots/21-iiq-identity-health-check-after-fix.png" alt="21: 4,499 managers"><br><sub>Screenshot 21: After: 4,499 with a manager, 483 flagged as managers.</sub></td>
</tr></table>

### 4. The AD connector screen forgot what I typed

- **Saw:** Configuring Active Directory - Direct in the UI, Save failed with `Details for at least one Domain/Forest is required`, then `No domain is defined for searchDN`, alternating. The values were on screen and correct. Discover was greyed out.
- **Diagnosed:** Retyping, tabbing out and Add row all failed. The application was never saved: only Meridian HR existed in `spt_application`.
- **Cause:** The table-row widgets for forest, domain and search DN weren't posting their values back in this browser and version. I didn't find the exact bug.
- **Fix:** Stopped using the form. Script 08 extracts SailPoint's own AD template from the ConnectorRegistry in the database and fills in the settings as XML. Imported, saved once in the UI to encrypt the password, Test Connection green on the first try.
- **Lesson:** When a vendor form fights you, the vendor's own template plus an import is more repeatable than the form anyway.

### 5. A hidden Escape key broke the import

- **Saw:** The AD import failed with an XML parse error.
- **Cause:** The password prompt captured an ESC character (0x1b) from a paste. A second run then failed because root can't overwrite a tomcat-owned file in sticky `/tmp`.
- **Fix:** Typed the password by hand. Script 09 now deletes the old file before writing.
- **Lesson:** Secrets typed into prompts are still input. Validate what you got before using it.

### 6. The AD template wanted a human for every account

- **Saw:** The template create policy has 30 empty fields flagged review required. Every Joiner would have stopped for someone to fill them in.
- **Fix:** Replaced it with a 12-field form that computes every value ([config/11](config/11-meridian-ad-create-account-form.xml)), pushed by rule because the form editor had the same problem as #4. [28](screenshots/28-iiq-ad-create-account-policy.png)

### 7. "Maximum refresh exceptions reached"

- **Saw:** The first Joiner refresh failed with that message. The log had a BeanShell `EvalError` on `String cn = name + ...` in the distinguishedName field script.
- **Cause:** The typed declaration threw an `EvalError` inside the form field script at runtime. The same logic with untyped variables ran fine. I didn't chase the exact BeanShell reason further.
- **Fix:** Rewrote the field scripts with untyped variables and a character loop for DN escaping, re-ran Set-AD-Create-Policy, refreshed. One provisioning request, account created. [30](screenshots/30-joiner-refresh-result.png)
- **Lesson:** Keep BeanShell plain and untyped, and test a form on one identity before letting it near 4,000.

### 8. Every job title said "Finance"

- **Saw:** Jordan Reyes's AD title was "Finance", the department name.
- **Cause:** On day one I mapped the Job Title identity attribute to the HR `department` column. Every identity in IIQ had the wrong title for four days and nothing complained, because nothing used it yet.
- **Fix:** Source changed to `Meridian HR: jobTitle`, target mappings added for AD `title` and `department`, and "Synchronize attributes" ticked on the refresh. AD then read "Financial Analyst".

![32: jobTitle mapping](screenshots/32-iiq-jobtitle-source-and-ad-target.png)
<sub>Screenshot 32: Job Title now reads from the HR jobTitle column and writes to AD title.</sub>

- **Lesson:** A wrong mapping stays invisible until something downstream reads it. Spot-check a few identities against the HR file after every mapping change.

### 9. Parentheses are not allowed

- **Saw:** Saving a task named "Meridian - JML Refresh (all)": `Character '(' is not allowed in object names.`
- **Fix:** "Meridian - JML Refresh all". Small, but it'll bite anyone writing a naming standard for IIQ.

### 10. The task said 1 provisioning request. AD said 4,384 accounts.

- **Saw:** The backfill result showed "Provisioning requests: 1" after creating thousands of accounts. [38](screenshots/38-backfill-refresh-result.png)
- **Diagnosed:** Counted in AD with `Get-ADUser -SearchBase "OU=People,OU=IIQ-Managed,..."`: 4,384, exactly the expected number.
- **Lesson:** Don't trust a task counter as evidence. Count the target system.

### 11. `addSource` doesn't exist in 8.2

- **Saw:** The Copy-HR-Mappings rule failed: `Error in method invocation: Method addSource(...) not found in class 'sailpoint.object.ObjectAttribute'`.
- **Fix:** Build the new source list and call `setSources(list)`. Nothing had been saved before the error, so the rerun was clean. 15 mappings copied.
- **Lesson:** Check the API for the version you're on. Newer docs and examples don't always apply to 8.2.

### 12. Saved VMs wouldn't wake up after Azure moved the host

- **Saw:** `Start-VM APP01` failed after a host stop and start: the saved state used processor-specific features not supported on this host.
- **Cause:** Deallocating the Azure VM landed it on different hardware. Hyper-V saved state is tied to the CPU it was saved on.
- **Fix:** `Remove-VMSavedState`, `Set-VMProcessor -CompatibilityForMigrationEnabled $true`, start. Since then DC01, APP01 and IIQ01 are shut down with `Stop-VM`, never saved.
- **Lesson:** On a cloud host that gets deallocated, saved state is a trap. It matters most for the Vault VMs, where dropping saved state is a hard power-off.

### 13. Ejecting the install DVD early

- **Saw:** Endless `SQUASHFS error` lines on IIQ01's console.
- **Cause:** I had Zay eject the RHEL ISO before the installer said Complete. It was still reading from it.
- **Fix:** `Stop-VM -TurnOff`, first boot device set to the hard disk. The install had already finished writing, so nothing was lost.

### 14. "Download users" downloaded nothing

- **Saw:** Clicking Download users in Entra and Start, then no file anywhere.
- **Cause:** It's a bulk operation. It runs in the background and the file is on the Bulk operation results page.
- **Fix:** Downloaded from Bulk operation results. 571 rows.

---

## Findings

| ID | Finding | Risk | Status |
|---|---|---|---|
| F1 | IIQ UI is HTTP on port 8080 | spadmin session in clear text on the lab network | Open. Production: TLS on Tomcat with a Meridian CA cert, or a reverse proxy |
| F2 | RHEL 9 and MySQL 8.0.46 may not be on IIQ 8.2's support matrix | Vendor support | Accepted for a lab. Production would match the matrix exactly |
| F3 | IQService runs without TLS and without client authentication | Provisioning traffic, including initial passwords, crosses the lab network unencrypted | Accepted: firewall allows only IIQ01. Production: IQService TLS and client auth |
| F4 | Initial passwords are random and never delivered | New users can't sign in until someone resets them | Accepted for the lab. Production needs password delivery to the manager or a self-service first login |
| F5 | The 7 Part 2 people have no IIQ-owned AD account | Their access isn't governed by IIQ yet | Open, planned for Part 6 (correlate existing accounts) |
| F6 | `svc-iiq-ad` became an uncorrelated identity in IIQ | Clutter, and an unowned account in reviews | Accepted. Will be marked as a service account in Part 5 |
| F7 | Leave of Absence keeps access | Someone on leave can still log in | Accepted by design (D6). A real HR policy might disable after N days |
| F8 | Refresh tasks are run by hand, not scheduled | Joiners and leavers wait until someone runs it | Open. Production: HR aggregation then refresh, scheduled nightly or more often |
| F9 | Disabled accounts are kept forever | Growing pile in `OU=Disabled` | Open. Needs a retention rule (delete after N days, with evidence kept) |
| F10 | No mass-termination guard | A broken HR file could mark many people Terminated | Open. Production: stop if more than X% change in one run |

---

## Design decisions

The full log with alternatives is in [ARCHITECTURE.md](ARCHITECTURE.md#decision-log).

| ID | Decision | Why |
|---|---|---|
| D1 | One RHEL 9.9 box for Tomcat, IIQ and MySQL | Fits a nested lab. RHEL is what enterprises run |
| D2 | Random database passwords, encrypted with `iiq encrypt` | SailPoint's script ships with `identityiq` / `identityiq` |
| D3 | Install 8.2, then patch to 8.2p1 with backups | Shows a patch with a rollback point, the way it's done in production |
| D4 | HR as a CSV DelimitedFile source | The most common real HR integration is a nightly file |
| D5 (Revised) | Identity name is the employee ID | Display names merged 167 people (#1) |
| D6 | Inactive only when Terminated | Leave of Absence keeps access. A deliberate, documented choice |
| D7 | IQService on APP01, not the DC | Keep third-party services off domain controllers |
| D8 | IIQ owns one OU outside `OU=Meridian` | Blast radius, and keeps 5,000 lab users out of the Entra tenant |
| D9 | `svc-iiq-ad` delegated on that OU only | IIQ doesn't need Domain Admin |
| D10 (Revised) | AD application built from SailPoint's template XML | The UI form wouldn't save (#4) |
| D11 | Birthright via business role plus IT role, provisioned by refresh | Maps directly onto ISC roles and access profiles. No custom Joiner workflow to rewrite later |
| D12 | Username = initial + last name + employee number, CN includes employee ID | Unique without a lookup rule |
| D13 | Leaver disables and moves, doesn't delete | Keeps evidence and allows rehire |
| D14 (New) | Exclude the 7 Part 2 people from the backfill | They already have accounts. Correlate in Part 6 rather than create duplicates |
| D15 (Revised) | Acquired company from an Entra export, scrubbed and shredded | Plan said the old AD VM. The export was current, and IIQ never needs a connection to the tenant |
| D16 (New) | Second company uses the same columns, mappings copied by rule | Roles and policy work unchanged for both companies |

---

## Configuration reference

### IIQ01

| Setting | Value |
|---|---|
| OS | RHEL 9.9, Server without GUI, kernel 5.14.0-741.28.1 |
| Network | 192.168.50.50/24, gateway .1, DNS 192.168.50.10, `iiq01.meridian.lab` |
| Java | java-11-openjdk-headless 11.0.25 |
| Tomcat | 9.0.124 in `/opt/tomcat`, user `tomcat` (no shell), systemd `tomcat.service`, `-Xms2g -Xmx6g`, port 8080 |
| MySQL | 8.0.46, `bind-address=127.0.0.1`, `transaction_isolation=READ-COMMITTED`, `innodb_buffer_pool_size=2G`, `max_allowed_packet=256M`, `max_connections=300` |
| IIQ | 8.2p1 in `/opt/tomcat/webapps/identityiq`, URL `http://iiq01.meridian.lab:8080/identityiq` |
| Database | `identityiq` and `identityiqPlugin`, random passwords, encrypted in `iiq.properties` (mode 640) |
| Patch backups | `/opt/iiq-backup/<timestamp>` (DB dump, web app tar, `iiq.properties`) |
| HR files | `/opt/iiq-hr/meridian_hr_feed.csv`, `/opt/iiq-hr/acquired_hr_feed.csv`, backups in `/opt/iiq-hr/backup` |

### HR feed columns (both sources)

`employeeId, firstName, lastName, displayName, email, department, jobTitle, jobCode, location, costCenter, managerId, employeeType, status, hireDate, terminationDate, company`

### Applications

| Setting | Meridian HR | Cedarline HR | Meridian AD |
|---|---|---|---|
| Type | DelimitedFile | DelimitedFile | Active Directory - Direct |
| Authoritative | Yes | Yes | No |
| Identity attribute | employeeId | employeeId | distinguishedName |
| Display attribute | employeeId | employeeId | template default |
| Other | Manager correlation managerId to Employee ID | Same mappings as Meridian HR | IQService 192.168.50.40:5050. GC `dc01.meridian.lab:3268`. Domain `DC=meridian,DC=lab`, NetBIOS `MERIDIANLAB`. Account and group search DN `OU=IIQ-Managed,DC=meridian,DC=lab`. User `svc-iiq-ad@meridian.lab` |

### Identity attributes

| Attribute | Source | Target |
|---|---|---|
| Employee ID (`employeeID`, searchable) | HR employeeId | |
| First Name, Last Name, Email, Display Name | HR columns | |
| Manager | HR managerId | |
| Department (searchable) | HR department | AD `department` |
| Job Title | HR jobTitle | AD `title` |
| Location, Cost Center, Employee Type, HR Status, Hire Date, Termination Date | HR columns | |
| Inactive | Rule Meridian HR - Inactive From Status | |

### Tasks

| Task | Type | Key options |
|---|---|---|
| Meridian HR - Account Aggregation | Account Aggregation | Meridian HR |
| Cedarline HR - Account Aggregation | Account Aggregation | Cedarline HR |
| Meridian AD - Group Aggregation | Account Group Aggregation | Meridian AD |
| Meridian - JML Refresh all | Identity Refresh | Filter excludes the 7 Part 2 people. Refresh identity attributes, manager status, assigned and detected roles, provision assignments, synchronize attributes, process events |
| Meridian - JML Refresh one person | Identity Refresh | Same options, `name == "E05501"` |
| Cedarline - JML Refresh | Identity Refresh | Same options, `name.startsWith("A")` |

### AD account create policy

| Field | Value |
|---|---|
| distinguishedName | `CN=<Display Name> (<EmployeeID>),OU=People,OU=IIQ-Managed,DC=meridian,DC=lab`, DN characters escaped |
| sAMAccountName | first initial + last name (letters only, max 15 total with the number) + employee number, lower case |
| userPrincipalName | `<sAMAccountName>@meridian.lab` |
| password | 20 random characters, `java.security.SecureRandom` |
| givenName, sn, displayName, mail, employeeID, department, title | From the identity |
| description | `Created by SailPoint IIQ (Joiner)` |

### Leaver

| Piece | Value |
|---|---|
| Lifecycle event | Meridian Leaver, type Rule, all identities |
| Trigger rule | `!previousIdentity.isInactive() && newIdentity.isInactive()` |
| Workflow | Disable, then Modify: description `Disabled by SailPoint IIQ (Leaver) <yyyy-MM-dd>`, `AC_NewParent` = `OU=Disabled,OU=IIQ-Managed,DC=meridian,DC=lab` |
| Group removal | Role engine (Birthright roles only match active identities) |

---

## Honest wall

**What this proves:**
- A clean IIQ 8.2p1 install on Linux, from zip to patched, with no default database passwords.
- HR-driven Joiner, Mover and Leaver into real Active Directory, end to end, checked in AD each time.
- That it holds at roughly 5,000 identities, and that the counts in AD match the HR files exactly.
- Two authoritative sources feeding one identity model.

**What it doesn't prove:**
- Nothing runs on a schedule. Every aggregation and refresh was started by hand.
- No approvals, no access requests, no certifications, no separation of duties. Those are Part 5.
- No rehire test: a terminated person coming back.
- No HR feed failure test: an empty or broken file, or a mass termination.
- A Leave of Absence to Active transition was not tested.
- Initial passwords are generated and then lost on purpose. Nobody can log in as these users.
- One IIQ server, one database, no clustering, no HTTPS.
- The HR data is synthetic. The acquired company's names come from a real directory export, but every department, title, manager, date and email address was made up by script 12.

**What production would need:**
- TLS for the IIQ UI and IQService, and IQService client authentication.
- Scheduled aggregation and refresh, with a change threshold that stops the run if too many people change at once.
- A password delivery method for new hires, or a passwordless first login.
- A retention rule for `OU=Disabled`.
- The supported OS and database versions for the IIQ release.
- A separate test environment for rule and form changes. I tested on one identity before running against everyone, which is the minimum.

---

## What I'd do next

1. **Part 5:** roles beyond birthright, SoD policies and a manager certification campaign on this same population.
2. **Part 6:** correlate the 7 Part 2 accounts, then add `CA-*` groups as IT roles so IIQ decides who gets CyberArk Safe access.
3. Schedule the HR aggregations and refresh, and add a mass-change guard.
4. Test rehire and leave-of-absence return.
5. Migrate this to SailPoint Identity Security Cloud and compare.

---

## Repo layout

```
.
├── README.md
├── ARCHITECTURE.md
├── LICENSE
├── .gitignore
├── config/
│   ├── 08-meridian-hr-application.xml
│   ├── 09-rule-inactive-from-hr-status.xml
│   ├── 10-rule-lab-reset-hr-identities.xml
│   ├── 11-meridian-ad-create-account-form.xml
│   ├── 12-rule-set-ad-create-policy.xml
│   ├── 13-birthright-roles.xml
│   ├── 14-leaver-rule-and-workflow.xml
│   ├── 15-acquired-hr-application.xml
│   └── 16-rule-copy-identity-mappings.xml
├── docs/
│   └── jml-runbook.md
├── scripts/
│   ├── 01-new-iiq01-vm.ps1
│   ├── 02-install-tomcat9.sh
│   ├── 03-install-mysql8.sh
│   ├── 04-unpack-iiq82.sh
│   ├── 05-create-iiq-db-and-init.sh
│   ├── 06-apply-iiq-82p1-patch.sh
│   ├── 07-generate-hr-feed.py
│   ├── 08-build-meridian-ad-app.py
│   ├── 09-fill-ad-password.py
│   ├── 10-build-birthright-roles.py
│   ├── 11-hr-change.py
│   └── 12-build-acquired-hr-feed.py
└── screenshots/
    └── 01 to 42 (see index)
```

The HR CSVs are not committed. Script 07 rebuilds the Meridian file exactly. The Cedarline file came from a private directory export and is not published.

---

## Screenshot index

| # | File | Shows |
|---|---|---|
| 01 | [01-iiq01-vm-created.png](screenshots/01-iiq01-vm-created.png) | IIQ01 VM created on the lab host |
| 02 | [02-rhel-installation-summary.png](screenshots/02-rhel-installation-summary.png) | RHEL 9.9 installer settings |
| 03 | [03-iiq01-first-ssh-login.png](screenshots/03-iiq01-first-ssh-login.png) | First SSH login, host name, IP, memory, disk |
| 04 | [04-iiq01-stack-java-tomcat-mysql.png](screenshots/04-iiq01-stack-java-tomcat-mysql.png) | Java, Tomcat and MySQL versions |
| 05 | [05-iiq-login-page.png](screenshots/05-iiq-login-page.png) | IIQ login page |
| 06 | [06-iiq-first-login-home.png](screenshots/06-iiq-first-login-home.png) | First login |
| 07 | [07-iiq-about-before-patch.png](screenshots/07-iiq-about-before-patch.png) | Version before the patch |
| 08 | [08-iiq-about-after-patch-8.2p1.png](screenshots/08-iiq-about-after-patch-8.2p1.png) | 8.2p1 after the patch |
| 09 | [09-hr-feed-generated.png](screenshots/09-hr-feed-generated.png) | 4,500-person HR feed generated |
| 10 | [10-iiq-meridian-hr-application.png](screenshots/10-iiq-meridian-hr-application.png) | Meridian HR application |
| 11 | [11-iiq-identity-mappings.png](screenshots/11-iiq-identity-mappings.png) | Identity mappings |
| 12 | [12-iiq-manager-correlation.png](screenshots/12-iiq-manager-correlation.png) | Manager correlation |
| 13 | [13-iiq-inactive-rule-mapping.png](screenshots/13-iiq-inactive-rule-mapping.png) | Inactive from HR status |
| 14 | [14-iiq-hr-aggregation-result.png](screenshots/14-iiq-hr-aggregation-result.png) | First aggregation: 167 "updated" |
| 15 | [15-iiq-identity-refresh-result.png](screenshots/15-iiq-identity-refresh-result.png) | First refresh: 4,334 |
| 16 | [16-iiq-reset-duplicate-identities.png](screenshots/16-iiq-reset-duplicate-identities.png) | Lab reset of merged identities |
| 17 | [17-iiq-hr-aggregation-after-fix.png](screenshots/17-iiq-hr-aggregation-after-fix.png) | 4,500 created after the fix |
| 18 | [18-iiq-identity-refresh-after-fix.png](screenshots/18-iiq-identity-refresh-after-fix.png) | 4,501 examined |
| 19 | [19-iiq-identity-health-check.png](screenshots/19-iiq-identity-health-check.png) | Health check: no managers |
| 20 | [20-iiq-manager-attribute-mapping.png](screenshots/20-iiq-manager-attribute-mapping.png) | Manager mapped to HR managerId |
| 21 | [21-iiq-identity-health-check-after-fix.png](screenshots/21-iiq-identity-health-check-after-fix.png) | 4,499 with a manager |
| 22 | [22-iqservice-installed-app01.png](screenshots/22-iqservice-installed-app01.png) | IQService on APP01 |
| 23 | [23-ad-iiq-managed-ou-and-service-account.png](screenshots/23-ad-iiq-managed-ou-and-service-account.png) | IIQ-Managed OU and svc-iiq-ad |
| 24 | [24-iiq-meridian-ad-test-connection.png](screenshots/24-iiq-meridian-ad-test-connection.png) | AD test connection |
| 25 | [25-ad-department-groups-created.png](screenshots/25-ad-department-groups-created.png) | 16 department groups |
| 26 | [26-iiq-ad-group-aggregation-result.png](screenshots/26-iiq-ad-group-aggregation-result.png) | 16 groups aggregated |
| 27 | [27-iiq-ad-account-aggregation-baseline.png](screenshots/27-iiq-ad-account-aggregation-baseline.png) | Baseline: one account |
| 28 | [28-iiq-ad-create-account-policy.png](screenshots/28-iiq-ad-create-account-policy.png) | AD create policy |
| 29 | [29-joiner-before-hr-new-hire.png](screenshots/29-joiner-before-hr-new-hire.png) | Joiner: HR new hire |
| 30 | [30-joiner-refresh-result.png](screenshots/30-joiner-refresh-result.png) | Joiner refresh |
| 31 | [31-joiner-after-ad-account-created.png](screenshots/31-joiner-after-ad-account-created.png) | Joiner: AD account created |
| 32 | [32-iiq-jobtitle-source-and-ad-target.png](screenshots/32-iiq-jobtitle-source-and-ad-target.png) | Job title mapping fixed |
| 33 | [33-mover-hr-transfer.png](screenshots/33-mover-hr-transfer.png) | Mover: HR transfer |
| 34 | [34-mover-after-ad-group-swapped.png](screenshots/34-mover-after-ad-group-swapped.png) | Mover: AD group swapped |
| 35 | [35-iiq-leaver-lifecycle-event.png](screenshots/35-iiq-leaver-lifecycle-event.png) | Leaver lifecycle event |
| 36 | [36-leaver-before-hr-terminated.png](screenshots/36-leaver-before-hr-terminated.png) | Leaver: HR terminated, AD still enabled |
| 37 | [37-leaver-after-ad-disabled-moved.png](screenshots/37-leaver-after-ad-disabled-moved.png) | Leaver: disabled and moved |
| 38 | [38-backfill-refresh-result.png](screenshots/38-backfill-refresh-result.png) | Backfill for all of Meridian |
| 39 | [39-acquired-hr-feed-built.png](screenshots/39-acquired-hr-feed-built.png) | Entra export to 538 people |
| 40 | [40-cedarline-hr-source-and-mappings.png](screenshots/40-cedarline-hr-source-and-mappings.png) | Cedarline HR and 15 mappings |
| 41 | [41-cedarline-hr-aggregation-result.png](screenshots/41-cedarline-hr-aggregation-result.png) | Cedarline aggregation |
| 42 | [42-cedarline-ad-accounts-created.png](screenshots/42-cedarline-ad-accounts-created.png) | 4,922 in AD, 538 from Cedarline |

---

<div align="center">

## By the numbers

[![Identities](https://img.shields.io/badge/HR_identities-5%2C039-0033A1?style=for-the-badge)](#results)
[![AD accounts](https://img.shields.io/badge/AD_accounts-4%2C922-003366?style=for-the-badge&logo=windows&logoColor=white)](#results)
[![Backfill](https://img.shields.io/badge/Backfill-4%2C384_in_35_min-2DA44E?style=for-the-badge)](#phase-7-everyone-at-once)
[![Broke](https://img.shields.io/badge/Things_that_broke-14-CF222E?style=for-the-badge)](#what-broke-and-how-i-fixed-it)
[![Screenshots](https://img.shields.io/badge/Screenshots-42-6E40C9?style=for-the-badge)](#screenshot-index)

## The Meridian PAM and IGA Program

[![Part 1](https://img.shields.io/badge/Part_1-Install_+_DR_Vault-30363D?style=for-the-badge)](https://github.com/ZayLinux26/cyberark-self-hosted-pam-install)
 &#8594; 
[![Part 2](https://img.shields.io/badge/Part_2-Safes_+_Onboarding-30363D?style=for-the-badge)](https://github.com/ZayLinux26/cyberark-safes-rbac-rest-onboarding)
 &#8594; 
![Part 3](https://img.shields.io/badge/Part_3-CPM_PSM_Break--glass-30363D?style=for-the-badge)
 &#8594; 
[![Part 4, you are here](https://img.shields.io/badge/Part_4-You_are_here-0078D4?style=for-the-badge)](#top)
 &#8594; 
![Part 5](https://img.shields.io/badge/Part_5-Roles_SoD_Certs-30363D?style=for-the-badge)
 &#8594; 
![Part 6](https://img.shields.io/badge/Part_6-IIQ_to_CyberArk_bridge-30363D?style=for-the-badge)

<sub>Parts 1 to 3 build the CyberArk platform and controls. Part 4 makes HR the source of truth for AD accounts. Parts 5 and 6 add governance and connect IIQ to CyberArk.</sub>

## Let's talk identity

I'm Zay, and I build identity and privileged access systems end to end, then document them so someone else can run them. If you're working on IGA or PAM, I'd like to hear about it.

[![LinkedIn](https://img.shields.io/badge/Connect_on-LinkedIn-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/isaiah-herard)
[![GitHub](https://img.shields.io/badge/Follow_on-GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/ZayLinux26)
[![Email](https://img.shields.io/badge/Email-isaiahherard26%40gmail.com-EA4335?style=for-the-badge&logo=gmail&logoColor=white)](mailto:isaiahherard26@gmail.com)
[![Portfolio](https://img.shields.io/badge/Full-IAM_Portfolio-6E40C9?style=for-the-badge&logo=github&logoColor=white)](https://github.com/ZayLinux26/iam-analyst-portfolio)

[![Stars](https://img.shields.io/github/stars/ZayLinux26/sailpoint-iiq-hr-jml-active-directory?style=for-the-badge&logo=github&label=Stars&color=F5C518)](https://github.com/ZayLinux26/sailpoint-iiq-hr-jml-active-directory/stargazers)
[![Last commit](https://img.shields.io/github/last-commit/ZayLinux26/sailpoint-iiq-hr-jml-active-directory?style=for-the-badge&logo=git&logoColor=white&label=Last_updated)](https://github.com/ZayLinux26/sailpoint-iiq-hr-jml-active-directory/commits/main)
[![License: MIT](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](LICENSE)

<sub>Meridian Health Partners and Cedarline Health Analytics are fictional organizations. All HR data in this lab is synthetic. SailPoint IdentityIQ was used under license and is not included in this repo.</sub>

[![Back to top](https://img.shields.io/badge/Back_to_top-555555?style=for-the-badge&logo=github&logoColor=white)](#top)

</div>
