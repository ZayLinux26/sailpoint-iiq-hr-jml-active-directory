# JML runbook: Meridian IdentityIQ

How to run Joiner, Mover and Leaver in this lab, and how to check each one in AD. Each section says whether it was tested in this build.

## Before you start

1. Start the VMs on CALAB-HOST01: `Start-VM -Name DC01, APP01, IIQ01`. Give IIQ01 about two minutes for Tomcat.
2. In a new PowerShell window, get the AD credential for checks: `$cred = Get-Credential MERIDIANLAB\Administrator`.
3. IIQ UI: `http://iiq01.meridian.lab:8080/identityiq` (the host needs a hosts entry for `iiq01.meridian.lab`).

## Simulate an HR change (tested)

All changes go through `scripts/11-hr-change.py`, copied to `/opt/iiq-hr/hr-change.py` on IIQ01. It backs up the feed to `/opt/iiq-hr/backup/` before every change.

```powershell
ssh root@192.168.50.50 "python3 /opt/iiq-hr/hr-change.py joiner Jordan Reyes Finance 'Financial Analyst'"
ssh root@192.168.50.50 "python3 /opt/iiq-hr/hr-change.py mover E05501 'Internal Audit' 'IT Auditor'"
ssh root@192.168.50.50 "python3 /opt/iiq-hr/hr-change.py leaver E05501"
ssh root@192.168.50.50 "python3 /opt/iiq-hr/hr-change.py show E05501"
```

## Run IIQ (tested)

1. Setup > Tasks > **Meridian HR - Account Aggregation** > Execute. About 7 minutes.
2. Then **Meridian - JML Refresh one person** (one identity) or **Meridian - JML Refresh all** (about 35 minutes the first time).
3. For Cedarline people (IDs starting with A): **Cedarline HR - Account Aggregation**, then **Cedarline - JML Refresh**.

The refresh must have these options ticked: refresh identity attributes, refresh manager status, refresh assigned and detected roles, provision assignments, synchronize attributes, process events. Without "process events" the Leaver never fires.

## Check AD (tested)

```powershell
Invoke-Command -VMName DC01 -Credential $cred {
  Get-ADUser -Filter "EmployeeID -eq 'E05501'" -Properties Department, Title, Description, MemberOf |
    Select SamAccountName, Enabled, Department, Title, Description, DistinguishedName,
      @{n='Groups';e={($_.MemberOf | ForEach-Object { ($_ -split ',')[0] -replace 'CN=' }) -join ', '}} | Format-List
}
```

Expected:

| Event | Enabled | OU | Groups | Description |
|---|---|---|---|---|
| Joiner | True | People | IIQ-Dept-<new dept> | Created by SailPoint IIQ (Joiner) |
| Mover | True | People | IIQ-Dept-<new dept> only | unchanged |
| Leaver | False | Disabled | none | Disabled by SailPoint IIQ (Leaver) <date> |

Population counts:

```powershell
Invoke-Command -VMName DC01 -Credential $cred {
  "People OU: " + @(Get-ADUser -Filter * -SearchBase "OU=People,OU=IIQ-Managed,DC=meridian,DC=lab").Count
  "Cedarline: " + @(Get-ADUser -Filter "EmployeeID -like 'A*'" -SearchBase "OU=People,OU=IIQ-Managed,DC=meridian,DC=lab").Count
}
```

Build result: People OU 4,922, Cedarline 538.

## Undo an HR change (documented, not tested)

Copy the newest file in `/opt/iiq-hr/backup/` back over `/opt/iiq-hr/meridian_hr_feed.csv`, then aggregate and refresh. A Terminated person set back to Active will get the Birthright role again, but the account stays in `OU=Disabled` and disabled: there is no rehire workflow yet.

## Shut down (tested)

```powershell
Stop-VM -Name IIQ01, APP01, DC01
```

Use `Stop-VM`, not `Save-VM`. Azure moves the host to different hardware after a deallocate, and saved states then refuse to start.
