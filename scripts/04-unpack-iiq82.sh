#!/bin/bash
# 04-unpack-iiq82.sh - run as root on IIQ01. Unpacks IIQ 8.2 into Tomcat and prints what the DB setup needs.
set -e
echo "== 1. unzip IIQ 8.2"
dnf -y -q install unzip
mkdir -p /opt/iiq-install/iiq82
unzip -o -q /opt/iiq-install/identityiq-8.2.zip -d /opt/iiq-install/iiq82
ls /opt/iiq-install/iiq82
W=$(find /opt/iiq-install/iiq82 -name identityiq.war | head -1)
echo "WAR file: $W"
echo "== 2. deploy into Tomcat as /identityiq (Tomcat stopped while we work)"
systemctl stop tomcat
mkdir -p /opt/tomcat/webapps/identityiq
cd /opt/tomcat/webapps/identityiq
unzip -o -q "$W"
chmod +x WEB-INF/bin/iiq
chown -R tomcat:tomcat /opt/tomcat/webapps/identityiq
echo "== 3. database script: users and databases"
grep -n -i -e "create user" -e "identified" -e "create database" WEB-INF/database/create_identityiq_tables-8.2.mysql
echo "== 4. iiq.properties datasource lines"
grep -n -e "^dataSource" -e "^pluginsDataSource" WEB-INF/classes/iiq.properties
echo "== 5. JDBC driver bundled?"
ls WEB-INF/lib | grep -i -e mysql -e mariadb || echo "NO MySQL driver in WEB-INF/lib"
# end
