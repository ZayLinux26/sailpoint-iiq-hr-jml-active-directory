#!/bin/bash
# 05-create-iiq-db-and-init.sh - run as root on IIQ01.
# Creates the IIQ 8.2 databases with random (non-default) passwords, stores them encrypted in
# iiq.properties, imports init.xml + init-lcm.xml, then starts Tomcat.
set -e
cd /opt/tomcat/webapps/identityiq/WEB-INF
umask 077
echo "== 1. random DB passwords (saved only to /root/iiq-db-passwords.txt, never printed)"
P1=$(openssl rand -base64 24 | tr -d '/+=' | cut -c1-20)
P2=$(openssl rand -base64 24 | tr -d '/+=' | cut -c1-20)
printf "identityiq=%s\nidentityiqPlugin=%s\n" "$P1" "$P2" > /root/iiq-db-passwords.txt
echo "== 2. create databases + tables from SailPoint's script, with our passwords swapped in"
sed -e "s/BY 'identityiq'/BY '$P1'/g" -e "s/BY 'identityiqPlugin'/BY '$P2'/g" \
    database/create_identityiq_tables-8.2.mysql > /root/create-iiq.sql
echo "default passwords left in script: $(grep -c -e "BY 'identityiq'" -e "BY 'identityiqPlugin'" /root/create-iiq.sql || true)"
mysql < /root/create-iiq.sql
shred -u /root/create-iiq.sql
echo "tables in identityiq: $(mysql -N -e "select count(*) from information_schema.tables where table_schema='identityiq'")"
echo "== 3. encrypt the passwords with IIQ's own tool and put them in iiq.properties"
E1=$(sudo -u tomcat bin/iiq encrypt "$P1" | tail -1)
E2=$(sudo -u tomcat bin/iiq encrypt "$P2" | tail -1)
[[ $E1 == 1:* && $E2 == 1:* ]] || { echo "STOP: iiq encrypt gave unexpected output"; exit 1; }
sed -i "s|^dataSource.password=.*|dataSource.password=$E1|" classes/iiq.properties
sed -i "s|^pluginsDataSource.password=.*|pluginsDataSource.password=$E2|" classes/iiq.properties
chown tomcat:tomcat classes/iiq.properties && chmod 640 classes/iiq.properties
echo "== 4. import IIQ's starter objects (init.xml) and Lifecycle Manager (init-lcm.xml) - several minutes"
cd bin
printf "import init.xml\nimport init-lcm.xml\nquit\n" | sudo -u tomcat ./iiq console 2>&1 | tail -8
echo "== 5. start Tomcat and wait for the IIQ login page"
systemctl start tomcat
for i in $(seq 1 36); do
  C=$(curl -s -o /dev/null -w %{http_code} http://localhost:8080/identityiq/login.jsf || true)
  [ "$C" = "200" ] && break
  sleep 5
done
echo "IIQ login page HTTP code: $C"
# end
