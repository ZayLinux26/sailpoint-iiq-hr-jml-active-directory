#!/usr/bin/env python3
"""Build config/13-birthright-roles.xml: one IT role + one business role per Meridian department.

IT role "AD - <Dept>"          -> Meridian AD entitlement memberOf = CN=IIQ-Dept-<Dept>,OU=Groups,OU=IIQ-Managed,...
Business role "Birthright - <Dept>" -> auto-assigned when identity department == <Dept> and the identity is active;
                                     requires the IT role, so Identity Refresh with "provision assignments"
                                     creates the AD account (Joiner), swaps groups (Mover) and removes them (Leaver).
"""
import re, sys
from xml.sax.saxutils import quoteattr, escape

DEPTS = ["Clinical Operations", "Customer Support", "Executive", "Facilities", "Finance",
         "Human Resources", "Identity Security", "Infrastructure", "Internal Audit",
         "Legal and Compliance", "Patient Access", "Payments Apps", "Pharmacy",
         "Revenue Cycle", "Sales and Marketing", "Service Desk"]
GROUP_OU = "OU=Groups,OU=IIQ-Managed,DC=meridian,DC=lab"

out = ['<?xml version="1.0" encoding="UTF-8"?>',
       '<!DOCTYPE sailpoint PUBLIC "sailpoint.dtd" "sailpoint.dtd">',
       '<sailpoint>']
for d in DEPTS:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", d).strip("-")
    dn = f"CN=IIQ-Dept-{slug},{GROUP_OU}"
    it = f"AD - {d}"
    out.append(f'''  <Bundle displayName={quoteattr(it)} name={quoteattr(it)} type="it">
    <Attributes><Map><entry key="sysDescriptions"><value><Map>
      <entry key="en_US" value={quoteattr(f"AD group IIQ-Dept-{slug} on Meridian AD")}/>
    </Map></value></entry></Map></Attributes>
    <Owner><Reference class="sailpoint.object.Identity" name="spadmin"/></Owner>
    <Profiles>
      <Profile>
        <ApplicationRef><Reference class="sailpoint.object.Application" name="Meridian AD"/></ApplicationRef>
        <Constraints>
          <Filter operation="CONTAINS_ALL" property="memberOf">
            <Value><List><String>{escape(dn)}</String></List></Value>
          </Filter>
        </Constraints>
      </Profile>
    </Profiles>
  </Bundle>''')
for d in DEPTS:
    br = f"Birthright - {d}"
    js = d.replace("\\", "\\\\").replace('"', '\\"')
    out.append(f'''  <Bundle displayName={quoteattr(br)} name={quoteattr(br)} type="business">
    <Attributes><Map><entry key="sysDescriptions"><value><Map>
      <entry key="en_US" value={quoteattr(f"Day-one access for active {d} staff. Assigned automatically from the HR department.")}/>
    </Map></value></entry></Map></Attributes>
    <Owner><Reference class="sailpoint.object.Identity" name="spadmin"/></Owner>
    <Requirements>
      <Reference class="sailpoint.object.Bundle" name={quoteattr(f"AD - {d}")}/>
    </Requirements>
    <Selector>
      <IdentitySelector>
        <Script>
          <Source>return "{escape(js)}".equals(identity.getAttribute("department")) &amp;&amp; !identity.isInactive();</Source>
        </Script>
      </IdentitySelector>
    </Selector>
  </Bundle>''')
out.append('</sailpoint>')
sys.stdout.write("\n".join(out) + "\n")
