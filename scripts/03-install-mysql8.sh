#!/bin/bash
# 03-install-mysql8.sh - run as root on IIQ01 (RHEL 9). Installs MySQL 8.0 tuned for SailPoint IIQ 8.2.
set -e
echo "== 1. install MySQL 8.0 from Red Hat AppStream"
dnf -y -q install mysql-server
echo "== 2. IIQ settings: local-only, READ-COMMITTED, 2 GB buffer pool"
cat > /etc/my.cnf.d/identityiq.cnf <<EOF
[mysqld]
# IIQ runs on this same server, so the database never listens on the network
bind-address=127.0.0.1
# SailPoint recommends READ-COMMITTED for IIQ on MySQL
transaction_isolation=READ-COMMITTED
innodb_buffer_pool_size=2G
max_allowed_packet=256M
max_connections=300
EOF
echo "== 3. start and enable at boot"
systemctl enable --now mysqld
echo "== 4. check"
mysql --version
mysql -N -e "SELECT @@bind_address, @@transaction_isolation, @@innodb_buffer_pool_size/1024/1024/1024 AS buffer_gb;"
systemctl is-active mysqld
# end
