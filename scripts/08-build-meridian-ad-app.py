#!/usr/bin/env python3
# Builds the "Meridian AD" (Active Directory - Direct) application XML from IIQ's own
# ConnectorRegistry template, so account/group schemas match what IIQ 8.2 ships.
# The svc-iiq-ad password is NOT stored here: placeholder __SVC_PW__ is filled by 09-fill-ad-password.py.
import re, sys
REG = '/root/registry.xml'
OUT = '/opt/iiq-hr/meridian-ad-app.xml'
t = open(REG, encoding='utf-8', errors='ignore').read()
x = None
for m in re.finditer(r'<Application\b[^>]*>', t):
    tag = m.group(0)
    if 'type="Active Directory - Direct"' in tag and not tag.endswith('/>'):
        end = t.find('</Application>', m.start())
        x = t[m.start():end + len('</Application>')]
        break
if not x:
    sys.exit('AD template not found')
tag = re.match(r'<Application\b[^>]*>', x).group(0)
newtag = re.sub(r' name="[^"]*"', ' name="Meridian AD"', tag)
newtag = re.sub(r' (template|id|created|modified)="[^"]*"', '', newtag)
x = newtag + x[len(tag):]
# drop any empty copies of the keys we set
for k in ['IQServiceHost', 'IQServicePort', 'forestSettings', 'domainSettings', 'searchDNs', 'group.searchDNs']:
    x = re.sub(r'<entry key="%s"\s*/>' % re.escape(k), '', x)
    x = re.sub(r'<entry key="%s" value="[^"]*"\s*/>' % re.escape(k), '', x)
    if 'entry key="%s"' % k in x:
        print('WARNING: template already has', k)
F = '<value><Boolean></Boolean></value>'
ours = f'''
<entry key="IQServiceHost" value="192.168.50.40"/>
<entry key="IQServicePort" value="5050"/>
<entry key="forestSettings"><value><List><Map>
  <entry key="forestName" value="meridian.lab"/>
  <entry key="gcServer" value="dc01.meridian.lab:3268"/>
  <entry key="user" value="svc-iiq-ad@meridian.lab"/>
  <entry key="password" value="__SVC_PW__"/>
  <entry key="authorizationType" value="simple"/>
  <entry key="useSSL">{F}</entry>
  <entry key="isResourceForest">{F}</entry>
  <entry key="manageAllDomains">{F}</entry>
</Map></List></value></entry>
<entry key="domainSettings"><value><List><Map>
  <entry key="forestName" value="meridian.lab"/>
  <entry key="domainDN" value="DC=meridian,DC=lab"/>
  <entry key="domainNetBIOS" value="MERIDIANLAB"/>
  <entry key="user" value="svc-iiq-ad@meridian.lab"/>
  <entry key="password" value="__SVC_PW__"/>
  <entry key="servers"><value><List><String>dc01.meridian.lab</String></List></value></entry>
  <entry key="port" value="389"/>
  <entry key="authorizationType" value="simple"/>
  <entry key="useSSL">{F}</entry>
</Map></List></value></entry>
<entry key="searchDNs"><value><List><Map>
  <entry key="searchDN" value="OU=IIQ-Managed,DC=meridian,DC=lab"/>
  <entry key="searchScope" value="SUBTREE"/>
  <entry key="iterateSearchFilter" value="(&amp;(objectclass=user)(objectcategory=person))"/>
</Map></List></value></entry>
<entry key="group.searchDNs"><value><List><Map>
  <entry key="searchDN" value="OU=IIQ-Managed,DC=meridian,DC=lab"/>
  <entry key="searchScope" value="SUBTREE"/>
  <entry key="iterateSearchFilter" value="(objectclass=group)"/>
</Map></List></value></entry>
'''
i = x.find('<Map>', x.find('<Attributes>'))
x = x[:i + 5] + ours + x[i + 5:]
doc = '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE Application PUBLIC "sailpoint.dtd" "sailpoint.dtd">\n' + x + '\n'
import xml.dom.minidom
xml.dom.minidom.parseString(x.encode())  # well-formed check
open(OUT, 'w').write(doc)
print('OK wrote', OUT, len(doc), 'chars; schemas:', re.findall(r'<Schema[^>]*objectType="([^"]+)"', x))
print('TAG:', re.sub(r'\s+', ' ', newtag)[:250])
