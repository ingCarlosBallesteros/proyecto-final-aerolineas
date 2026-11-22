#!/bin/sh
# Certbot ejecuta este hook únicamente después de renovar un certificado.
set -eu
/usr/sbin/nginx -t
/usr/bin/systemctl reload nginx
