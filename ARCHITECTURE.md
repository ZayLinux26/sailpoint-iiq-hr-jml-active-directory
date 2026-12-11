# Architecture: SailPoint IdentityIQ HR-Driven JML for Meridian

This is the architecture record for Part 4 of the Meridian PAM and IGA Program. The [README](README.md) has the story and the evidence. This file has the views, trust boundaries, ownership, failure modes and the full decision log.

Parts 1 and 2 built the CyberArk platform, the `meridian.lab` domain, DNS, the enterprise CA and APP01. Part 4 adds IIQ01 and makes HR the source of truth for the accounts in one OU of that domain.

## Component view

```mermaid
flowchart LR
    subgraph Sources["Authoritative sources (files on IIQ01)"]
        MHR["meridian_hr_feed.csv<br/>4,501 rows"]
        CHR["acquired_hr_feed.csv<br/>538 rows"]
    end
    ENTRA["Entra ID tenant<br/>one-time user export"] -. "CSV, scrubbed, shredded" .-> CHR
    subgraph Lab["CALAB-HOST01, LabNAT 192.168.50.0/24"]
        subgraph IIQ01["IIQ01 .50, RHEL 9.9"]
            TOM["Tomcat 9<br/>IdentityIQ 8.2p1"]
            DB[("MySQL 8<br/>127.0.0.1")]
        end
        APP01["APP01 .40<br/>IQService :5050"]
        DC01["DC01 .10<br/>AD DS, DNS, CA"]
    end
    MHR --> TOM
    CHR --> TOM
    TOM --- DB
    TOM -- "TCP 5050" --> APP01
    APP01 -- "LDAP / ADSI as svc-iiq-ad" --> DC01
```

## Identity model

```mermaid
flowchart TB
    HR["HR row<br/>employeeId, department, jobTitle, managerId, status"] --> ID["IIQ identity<br/>name = employeeId"]
    ID -->|"department = X and not inactive"| BR["Business role<br/>Birthright - X"]
    BR -->|requires| IT["IT role<br/>AD - X"]
    IT -->|"memberOf CONTAINS_ALL"| GRP["AD group IIQ-Dept-X"]
    ID -->|"status = Terminated"| INACT["inactive = true"]
    INACT -->|"IdentityTrigger"| LV["Workflow Meridian Leaver<br/>disable, stamp, move"]
```

How this maps to SailPoint Identity Security Cloud, for the later migration:

| IIQ (this build) | ISC equivalent |
|---|---|
| Meridian HR, Cedarline HR (DelimitedFile, authoritative) | Authoritative delimited file sources |
| Identity attribute mappings | Identity profile attribute mappings (transforms where needed) |
| Inactive rule (status = Terminated) | Lifecycle state from an identity attribute |
| IT role "AD - X" | Access profile on the AD source |
| Business role "Birthright - X" with a selector | Role with a membership criteria |
| Create policy form | AD source create account profile |
| Leaver workflow | Lifecycle state "inactive" with account disable and an OU move |

The only IIQ-specific code that would need rewriting is the Leaver workflow and the create policy's BeanShell. Everything else is configuration.

## Sequence: one HR change becomes an AD change

```mermaid
sequenceDiagram
    participant HR as HR feed
    participant AGG as HR aggregation
    participant REF as JML refresh
    participant ROLE as Role engine
    participant LE as Leaver event
    participant IQS as IQService
    participant AD as AD
    HR->>AGG: Row added, changed or Terminated
    AGG->>REF: HR link updated
    REF->>ROLE: Attributes refreshed, roles re-evaluated
    ROLE->>IQS: Create account / add group / remove group
    REF->>LE: Trigger true when active becomes inactive
    LE->>IQS: Disable, then description + AC_NewParent
    IQS->>AD: Apply as svc-iiq-ad
```

## Trust boundaries

| Boundary | Direction | Protocol | What crosses | Control |
|---|---|---|---|---|
| HR files to IIQ | Local read | File | HR rows | tomcat-owned files, backup per change |
| IIQ to IQService | IIQ01 to APP01 | TCP 5050 | Provisioning requests, initial passwords | Windows Firewall allows only 192.168.50.50. No TLS (F3) |
| IQService to AD | APP01 to DC01 | LDAP / ADSI | Account writes | `svc-iiq-ad` delegated on `OU=IIQ-Managed` only |
| IIQ to MySQL | Local | 127.0.0.1:3306 | All IIQ data | MySQL bound to loopback, random encrypted DB passwords |
| Admin to IIQ UI | Host to IIQ01 | HTTP 8080 | spadmin session | Lab network only. No TLS (F1) |
| Admin to IIQ01 shell | Host to IIQ01 | SSH, ed25519 key | Commands, config files | Key auth from the host |
| Entra to lab | Manual, one time | CSV download | User list | Converted by script 12, raw file shredded, tenant domain not written |

## Who owns what

| Object or attribute | Single writer |
|---|---|
| Person data (name, department, title, manager, status, dates) | HR feed |
| IIQ identity attributes | Identity refresh from HR mappings |
| AD accounts, OU placement and `IIQ-Dept-*` membership under `OU=IIQ-Managed` | IIQ |
| AD `department`, `title` | IIQ target mappings |
| Everything outside `OU=IIQ-Managed` | Not IIQ (AD admins, Parts 1 and 2) |
| `IIQ-Dept-*` groups themselves | Created once by hand. IIQ only changes membership |

## Failure modes

| If this fails | What happens | Fails |
|---|---|---|
| HR file missing | Aggregation errors. No changes | Closed |
| HR file wrong (for example everyone Terminated) | Refresh would disable many accounts. No guard yet (F10) | Open, high impact |
| IQService / APP01 | Provisioning fails, IIQ retries. AD unchanged | Closed |
| DC01 | Same | Closed |
| MySQL / IIQ01 | IIQ down. AD keeps current state. Leavers stay enabled until it's back | Closed for changes, open for leavers |
| Refresh not run | JML waits. No schedule yet (F8) | Open |
| `svc-iiq-ad` password expires or is changed | Every provisioning call fails | Closed, visible in task results |

## Measured numbers

| Measure | Value | Measured or estimated |
|---|---|---|
| Meridian HR aggregation, 4,500 rows | 6 min 36 s (average 7 min 20 s) | Measured, screenshot 17 |
| Identity refresh, 4,501 identities, attributes only | 8 min 33 s | Measured, screenshot 18 |
| Backfill refresh with provisioning, 4,496 identities | 34 min 58 s, about 2 accounts per second | Measured, screenshot 38 |
| AD accounts created | 4,384 Meridian + 538 Cedarline = 4,922 | Measured in AD |
| Joiner, HR change to AD account | One aggregation plus one refresh. Not timed end to end | Not measured |

## Decision log

| ID | Decision | Why | Rejected alternative |
|---|---|---|---|
| D1 | One RHEL 9.9 server for Tomcat, IIQ and MySQL, 12 GB | Fits the nested lab. RHEL is the common enterprise Linux | Windows Server (less typical for IIQ), separate DB server (RAM) |
| D2 | Random DB passwords, encrypted with `iiq encrypt`, plain copy only in a root-only file | SailPoint's create script uses the user name as the password | Keeping the defaults |
| D3 | Install base 8.2, then patch to 8.2p1 with a DB dump and web app backup | Shows a real patch with a rollback point | Starting from a patched build |
| D4 | HR as a CSV DelimitedFile source | Most real HR integrations start as a nightly file | JDBC to a fake HR database |
| D5 (Revised) | Identity name and display attribute = employeeId | Original `displayName` merged 167 people who shared a name | Correlation rules to split them afterwards |
| D6 | Inactive only on Terminated. Leave of Absence keeps access | Simple, explainable policy. Documented as F7 | Disable on leave |
| D7 | IQService on APP01 | Keep third-party services off the domain controller | Install on DC01 |
| D8 | IIQ owns `OU=IIQ-Managed`, outside `OU=Meridian` | Limits blast radius. Part 2's Cloud Sync is scoped to `OU=Meridian`, so 5,000 lab users stay out of the tenant | Put accounts in `OU=Meridian` |
| D9 | `svc-iiq-ad` has full control on `OU=IIQ-Managed` only | Least privilege | Domain Admin |
| D10 (Revised) | Meridian AD application built from SailPoint's ConnectorRegistry template as XML | The UI form would not save forest, domain and search DN rows | Keep fighting the form |
| D11 | Birthright = business role (selector) requiring an IT role, provisioned by refresh | Standard IIQ pattern and maps 1:1 onto ISC roles and access profiles | A custom Joiner workflow |
| D12 | sAMAccountName = initial + last name + employee number. CN = Display Name (EmployeeID) | Unique without a uniqueness rule, and readable | A uniqueness counter rule |
| D13 | Leaver disables and moves to `OU=Disabled`, keeps the account | Evidence, rehire, and safer than delete | Delete on termination |
| D14 (New) | Exclude the 7 Part 2 people from the backfill | They have accounts in `OU=Meridian` with CyberArk group memberships. Correlating is right, duplicating is wrong | Let IIQ create a second account |
| D15 (Revised) | Acquired company from an Entra export, converted by script and shredded | The old AD VM was planned, but the tenant export was current and needs no connection | Live Entra connector (out of scope), the old AD VM |
| D16 (New) | Cedarline uses Meridian's columns and departments, mappings copied by rule | One set of roles and policies for both companies | A separate identity model per company |

Revised means the decision changed during the build. New means it wasn't in the plan.
