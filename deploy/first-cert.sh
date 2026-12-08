#!/bin/sh
# Issue the first Let's Encrypt certificate. Usage: DOMAIN=api.example.com EMAIL=you@mail.com ./deploy/first-cert.sh
set -e
: "${DOMAIN:?set DOMAIN}" "${EMAIL:?set EMAIL}"
C="docker compose -f docker-compose.yml -f deploy/docker-compose.prod.yml"
# Temporary self-signed certificate so Nginx can start
$C run --rm --entrypoint sh certbot -c "mkdir -p /etc/letsencrypt/live/$DOMAIN && \
  openssl req -x509 -nodes -newkey rsa:2048 -days 1 -subj /CN=localhost \
  -keyout /etc/letsencrypt/live/$DOMAIN/privkey.pem -out /etc/letsencrypt/live/$DOMAIN/fullchain.pem"
$C up -d nginx
$C run --rm --entrypoint sh certbot -c "rm -rf /etc/letsencrypt/live/$DOMAIN /etc/letsencrypt/archive/$DOMAIN /etc/letsencrypt/renewal/$DOMAIN.conf"
$C run --rm certbot certonly --webroot -w /var/www/acme -d "$DOMAIN" --email "$EMAIL" --agree-tos --no-eff-email
$C exec nginx nginx -s reload
echo "HTTPS ready: https://$DOMAIN/health"
