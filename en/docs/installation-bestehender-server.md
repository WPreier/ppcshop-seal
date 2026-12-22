# Installation on an existing server

[Deutsch](../../docs/installation-bestehender-server.md) · **English**

This procedure brings the public seals at `https://www.ppcshop.online/seal/` to a server **that is already running something**: a web server with other sites, a configured firewall, existing certificates, users and SSH access. It only adds what the seals need and leaves everything existing in place.

For a freshly installed server, use [Installation from a fresh Debian 13](installation.md) instead. This procedure refers to it for identical steps.

Related documents: [Installation](installation.md) · [Restart](neustart.md) · [Troubleshooting](fehlersuche.md)

## Contents

1. [What this procedure changes and what it does not](#1-what-this-procedure-changes-and-what-it-does-not)
2. [Inventory](#2-inventory)
3. [Choosing the case](#3-choosing-the-case)
4. [Backup before the change](#4-backup-before-the-change)
5. [Admin user, packages, clone and sync](#5-admin-user-packages-clone-and-sync)
6. [Connecting the web server](#6-connecting-the-web-server)
7. [Firewall](#7-firewall)
8. [TLS certificate](#8-tls-certificate)
9. [Moving an older installation from /srv](#9-moving-an-older-installation-from-srv)
10. [Acceptance test](#10-acceptance-test)
11. [Removal](#11-removal)
12. [Overview: what is added](#12-overview-what-is-added)

---

## 1. What this procedure changes and what it does not

**Directories (fixed):**

| What | Where |
|---|---|
| Installation directory | **`/opt/ppcshop-seal`** (clone of the repository); generally `/opt/<name>`, e.g. `/opt/sedat` for the sedat source code |
| Programs | **`/usr/local/bin`** (e.g. `/usr/local/bin/sedat`) |
| Configuration, state, logs | as in the [Installation](installation.md): `/etc`, `/var/lib`, `/var/log` |

**Added:** admin user `ppcshop` (if it does not exist yet), system user `seal-sync`, clone `/opt/ppcshop-seal`, the units `ppcshop-seal-abgleich.{service,timer}`, a configuration snippet for the existing web server (or a separate site) and, if needed, the name `www.ppcshop.online` in the certificate.

**Stays untouched:** hostname, time zone, SSH configuration, package sources, the existing firewall (at most one rule is added), other sites and the default site of the web server, existing certificates for other names.

Sections 3.1 to 3.6 of the [Installation](installation.md) (sudo, updates, hostname, SSH, automatic updates, firewall) are **not** carried out on an existing server. Above all not 3.6: its `/etc/nftables.conf` begins with `flush ruleset` and would delete all existing rules (including those of Docker, fail2ban etc.).

Requirement: Debian 12 "bookworm" or 13 "trixie" with systemd, access with `sudo`. Other systems work analogously; package names and paths may differ.

---

## 2. Inventory

All commands are read-only. It is best to record the output; it helps with removal and troubleshooting:

```bash
script -a ~/bestand-vor-ppcshop-seal-$(date +%F).txt    # start recording, end with "exit"
```

### 2.1 System

```bash
cat /etc/debian_version; . /etc/os-release; echo "$PRETTY_NAME"
uname -m
df -h / /opt 2>/dev/null
timedatectl | grep -E 'zone|synchronized'
systemctl --failed --no-legend
```

Expected: Debian 12 or 13, at least approx. 200 MB free for the clone (variant C approx. 3 GB for building sedat), clock synchronized. If a service is already "failed", note that **beforehand** so that it is not blamed on the seal installation later.

### 2.2 Who holds ports 80 and 443?

```bash
sudo ss -tlnp | grep -E ':(80|443|8080|9080)\b'
```

| Output shows | Case |
|---|---|
| `nginx` on 80/443 | [Case 1](#61-case-1-nginx-is-already-running) |
| `apache2` on 80/443 | [Case 2](#62-case-2-apache-is-already-running) |
| nothing on 80/443 | [Case 3](#63-case-3-ports-80443-free) |
| `sedat` on 80/443 | [Case 4](#64-case-4-sedat-is-already-running-in-front) |
| something else (`docker-proxy`, `caddy`, `traefik`, `haproxy`, …) | [Case 5](#65-case-5-another-proxy-in-front) |

If port 9080 is already in use, choose another free port on 127.0.0.1 for the seal backend in cases 4 and 5 (e.g. 9081) and replace it consistently everywhere.

### 2.3 Is there already a site for www.ppcshop.online?

```bash
# nginx
sudo nginx -T 2>/dev/null | grep -nE '^# configuration file|server_name|listen' | grep -B2 -A2 'ppcshop.online'
# Apache
sudo apache2ctl -S 2>/dev/null | grep -i ppcshop
```

Note the **file** and whether there is a block for port **443**. This determines whether section 6 inserts a snippet into an existing site or creates a new site.

Also check that `/seal/` is not already used for something else there:

```bash
sudo nginx -T 2>/dev/null | grep -n 'seal'          # or
sudo grep -rn 'seal' /etc/apache2/sites-enabled/ /etc/apache2/conf-enabled/
```

### 2.4 Firewall

```bash
sudo nft list ruleset 2>/dev/null | head -50
sudo iptables -S 2>/dev/null | head -30
sudo ufw status verbose 2>/dev/null
systemctl is-active nftables ufw firewalld docker fail2ban 2>/dev/null
```

### 2.5 Certificates

```bash
sudo certbot certificates 2>/dev/null
echo | openssl s_client -connect www.ppcshop.online:443 -servername www.ppcshop.online 2>/dev/null \
  | openssl x509 -noout -subject -ext subjectAltName -dates 2>/dev/null
```

### 2.6 Leftovers of an earlier installation

```bash
id seal-sync 2>/dev/null
ls -ld /opt/ppcshop-seal /srv/ppcshop-seal 2>/dev/null
systemctl list-unit-files 'ppcshop-seal*' --no-legend
```

If `/srv/ppcshop-seal` exists (installation according to documentation versions 0.2.0 to 0.3.1), first do [section 9](#9-moving-an-older-installation-from-srv) and then, from [section 6](#6-connecting-the-web-server) on, only check. If `/opt/ppcshop-seal` already exists and is not a clone of this repository, **stop** and find out who owns the folder.

### 2.7 Other sites: record the state beforehand

Note the status code of every other site on the server so that you can compare after the change:

```bash
for u in https://www.ppcshop.online/ https://<other-site>/; do
  printf '%s %s\n' "$(curl -s -o /dev/null -w '%{http_code}' "$u")" "$u"
done
```

---

## 3. Choosing the case

| Case | Situation | What happens |
|---|---|---|
| **1** | nginx holds 80/443 | include the snippet `snippets/ppcshop-seal.conf` in the existing site, or add a new site next to the others |
| **2** | Apache holds 80/443 | include the snippet `ppcshop-seal.conf` in the existing VirtualHost, or add a new VirtualHost |
| **3** | 80/443 free | variant A, B or C from the [Installation](installation.md) from section 4 on, without sections 3.1 to 3.6 |
| **4** | sedat in front | seal backend on 127.0.0.1:9080 and a route `/seal/` in sedat |
| **5** | another proxy in front | seal backend on 127.0.0.1:9080 without PROXY protocol, route `/seal/` there in the proxy |

---

## 4. Backup before the change

```bash
sudo tar -czf /root/vor-ppcshop-seal-$(date +%F).tar.gz \
    --ignore-failed-read \
    /etc/nginx /etc/apache2 /etc/sedat /etc/nftables.conf /etc/ufw /etc/letsencrypt \
    /etc/systemd/system 2>/dev/null
sudo ls -l /root/vor-ppcshop-seal-*.tar.gz
```

Restoring individual files: `sudo tar -xzf /root/vor-ppcshop-seal-<date>.tar.gz -C / etc/nginx/sites-available/<file>`.

---

## 5. Admin user, packages, clone and sync

### 5.1 Admin user `ppcshop`

On all servers the admin user is called **`ppcshop`**; PPCShop itself will later use the same user. It is a human account with `sudo` and an SSH key, not to be confused with the system user `seal-sync`, which only owns the clone.

```bash
id ppcshop 2>/dev/null || sudo adduser ppcshop
sudo usermod -aG sudo ppcshop
id ppcshop                                  # must include the group "sudo"
```

From your own machine, deposit the SSH key and check in a **second** session:

```bash
ssh-copy-id ppcshop@<server>
ssh ppcshop@<server> sudo -v
```

If the existing SSH configuration only allows certain users (`AllowUsers`/`AllowGroups`), add `ppcshop` there; otherwise `/etc/ssh` stays untouched:

```bash
sudo sshd -T | grep -iE '^(allowusers|allowgroups|passwordauthentication|permitrootlogin)'
```

From here on, all steps as `ppcshop` with `sudo`.

### 5.2 Packages

Only install what is missing; no `full-upgrade` as part of this installation:

```bash
sudo apt update
sudo apt install -y --no-upgrade git ca-certificates curl
```

### 5.3 Clone to /opt/ppcshop-seal

As in [Installation 3.7](installation.md#37-fetching-the-seal-repository):

```bash
id seal-sync 2>/dev/null || sudo useradd --system --home-dir /opt/ppcshop-seal --no-create-home \
    --shell /usr/sbin/nologin seal-sync
sudo install -d -o seal-sync -g seal-sync -m 0755 /opt/ppcshop-seal
sudo -u seal-sync git clone https://github.com/WPreier/ppcshop-seal.git /opt/ppcshop-seal
sudo -u seal-sync git -C /opt/ppcshop-seal log --oneline -3
namei -l /opt/ppcshop-seal/README.md        # every folder with "x" for others
```

If `/opt` was created with `0700` or `0750` on the server, the web server cannot look inside (403). Then run `sudo chmod o+x /opt`.

### 5.4 Sync timer

Create and start the two units exactly as in [Installation 3.8](installation.md#38-sync-with-github-systemd-timer) (they already use `/opt/ppcshop-seal`). Check:

```bash
systemctl status ppcshop-seal-abgleich.service --no-pager
systemctl list-timers ppcshop-seal-abgleich.timer
```

---

## 6. Connecting the web server

Only the section for the case from [section 3](#3-choosing-the-case).

### 6.1 Case 1: nginx is already running

**a) Cache rule** (belongs in the `http` context; Debian includes `conf.d/*.conf` there, check with `grep -n conf.d /etc/nginx/nginx.conf`):

```bash
sudo tee /etc/nginx/conf.d/ppcshop-seal-map.conf >/dev/null <<'EOF'
# ppcshop-seal: seals and timestamps never change -> cache for a long time
map $uri $seal_cache {
    ~\.(json|tsr)$   "public, max-age=31536000, immutable";
    default          "no-cache";
}
EOF
```

**b) Snippet for the site:**

```bash
sudo tee /etc/nginx/snippets/ppcshop-seal.conf >/dev/null <<'EOF'
# ppcshop-seal: static seals under /seal/ (include in a server block)
location = /seal {
    return 301 /seal/;
}

# ^~: existing regex locations of the site (e.g. for *.json or PHP) do not apply here
location ^~ /seal/ {
    alias /opt/ppcshop-seal/;
    index index.html;
    autoindex off;

    # never deliver hidden files (.git, .gitattributes, ...)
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
    # if the server block sets HSTS, repeat it here (add_header is not inherited otherwise):
    # add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
}
EOF
```

**c) Including it**, depending on the result of [2.3](#23-is-there-already-a-site-for-wwwppcshoponline):

* **Site for `www.ppcshop.online` exists:** add one line in its `server` block with `listen 443 ssl` (and also in the block for port 80 if that does more than redirect to HTTPS):
  ```nginx
      include snippets/ppcshop-seal.conf;
  ```
  Do **not** adopt a redirect `location = /` to `/seal/` as in the installation: the home page belongs to the existing site.
* **No site for the name:** create a separate site, the others stay untouched (do **not** remove the default site):
  ```bash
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
  ```
  TLS afterwards according to [section 8](#8-tls-certificate).

**d) Check and load** (reload, not restart: existing connections stay up, a faulty configuration is rejected):

```bash
sudo nginx -t && sudo systemctl reload nginx
curl -sI --resolve www.ppcshop.online:443:127.0.0.1 https://www.ppcshop.online/seal/README.md | head -5
curl -s -o /dev/null -w '%{http_code}\n' --resolve www.ppcshop.online:443:127.0.0.1 \
    https://www.ppcshop.online/seal/.git/config        # 404
```

Without TLS (new site, no certificate yet): `curl -sI -H 'Host: www.ppcshop.online' http://127.0.0.1/seal/README.md`.

### 6.2 Case 2: Apache is already running

**a) Modules** (only load what is missing; `a2enmod` then needs a restart, which drops connections, so schedule it for a quiet time):

```bash
sudo apache2ctl -M 2>/dev/null | grep -E 'headers|alias'
sudo a2enmod headers alias        # only if something was missing above
```

**b) Snippet for the VirtualHost** (is placed in `conf-available` but is **not** enabled globally with `a2enconf`; instead it is included specifically in the VirtualHost):

```bash
sudo tee /etc/apache2/conf-available/ppcshop-seal.conf >/dev/null <<'EOF'
# ppcshop-seal: static seals under /seal/ (via Include in a VirtualHost, not a2enconf)
RedirectMatch 301 ^/seal$ /seal/
# never deliver hidden files (.git, .gitattributes, ...)
RedirectMatch 404 "^/seal/(.*/)?\."

Alias /seal/ /opt/ppcshop-seal/
<Directory /opt/ppcshop-seal>
    Options -Indexes -FollowSymLinks
    AllowOverride None
    Require all granted
    DirectoryIndex index.html

    AddType application/json .json
    AddType application/timestamp-reply .tsr
    AddType text/plain .md
    AddDefaultCharset utf-8

    Header always set X-Content-Type-Options "nosniff"
    Header always set Referrer-Policy "strict-origin-when-cross-origin"
    Header always set Content-Security-Policy "default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    Header set Cache-Control "no-cache"
    <FilesMatch "\.(json|tsr)$">
        # seals and timestamps never change
        Header set Cache-Control "public, max-age=31536000, immutable"
    </FilesMatch>
</Directory>
EOF
```

**c) Including it**, depending on the result of [2.3](#23-is-there-already-a-site-for-wwwppcshoponline):

* **VirtualHost for `www.ppcshop.online` exists:** add in `<VirtualHost *:443>` (and in the `*:80` block if that does more than redirect):
  ```apache
      Include /etc/apache2/conf-available/ppcshop-seal.conf
  ```
  If the VirtualHost rewrites to a front controller (e.g. `RewriteRule ^ /index.php`), that also catches `/seal/`. In that case insert **before** the existing `RewriteRule` lines:
  ```apache
      RewriteRule ^/seal(/|$) - [L]
  ```
  A `.htaccess` in the `DocumentRoot` does not interfere: `/opt/ppcshop-seal` is outside it.
* **No VirtualHost for the name:** create a separate one, the others stay untouched (do **not** disable `000-default`):
  ```bash
  sudo tee /etc/apache2/sites-available/ppcshop-seal.conf >/dev/null <<'EOF'
  <VirtualHost *:80>
      ServerName www.ppcshop.online
      DocumentRoot /var/www/html
      RedirectMatch 302 ^/$ /seal/
      Include /etc/apache2/conf-available/ppcshop-seal.conf
      ErrorLog  ${APACHE_LOG_DIR}/ppcshop-seal.error.log
      CustomLog ${APACHE_LOG_DIR}/ppcshop-seal.access.log combined
  </VirtualHost>
  EOF
  sudo a2ensite ppcshop-seal
  ```
  TLS afterwards according to [section 8](#8-tls-certificate).

**d) Check and load:**

```bash
sudo apachectl configtest && sudo systemctl reload apache2     # after a2enmod: restart instead of reload
curl -sI --resolve www.ppcshop.online:443:127.0.0.1 https://www.ppcshop.online/seal/README.md | head -5
curl -s -o /dev/null -w '%{http_code}\n' --resolve www.ppcshop.online:443:127.0.0.1 \
    https://www.ppcshop.online/seal/.git/config        # 404
```

### 6.3 Case 3: ports 80/443 free

If no web server is running, the [Installation](installation.md) applies from section 4 on with a chosen variant (A nginx, B Apache, C sedat). Differences on an existing server:

* Skip sections 3.1 to 3.6 (see [section 1](#1-what-this-procedure-changes-and-what-it-does-not)); firewall according to [section 7](#7-firewall).
* Variant C: building sedat needs space and memory (2 GB RAM or swap, approx. 3 GB disk). Source code to `/opt/sedat`, program to `/usr/local/bin/sedat`, as described there.

### 6.4 Case 4: sedat is already running in front

1. **Backend:** if sedat already forwards `www.ppcshop.online` to an nginx or Apache on 127.0.0.1, include the snippet from [6.1](#61-case-1-nginx-is-already-running) or [6.2](#62-case-2-apache-is-already-running) in that backend block (it already has `proxy_protocol` or `RemoteIPProxyProtocol On`). Otherwise create a separate backend as in [Installation 6.1a/6.1b](installation.md#61a-backend-nginx-recommended) on `127.0.0.1:9080`, removing the default site only if it does not deliver anything else.
2. **Route in `/etc/sedat/sedat.toml`:** in the existing `[[routes.hosts]]` entry for `www.ppcshop.online`, add a path **before** the entry `prefix = "/"` (if there is no host entry yet, create it as in [Installation 6.5](installation.md#65-configuration-etcsedatsedattoml)):
   ```toml
   [[routes.hosts.paths]]
   prefix = "/seal"
   upstream = "http://127.0.0.1:9080"
   upstream_allowlist = ["127.0.0.1"]
   ```
   If it comes before `/`, it takes effect regardless of whether sedat uses the first or the longest matching prefix (details: sedat `docs/CONFIG.md`). If the name is not yet in `[acme] domains`, add it there (this needs a restart, see [Restart](neustart.md#2-reload-or-restart)).
3. **Check and load:**
   ```bash
   sudo cp -a /etc/sedat/sedat.toml /etc/sedat/sedat.toml.bak.$(date +%F)
   sudo /usr/local/bin/sedat --config /etc/sedat/sedat.toml --validate \
     && echo reload | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
   echo upstreams | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
   curl -sI https://www.ppcshop.online/seal/README.md | head -5
   ```

### 6.5 Case 5: another proxy in front

Create a backend as in [Installation 6.1a](installation.md#61a-backend-nginx-recommended), but **without** the PROXY protocol (most proxies do not send it):

* `listen 127.0.0.1:9080;` instead of `listen 127.0.0.1:9080 proxy_protocol;`
* omit the lines `set_real_ip_from` and `real_ip_header proxy_protocol;` (or switch to `X-Forwarded-For` if the proxy sets it)
* set the security headers from [6.1](#61-case-1-nginx-is-already-running) in the backend if the proxy does not set them

Then, in the proxy, route the path `/seal` for `www.ppcshop.online` to `http://127.0.0.1:9080` (without rewriting the path). If the proxy runs in Docker, the host's `127.0.0.1` cannot be reached from the container: in that case let the backend listen on the address of the Docker bridge (usually `172.17.0.1`) and keep the firewall so that the port cannot be reached from outside.

---

## 7. Firewall

If the server already delivers sites via 80/443, there is **nothing** to do. Otherwise only add the missing rule, never replace the whole ruleset:

| Firewall | Add |
|---|---|
| nftables (own `/etc/nftables.conf`) | add the line `tcp dport { 80, 443 } accept` in the `input` chain, then `sudo nft -c -f /etc/nftables.conf && sudo systemctl reload nftables` |
| ufw | `sudo ufw allow 80,443/tcp` |
| firewalld | `sudo firewall-cmd --permanent --add-service=http --add-service=https && sudo firewall-cmd --reload` |
| Cloud security group | open TCP 80 and 443 there |

Backend ports (9080) stay on 127.0.0.1 only and are **not** opened.

---

## 8. TLS certificate

If [2.5](#25-certificates) shows that `www.ppcshop.online` is already in the certificate, there is nothing to do.

Otherwise with certbot (cases 1, 2 and case 3 with A/B). First check whether the name belongs in an existing certificate or gets its own:

```bash
sudo certbot certificates
# separate certificate (recommended, does not touch the others):
sudo certbot --nginx  -d www.ppcshop.online -m admin@ppc.at --agree-tos --no-eff-email --redirect
sudo certbot --apache -d www.ppcshop.online -m admin@ppc.at --agree-tos --no-eff-email --redirect
sudo certbot renew --dry-run
```

Run only one of the two `certbot` commands. Where `--redirect` would rewrite an existing site that already redirects to HTTPS, omit the option. In case 4, sedat obtains the certificate itself ([Installation 6.7](installation.md#67-obtaining-the-certificate-acme-dns-01)).

HTTP/2 and HSTS as in [Installation 4.4](installation.md#44-http2-and-hsts-after-tls-works) or [5.4](installation.md#54-http2-and-hsts-after-tls-works), if the site does not have them yet. On **Debian 12** (nginx 1.22), `http2 on;` does not exist yet: write `listen 443 ssl http2;` there.

---

## 9. Moving an older installation from /srv

Up to documentation version 0.3.1 the clone was under `/srv/ppcshop-seal`. Moving to `/opt/ppcshop-seal`:

```bash
sudo systemctl stop ppcshop-seal-abgleich.timer
sudo mv /srv/ppcshop-seal /opt/ppcshop-seal
sudo usermod -d /opt/ppcshop-seal seal-sync
# switch the paths in the sync unit and web server configuration
sudo grep -rl '/srv/ppcshop-seal' /etc/systemd/system /etc/nginx /etc/apache2 2>/dev/null \
  | xargs -r sudo sed -i 's#/srv/ppcshop-seal#/opt/ppcshop-seal#g'
sudo grep -rn '/srv/ppcshop-seal' /etc 2>/dev/null          # should be empty
sudo systemctl daemon-reload
sudo nginx -t && sudo systemctl reload nginx                     # or
# sudo apachectl configtest && sudo systemctl reload apache2
sudo systemctl start ppcshop-seal-abgleich.service
sudo systemctl start ppcshop-seal-abgleich.timer
curl -sI https://www.ppcshop.online/seal/README.md | head -1
```

Between `mv` and the reload of the web server, `/seal/` briefly returns 404; if in doubt, schedule it for a quiet time. To go back: the same steps with the paths swapped.

---

## 10. Acceptance test

1. Checks from [Installation 7](installation.md#7-acceptance-test) from another machine and on the server.
2. Other sites: run the loop from [2.7](#27-other-sites-record-the-state-beforehand) again; the status codes must be the same as before.
3. No new failed services: compare `systemctl --failed` with [2.1](#21-system).
4. First sync has run: `journalctl -u ppcshop-seal-abgleich.service -n 5 --no-pager`.

Checklist in addition to Installation 7:

- [ ] Login as `ppcshop` with SSH key, `sudo` works
- [ ] Clone under `/opt/ppcshop-seal`, owner `seal-sync`
- [ ] Programs (if variant C) under `/usr/local/bin`
- [ ] other sites reachable and unchanged
- [ ] Firewall only added to, not replaced
- [ ] Backup `/root/vor-ppcshop-seal-<date>.tar.gz` exists

---

## 11. Removal

Removes only what this procedure created:

```bash
sudo systemctl disable --now ppcshop-seal-abgleich.timer
sudo rm -f /etc/systemd/system/ppcshop-seal-abgleich.{service,timer}
sudo systemctl daemon-reload

# nginx: remove the include line from the site or disable the separate site
sudo rm -f /etc/nginx/sites-enabled/ppcshop-seal
sudo rm -f /etc/nginx/snippets/ppcshop-seal.conf /etc/nginx/conf.d/ppcshop-seal-map.conf
sudo nginx -t && sudo systemctl reload nginx

# Apache: remove the Include line from the VirtualHost or disable the separate one
# sudo a2dissite ppcshop-seal
# sudo rm -f /etc/apache2/conf-available/ppcshop-seal.conf
# sudo apachectl configtest && sudo systemctl reload apache2

# sedat (case 4): remove the path /seal from sedat.toml, validate, reload

sudo rm -rf /opt/ppcshop-seal
sudo userdel seal-sync
# do NOT delete the admin user ppcshop: it also belongs to PPCShop
# only delete the certificate if it was created specifically for this:
# sudo certbot delete --cert-name www.ppcshop.online
```

Before deleting the `include`/`Include` files, first remove the lines from the sites; otherwise `nginx -t` or `configtest` rejects the configuration.

---

## 12. Overview: what is added

| Path | Purpose | Case |
|---|---|---|
| `/opt/ppcshop-seal/` | clone of the repository (owner `seal-sync`) | all |
| `/etc/systemd/system/ppcshop-seal-abgleich.{service,timer}` | sync with GitHub every 15 min | all |
| `/etc/nginx/conf.d/ppcshop-seal-map.conf` | cache rule (`map`) | 1, 4/5 with nginx |
| `/etc/nginx/snippets/ppcshop-seal.conf` | locations `/seal`, `/seal/` | 1, 4 with nginx |
| `/etc/nginx/sites-available/ppcshop-seal` | separate site, only if there was none for the name | 1, 3, 4, 5 |
| `/etc/apache2/conf-available/ppcshop-seal.conf` | alias and permissions for `/seal/` (via `Include`) | 2, 4 with Apache |
| `/etc/apache2/sites-available/ppcshop-seal.conf` | separate VirtualHost, only if there was none for the name | 2, 3 |
| `/etc/sedat/sedat.toml` | additional path `/seal` | 4 |
| `/opt/sedat/`, `/usr/local/bin/sedat` | source code and program, only if sedat is newly added | 3 (C) |
| User `ppcshop` | admin user with `sudo` (also for PPCShop), only if it did not exist yet | all |
| `/root/vor-ppcshop-seal-<date>.tar.gz` | backup before the change | all |
