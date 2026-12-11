#!/bin/bash
# 06-apply-iiq-82p1-patch.sh - run as root on IIQ01. Applies the IIQ 8.2p1 patch with backups first.
set -e
W=/opt/tomcat/webapps/identityiq
B=/opt/iiq-backup/$(date +%Y%m%d-%H%M)
echo "== 1. stop Tomcat (IIQ must be down while patching)"
systemctl stop tomcat
echo "== 2. backups: database dump + copy of the web app"
mkdir -p $B
mysqldump --single-transaction --databases identityiq identityiqPlugin | gzip > $B/iiq-db-before-8.2p1.sql.gz
tar -czf $B/identityiq-webapp-before-8.2p1.tgz -C /opt/tomcat/webapps identityiq
cp -p $W/WEB-INF/classes/iiq.properties $B/iiq.properties
ls -lh $B
echo "== 3. unpack the patch over IIQ (keep our iiq.properties)"
cd $W
unzip -o -q /opt/iiq-install/identityiq-8.2p1.jar
cp -p $B/iiq.properties WEB-INF/classes/iiq.properties
chmod +x WEB-INF/bin/iiq
chown -R tomcat:tomcat $W
echo "== 4. database upgrade script for 8.2p1, if the patch ships one"
U=$(ls WEB-INF/database/upgrade_identityiq_tables-8.2p1.mysql 2>/dev/null || true)
if [ -n "$U" ]; then echo "running $U"; mysql < "$U"; else echo "none in this patch"; fi
echo "== 5. iiq patch 8.2p1 (updates IIQ's objects in the database)"
cd WEB-INF/bin
sudo -u tomcat ./iiq patch 8.2p1 2>&1 | tail -6
echo "== 6. start Tomcat and wait for login page"
systemctl start tomcat
for i in $(seq 1 36); do
  C=$(curl -s -o /dev/null -w %{http_code} http://localhost:8080/identityiq/login.jsf || true)
  [ "$C" = "200" ] && break
  sleep 5
done
echo "IIQ login page HTTP code: $C"
# end
