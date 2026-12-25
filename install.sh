#!/bin/sh
# Im Container als root ausfuehren, im Ordner mit index.html und server.py
set -e
apt-get update && apt-get install -y python3 ca-certificates
systemctl disable --now nginx 2>/dev/null || true
mkdir -p /opt/ticketpresse
cp index.html album.html server.py /opt/ticketpresse/
cat > /etc/systemd/system/ticketpresse.service <<UNIT
[Unit]
Description=Ticketpresse
After=network.target
[Service]
ExecStart=/usr/bin/python3 /opt/ticketpresse/server.py
Restart=always
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable ticketpresse
systemctl restart ticketpresse
