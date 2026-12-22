# Installation on kmbhelp

[Deutsch](../../docs/installation-kmbhelp.md) · **English**

Step-by-step procedure for delivering the seals on the existing server **kmbhelp** at `https://www.ppcshop.online/seal/`. It is based on the general procedure [Installation on an existing server](installation-bestehender-server.md); here it is tailored to kmbhelp and condensed to one page.

**Assumptions about kmbhelp** (from the KMBHelp operating documentation): Debian 13, **nginx** in front with certbot certificates, firewall **ufw**, KMBHelp itself under `/opt/kmbhelp`. Step 1 checks this. If anything differs, continue in the general procedure with the matching case (section 3 there).

**What changes on kmbhelp:** admin user `ppcshop` (if new), system user `seal-sync`, clone `/opt/ppcshop-seal`, sync timer, a separate nginx site for `www.ppcshop.online` plus a certificate for it. **Unchanged:** KMBHelp, its nginx site and its certificate, `/etc/ssh`, the firewall rules (provided 80/443 are already open).

Duration: approx. 30 minutes, most of it waiting for DNS. No restart of KMBHelp or the machine is needed; nginx is only reloaded (`reload`), existing connections stay up.

---

## 0. Beforehand, on your own machine

DNS for `www.ppcshop.online` must point to kmbhelp **before** the certificate is requested (step 8):

```bash
dig +short A    www.ppcshop.online
dig +short AAAA www.ppcshop.online
dig +short A    <kmbhelp-hostname>        # must return the same address
```

If `www.ppcshop.online` still points elsewhere (e.g. to another web server of the shop), carry out steps 1 to 7 anyway and step 8 only after the DNS change.

Log in with the existing admin access:

```bash
ssh <existing-admin>@<kmbhelp-hostname>
```

## 1. Inventory (read only)

```bash
script -a ~/bestand-vor-ppcshop-seal-$(date +%F).txt     # recording, "exit" at the end
. /etc/os-release; echo "$PRETTY_NAME"                      # expected: Debian GNU/Linux 13 (trixie)
sudo ss -tlnp | grep -E ':(80|443|9080)\b'                  # expected: nginx on 80 and 443
sudo nginx -T 2>/dev/null | grep -E 'server_name' | sort -u # existing names
sudo nginx -T 2>/dev/null | grep -n 'ppcshop\|/seal'        # expected: empty
sudo ufw status verbose                                     # expected: active, 80 and 443 (or "Nginx Full") allowed
sudo certbot certificates                                   # certificates of KMBHelp
id ppcshop; id seal-sync; ls -ld /opt /opt/ppcshop-seal /srv/ppcshop-seal 2>&1
df -h /opt
systemctl --failed --no-legend
```

Note the state of the KMBHelp site (it must be the same at the end):

```bash
curl -s -o /dev/null -w '%{http_code} KMBHelp\n' https://<kmbhelp-hostname>/
```

| Result differs | Then |
|---|---|
| `apache2` instead of nginx on 80/443 | general procedure, case 2 |
| `sedat` or another proxy on 80/443 | general procedure, case 4 or 5 |
| `server_name www.ppcshop.online` already exists | in step 6, instead of the new site, put the line `include snippets/ppcshop-seal.conf;` into its 443 block (general procedure 6.1 c) |
| `/opt/ppcshop-seal` or `/srv/ppcshop-seal` exists | general procedure 2.6 or 9 (move) |
| ufw inactive or 80/443 not allowed | step 7 |

## 2. Backup

```bash
sudo tar -czf /root/vor-ppcshop-seal-$(date +%F).tar.gz --ignore-failed-read \
    /etc/nginx /etc/ufw /etc/letsencrypt /etc/systemd/system 2>/dev/null
sudo ls -l /root/vor-ppcshop-seal-*.tar.gz
```

## 3. Admin user `ppcshop`

```bash
id ppcshop 2>/dev/null || sudo adduser ppcshop
sudo usermod -aG sudo ppcshop
sudo sshd -T | grep -iE '^(allowusers|allowgroups)'        # empty = no restriction
```

If `allowusers`/`allowgroups` appears there, add `ppcshop` in the relevant file under `/etc/ssh/sshd_config.d/` and run `sudo sshd -t && sudo systemctl reload ssh`.

On **your own machine**, in a second window (keep the first session open):

```bash
ssh-copy-id ppcshop@<kmbhelp-hostname>
ssh ppcshop@<kmbhelp-hostname> sudo -v && echo OK
```

From here on, continue working as `ppcshop`.

## 4. Packages and clone

```bash
sudo apt update
sudo apt install -y --no-upgrade git ca-certificates curl

id seal-sync 2>/dev/null || sudo useradd --system --home-dir /opt/ppcshop-seal --no-create-home \
    --shell /usr/sbin/nologin seal-sync
sudo install -d -o seal-sync -g seal-sync -m 0755 /opt/ppcshop-seal
sudo -u seal-sync git clone https://github.com/WPreier/ppcshop-seal.git /opt/ppcshop-seal
sudo -u seal-sync git -C /opt/ppcshop-seal log --oneline -3
namei -l /opt/ppcshop-seal/README.md                       # every folder with "x" for others
```

If `/opt` lacks the `x` for others (KMBHelp may have set `/opt` more restrictively): `sudo chmod o+x /opt`. `/opt/kmbhelp` itself stays untouched.

## 5. Sync with GitHub (every 15 minutes)

```bash
sudo tee /etc/systemd/system/ppcshop-seal-abgleich.service >/dev/null <<'EOF'
[Unit]
Description=ppcshop-seal: neue Siegel von GitHub holen
Documentation=https://github.com/WPreier/ppcshop-seal/blob/main/docs/installation.md
Wants=network-online.target
After=network-online.target

[Service]
Type=oneshot
User=seal-sync
Group=seal-sync
WorkingDirectory=/opt/ppcshop-seal
ExecStart=/usr/bin/git fetch --quiet origin main
ExecStart=/usr/bin/git merge --ff-only --quiet origin/main
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
ReadWritePaths=/opt/ppcshop-seal
EOF

sudo tee /etc/systemd/system/ppcshop-seal-abgleich.timer >/dev/null <<'EOF'
[Unit]
Description=ppcshop-seal: Abgleich alle 15 Minuten

[Timer]
OnBootSec=2min
OnCalendar=*:0/15
RandomizedDelaySec=60
Persistent=true

[Install]
WantedBy=timers.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now ppcshop-seal-abgleich.timer
sudo systemctl start ppcshop-seal-abgleich.service
systemctl status ppcshop-seal-abgleich.service --no-pager   # "status=0/SUCCESS"
systemctl list-timers ppcshop-seal-abgleich.timer
```

## 6. nginx: separate site for www.ppcshop.online

The KMBHelp site and the default site stay as they are.

```bash
sudo tee /etc/nginx/conf.d/ppcshop-seal-map.conf >/dev/null <<'EOF'
# ppcshop-seal: seals and timestamps never change -> cache for a long time
map $uri $seal_cache {
    ~\.(json|tsr)$   "public, max-age=31536000, immutable";
    default          "no-cache";
}
EOF

sudo tee /etc/nginx/snippets/ppcshop-seal.conf >/dev/null <<'EOF'
# ppcshop-seal: static seals under /seal/ (include in a server block)
location = /seal {
    return 301 /seal/;
}

location ^~ /seal/ {
    alias /opt/ppcshop-seal/;
    index index.html;
    autoindex off;

    location ~ /\. {
        return 404;
    }

    types {
        text/html                     html;
        application/json              json;
        application/timestamp-reply   tsr;
        text/plain                    md txt;
    }
    default_type application/octet-stream;
    charset utf-8;
    charset_types application/json text/plain;

    add_header Cache-Control $seal_cache always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Content-Security-Policy "default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'" always;
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
}
EOF

sudo tee /etc/nginx/sites-available/ppcshop-seal >/dev/null <<'EOF'
server {
    listen 80;
    listen [::]:80;
    server_name www.ppcshop.online;

    location = / { return 302 /seal/; }
    include snippets/ppcshop-seal.conf;

    access_log /var/log/nginx/ppcshop-seal.access.log;
    error_log  /var/log/nginx/ppcshop-seal.error.log;
}
EOF
sudo ln -s /etc/nginx/sites-available/ppcshop-seal /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

Check (still without TLS):

```bash
curl -sI -H 'Host: www.ppcshop.online' http://127.0.0.1/seal/README.md | head -3          # 200
curl -s -o /dev/null -w '%{http_code}\n' -H 'Host: www.ppcshop.online' http://127.0.0.1/seal/.git/config   # 404
curl -s -o /dev/null -w '%{http_code}\n' -H 'Host: www.ppcshop.online' http://127.0.0.1/seal/              # 403 (no index.html yet)
```

If `nginx -t` reports "duplicate listen options" or a duplicate `server_name`, the name already exists in another site (see the table in step 1).

## 7. Firewall (only if step 1 showed it)

```bash
sudo ufw allow 80,443/tcp
sudo ufw status
```

Do not open any further ports. If there is also a provider firewall in front of kmbhelp, check TCP 80 and 443 there.

## 8. Certificate for www.ppcshop.online

Only once step 0 shows that DNS points to kmbhelp. A **separate** certificate; the one from KMBHelp stays untouched:

```bash
sudo certbot --nginx -d www.ppcshop.online --cert-name www.ppcshop.online \
    -m admin@ppc.at --agree-tos --no-eff-email --redirect
sudo certbot certificates
sudo certbot renew --dry-run
```

certbot adds the 443 block and the redirect from HTTP to HTTPS in `/etc/nginx/sites-available/ppcshop-seal`. For HTTP/2 as well: add the line `http2 on;` in the new `listen 443 ssl` block, then `sudo nginx -t && sudo systemctl reload nginx`.

## 9. Acceptance test

From **your own machine**:

```bash
curl -sI http://www.ppcshop.online/seal/ | head -3                                   # 301 to https
curl -sI https://www.ppcshop.online/seal/README.md | head -10                       # 200, Cache-Control, HSTS
curl -s -o /dev/null -w '%{http_code}\n' https://www.ppcshop.online/seal/.git/config  # 404
curl -s -o /dev/null -w '%{http_code} KMBHelp\n' https://<kmbhelp-hostname>/          # as in step 1
```

On kmbhelp:

```bash
systemctl --failed --no-legend                              # as in step 1
sudo -u seal-sync git -C /opt/ppcshop-seal status -sb       # "## main...origin/main"
journalctl -u ppcshop-seal-abgleich.service -n 5 --no-pager
exit                                                        # end the recording from step 1
```

- [ ] Login as `ppcshop` with key, `sudo` works
- [ ] `/opt/ppcshop-seal` belongs to `seal-sync`, sync timer running
- [ ] `https://www.ppcshop.online/seal/README.md` returns 200, `.git` returns 404
- [ ] Certificate for `www.ppcshop.online` valid, `renew --dry-run` ok
- [ ] KMBHelp responds as before

## Undoing it

```bash
sudo systemctl disable --now ppcshop-seal-abgleich.timer
sudo rm -f /etc/systemd/system/ppcshop-seal-abgleich.{service,timer} && sudo systemctl daemon-reload
sudo rm -f /etc/nginx/sites-enabled/ppcshop-seal
sudo rm -f /etc/nginx/snippets/ppcshop-seal.conf /etc/nginx/conf.d/ppcshop-seal-map.conf
sudo nginx -t && sudo systemctl reload nginx
sudo rm -rf /opt/ppcshop-seal && sudo userdel seal-sync
# sudo certbot delete --cert-name www.ppcshop.online
# the user ppcshop stays (also belongs to PPCShop)
```

Further reading: [Restart](neustart.md) · [Troubleshooting](fehlersuche.md)
