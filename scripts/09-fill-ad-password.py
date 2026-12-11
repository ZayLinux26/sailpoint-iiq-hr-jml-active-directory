#!/usr/bin/env python3
# Asks for the svc-iiq-ad password (never shown or saved to the repo) and writes a one-time
# import file readable only by tomcat. Delete it right after the console import.
import getpass, os, pwd
from xml.sax.saxutils import quoteattr
pw = getpass.getpass('svc-iiq-ad password: ')
src = open('/opt/iiq-hr/meridian-ad-app.xml').read()
out = '/tmp/meridian-ad-import.xml'
if os.path.exists(out): os.remove(out)  # /tmp is sticky; root can't overwrite tomcat's old copy
open(out, 'w').write(src.replace('"__SVC_PW__"', quoteattr(pw)))
u = pwd.getpwnam('tomcat'); os.chown(out, u.pw_uid, u.pw_gid); os.chmod(out, 0o600)
print('ready:', out)
