#!/bin/bash
# 02-install-tomcat9.sh - run as root on IIQ01 (RHEL 9). Installs Apache Tomcat 9 for SailPoint IIQ 8.2.
set -e
echo "== 1. tools"
dnf -y -q install tar curl
echo "== 2. tomcat service account (no login shell)"
id tomcat >/dev/null 2>&1 || useradd -r -m -U -d /opt/tomcat -s /sbin/nologin tomcat
echo "== 3. download latest Tomcat 9 from Apache"
V=$(curl -s https://dlcdn.apache.org/tomcat/tomcat-9/ | grep -o "v9\.0\.[0-9]*" | sort -V | tail -1 | tr -d v)
echo "Latest Tomcat 9 is $V"
curl -fsSL -o /tmp/tomcat9.tar.gz https://dlcdn.apache.org/tomcat/tomcat-9/v$V/bin/apache-tomcat-$V.tar.gz
tar -xzf /tmp/tomcat9.tar.gz -C /opt/tomcat --strip-components=1
chown -R tomcat:tomcat /opt/tomcat
echo "== 4. systemd service (heap 2-6 GB for IIQ)"
JH=$(dirname $(dirname $(readlink -f $(which java))))
cat > /etc/systemd/system/tomcat.service <<EOF
[Unit]
Description=Apache Tomcat 9 for SailPoint IdentityIQ
After=network.target mysqld.service

[Service]
Type=forking
User=tomcat
Group=tomcat
Environment=JAVA_HOME=$JH
Environment=CATALINA_HOME=/opt/tomcat
Environment=CATALINA_BASE=/opt/tomcat
Environment=CATALINA_PID=/opt/tomcat/temp/tomcat.pid
Environment="CATALINA_OPTS=-Xms2g -Xmx6g"
ExecStart=/opt/tomcat/bin/startup.sh
ExecStop=/opt/tomcat/bin/shutdown.sh

[Install]
WantedBy=multi-user.target
EOF
echo "== 5. open port 8080 and start"
firewall-cmd -q --permanent --add-port=8080/tcp
firewall-cmd -q --reload
systemctl daemon-reload
systemctl enable --now tomcat
sleep 8
echo "Tomcat answers with HTTP code: $(curl -s -o /dev/null -w %{http_code} http://localhost:8080/)"
/opt/tomcat/bin/version.sh | grep -e "Server version" -e "JVM Version"
# end
