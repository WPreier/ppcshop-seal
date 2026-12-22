# Troubleshooting

[Deutsch](../../docs/fehlersuche.md) · **English**

Systematic troubleshooting for the seal web server from the [Installation](installation.md) (variants A nginx, B Apache, C sedat). Approach: from the outside in, layer by layer. For an orderly restart: [Restart](neustart.md).

## Contents

1. [Quick check (2 minutes)](#1-quick-check-2-minutes)
2. [DNS](#2-dns)
3. [Network and firewall](#3-network-and-firewall)
4. [Service not running](#4-service-not-running)
5. [TLS and certificate](#5-tls-and-certificate)
6. [Sync with GitHub](#6-sync-with-github)
7. [HTTP error codes](#7-http-error-codes)
8. [Variant C: sedat](#8-variant-c-sedat)
9. [System: disk, memory, clock](#9-system-disk-memory-clock)
10. [Where are the logs?](#10-where-are-the-logs)
11. [Collecting information for an error report](#11-collecting-information-for-an-error-report)

---

## 1. Quick check (2 minutes)

From outside (your own machine):

```bash
dig +short A www.ppcshop.online
curl -sv https://www.ppcshop.online/seal/README.md -o /dev/null 2>&1 | grep -E '^(\*|<) ' | head -20
```

On the server:

```bash
systemctl --failed
sudo ss -tlnp | grep -E ':(80|443|9080|8080)\b'
systemctl status nginx apache2 sedat --no-pager 2>/dev/null | grep -E '●|Active:'
journalctl -p err -b --no-pager | tail -30
df -h / /var ; free -m
timedatectl | grep synchronized
```

| Result | Continue with |
|---|---|
| `dig` returns nothing or the wrong IP | [2. DNS](#2-dns) |
| `curl` hangs / "Connection timed out" | [3. Network and firewall](#3-network-and-firewall) |
| "Connection refused" | [4. Service not running](#4-service-not-running) |
| Certificate error | [5. TLS](#5-tls-and-certificate) |
| There is a response, but 403/404/502/… | [7. HTTP error codes](#7-http-error-codes) |
| Page is there, but new seals are missing | [6. Sync](#6-sync-with-github) |

---

## 2. DNS

```bash
dig +short A    www.ppcshop.online @1.1.1.1
dig +short AAAA www.ppcshop.online @1.1.1.1
curl -s -4 https://ifconfig.co ; curl -s -6 https://ifconfig.co     # on the server: its own public IP
```

* Wrong IP: correct the record at the DNS provider, wait for the TTL.
* `AAAA` points to an address the server does not have: IPv6 clients get nowhere, IPv4 works. Delete `AAAA` or set up IPv6 on the server. certbot (HTTP-01) also prefers IPv6 and then fails.

---

## 3. Network and firewall

```bash
sudo nft list ruleset
sudo ss -tlnp
```

| Symptom | Cause / remedy |
|---|---|
| Timeout from outside, `curl http://127.0.0.1` works locally | port 80/443 missing in `/etc/nftables.conf` or blocked by the provider's cloud firewall. Add the rules, `sudo nft -c -f /etc/nftables.conf && sudo systemctl reload nftables` |
| SSH blocked after a firewall change | log in via the provider's console, `sudo nft flush ruleset` (opens everything until the next load), correct the rules |
| SSH rejected at times | the rate limit `limit rate 15/minute` takes effect (many connections, scripts, scanners). Wait a moment or raise the value |
| `nftables.service` failed | syntax error: `sudo nft -c -f /etc/nftables.conf` shows the line |

Test from outside whether the port is open:

```bash
nc -vz www.ppcshop.online 443
```

---

## 4. Service not running

```bash
systemctl status <service> --no-pager -l
journalctl -u <service> -b --no-pager | tail -50
```

### nginx

```bash
sudo nginx -t
```

| Message | Cause / remedy |
|---|---|
| `bind() to 0.0.0.0:80 failed (98: Address already in use)` | another service on port 80 (Apache, sedat, old nginx instance). `sudo ss -tlnp 'sport = :80'` shows which one. Only one variant per server |
| `duplicate default server` / `conflicting server name` | `/etc/nginx/sites-enabled/default` still there or site linked twice: `ls -l /etc/nginx/sites-enabled/` |
| `cannot load certificate "/etc/letsencrypt/live/…"` | certificate missing/expired/deleted: `sudo certbot certificates`, if necessary `sudo certbot --nginx -d www.ppcshop.online` |
| `unknown directive "http2"` | very old nginx version; Debian 13 has a suitable one. Otherwise write `listen 443 ssl http2;` |
| `"map" directive is not allowed here` | `map` is inside `server {}`; it must be outside (at the top of the file) |

### Apache

```bash
sudo apachectl configtest
sudo apachectl -S          # which VirtualHosts on which port
sudo apachectl -M | grep -E 'headers|alias|remoteip|http2|ssl'
```

| Message | Cause / remedy |
|---|---|
| `Invalid command 'Header'` | `sudo a2enmod headers && sudo systemctl restart apache2` |
| `Invalid command 'RemoteIPProxyProtocol'` | `sudo a2enmod remoteip` (variant C) |
| `(98)Address already in use: AH00072: make_sock could not bind to address [::]:80` | another service on port 80; in variant C check `ports.conf` (only `Listen 127.0.0.1:9080`) |
| `AH00558: Could not reliably determine the server's fully qualified domain name` | only a warning. Remedy: `echo 'ServerName localhost' \| sudo tee /etc/apache2/conf-available/servername.conf && sudo a2enconf servername` |
| `The mpm module (prefork.c) is not supported by mod_http2` | `sudo a2dismod mpm_prefork && sudo a2enmod mpm_event && sudo systemctl restart apache2` (only without mod_php) |

### General

* Service does not start after a reboot: `systemctl is-enabled <service>`; if `disabled`: `sudo systemctl enable <service>`.
* Service keeps restarting: `systemctl show <service> -p NRestarts`, the cause is in the journal before that.

---

## 5. TLS and certificate

```bash
echo | openssl s_client -connect www.ppcshop.online:443 -servername www.ppcshop.online 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName
```

| Symptom | Cause / remedy |
|---|---|
| `certificate has expired` | renewal did not run. A/B: `sudo certbot renew` and `journalctl -u certbot`; C: [8. sedat, ACME](#acme) |
| Name does not match (`subjectAltName` without `www.ppcshop.online`) | wrong certificate or wrong VirtualHost/`server_name`. nginx: `sudo nginx -T \| grep -n server_name`; Apache: `sudo apachectl -S` |
| Issuer contains "STAGING" | variant C still on `directory = "staging"`: set it to `production`, `systemctl restart sedat`, set the TXT again |
| `unable to get local issuer certificate` | incomplete chain. A/B: use `fullchain.pem` instead of `cert.pem` (certbot does this correctly unless changed by hand) |

### certbot (variants A, B)

```bash
sudo certbot certificates
sudo certbot renew --dry-run
systemctl list-timers certbot.timer
journalctl -u certbot -n 50 --no-pager
sudo tail -50 /var/log/letsencrypt/letsencrypt.log
```

| Error | Cause / remedy |
|---|---|
| `Timeout during connect (likely firewall problem)` | port 80 closed from outside (firewall, cloud) |
| `Invalid response from http://…/.well-known/acme-challenge/…: 404` | Apache: the block for hidden files must not cover `/.well-known/` (`RedirectMatch 404 "/\.(?!well-known/)"`); the wrong site responds (`apachectl -S`); `AAAA` points elsewhere |
| `too many certificates already issued` | Let's Encrypt rate limit. Wait (up to 7 days); use `--staging` for practice |
| Renewal ok, browser shows old certificate | web server not reloaded. certbot reloads nginx/Apache itself; otherwise `sudo systemctl reload nginx` or `apache2` |

---

## 6. Sync with GitHub

```bash
systemctl status ppcshop-seal-abgleich.service --no-pager
journalctl -u ppcshop-seal-abgleich.service -n 50 --no-pager
systemctl list-timers ppcshop-seal-abgleich.timer
sudo -u seal-sync git -C /opt/ppcshop-seal status -sb
sudo -u seal-sync git -C /opt/ppcshop-seal log --oneline -3
sudo -u seal-sync git -C /opt/ppcshop-seal ls-remote origin main
```

| Message | Cause / remedy |
|---|---|
| `Could not resolve host: github.com` | the server's DNS: `resolvectl status` or `/etc/resolv.conf` |
| `Failed to connect to github.com port 443` | outgoing traffic blocked (provider firewall, proxy). The `output` chain in `/etc/nftables.conf` lets everything through |
| `fatal: Not possible to fast-forward, aborting.` | **The history on GitHub was rewritten** or something was committed locally. This must not happen with this repository (the seals form a public chain). Do **not** simply reset: first find out what happened (`git log --oneline main..origin/main` and `origin/main..main`), document the incident, run the verification with `ppc-verify`. Only then clone again if necessary |
| `error: Your local changes … would be overwritten` | someone changed files in the clone. Look at `sudo -u seal-sync git -C /opt/ppcshop-seal status` and `diff`, clarify the cause, then `sudo -u seal-sync git -C /opt/ppcshop-seal checkout -- .` |
| `detected dubious ownership in repository` | clone does not belong to `seal-sync`: `sudo chown -R seal-sync:seal-sync /opt/ppcshop-seal` |
| `Read-only file system` | `ReadWritePaths` in the unit does not match the path |
| Run ok, but no new seal | Is it on GitHub? Compare `ls-remote` with `log -1 origin/main`. If there is nothing on GitHub either: problem with the daily run on the app VM (`journalctl -u ppc-siegel`, PPCShop `docs/betrieb-siegel.md`) |

Page shows an old state although the clone is up to date: browser cache (`index.html` is delivered with `no-cache`, so reload with Ctrl+F5) or an upstream cache/CDN.

---

## 7. HTTP error codes

First determine **who** is responding:

```bash
curl -sI https://www.ppcshop.online/seal/ | grep -iE '^(HTTP|server|x-request-id)'
```

`server: nginx` or `server: Apache` → web server; a header `x-request-id` → passed through sedat (variant C).

| Code | Typical cause | Remedy |
|---|---|---|
| **301/302 in a loop** | duplicate redirect HTTP→HTTPS (e.g. by hand and by certbot) | reduce the configuration to one redirect |
| **403** on `/seal/` | no `index.html` (stage 0, before the first seal) | expected; otherwise check permissions (below) |
| **403** on files | permissions: `namei -l /opt/ppcshop-seal/README.md` (every folder needs `x` for others); Apache: `<Directory>` block with `Require all granted` missing | `sudo chmod 0755 /opt /opt/ppcshop-seal` |
| **404** | wrong path (in nginx, `alias` needs the trailing `/` on **both** sides); file not synced yet; Host header matches no `server_name`/`ServerName` and the request ends up elsewhere | `ls /opt/ppcshop-seal/…`; nginx: `sudo nginx -T \| grep -A3 'location /seal/'` |
| **404** on `.git/…` | intended | – |
| **400** "broken header" / "bad request" | PROXY protocol does not match (variant C) | [8. sedat](#proxy-protocol) |
| **421** | Host/SNI matches no sedat route | check `host` in `[[routes.hosts]]` |
| **429** | rate limiting by sedat | [8. sedat, bans](#bans-and-429) |
| **502** | backend not reachable (variant C) | `sudo ss -tlnp \| grep 9080`, start the backend |
| **504** | backend responds too slowly | backend log, `request_timeout_secs` |
| Page without formatting | Content Security Policy blocks something | the browser console (F12) shows which rule; loosen the CSP selectively |
| JSON is downloaded instead of displayed / wrong type | `types` block (nginx) or `AddType` (Apache) missing | `curl -sI …/seal-000001.json \| grep -i content-type` |

Helpful: follow the site's logs live while repeating the request:

```bash
sudo tail -f /var/log/nginx/ppcshop-seal.{access,error}.log
sudo tail -f /var/log/apache2/ppcshop-seal.{access,error}.log
```

---

## 8. Variant C: sedat

First steps:

```bash
systemctl status sedat --no-pager -l
journalctl -u sedat -b --no-pager | tail -80
sudo /usr/local/bin/sedat --config /etc/sedat/sedat.toml --validate
echo status   | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo selftest | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
```

`selftest` checks configuration, PROXY, limits, TLS paths, allowlists, Landlock/seccomp and whether the upstream is reachable, and reports PASS/FAIL per item. Machine-readable: `echo 'selftest json' | …`.

If an admin token is set, authenticate first:

```bash
printf 'AUTH %s\nselftest\n' "$(sudo cat /var/lib/sedat/admin.token)" | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
```

### Start and service

| Symptom | Cause / remedy |
|---|---|
| `systemctl start sedat` hangs and aborts after a while | the unit is `Type=notify`; sedat from 0.2.3 on reports `READY=1`. Older version → update. Otherwise read the journal: usually an error before it reports ready (configuration, bind) |
| `Address already in use` on 80/443 | nginx/Apache still listen publicly. Variant C: backend only on `127.0.0.1:9080` (`sites-enabled/default` deleted for nginx? `ports.conf` for Apache?) |
| `Permission denied` on bind | unit without `AmbientCapabilities=CAP_NET_BIND_SERVICE` or modified. Compare with `deploy/sedat.service` from the sedat repository |
| Admin socket missing / `Connection refused` on the socket | path in `admin_socket` ≠ path used; `/run/sedat` only exists while the service is running (`RuntimeDirectory=sedat`). The socket is subject to Landlock: place it under `state_dir` or `/run/sedat` (from 0.2.3 on) |
| `ERR not_ready` for `ready` | configuration was changed by reload but needs a restart (`restart_required=…` in `status`): `sudo systemctl restart sedat` |
| Errors about Landlock/seccomp | kernel without Landlock → `auto` falls back. Only to narrow it down, briefly set `landlock = "off"` / `seccomp = "off"`, restart, then back to `auto` |
| Service is killed by the system (`oom-kill`) | `MemoryMax=512M` in the unit too small for `max_connections`. Formulas in sedat `docs/OPERATIONS.md` ("Sizing"); unit override with `sudo systemctl edit sedat` |

### Building

| Symptom | Remedy |
|---|---|
| `cargo build` aborts with "killed" / `signal: 9` | not enough RAM. Create swap: `sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile`, then `cargo build --release -j1` |
| Error while building `aws-lc-sys` | `cmake` or compiler missing: `sudo apt install build-essential cmake pkg-config` |
| `requires rustc 1.xx or newer` | `rustup update stable` |
| `cargo: command not found` | `source "$HOME/.cargo/env"` (or log in again) |

### PROXY Protocol

With `outbound = "v2"`, sedat prepends a PROXY header for the backend. Both sides must match:

| Symptom | Cause | Remedy |
|---|---|---|
| nginx error log: `broken header: "…"`; Apache drops the connection without a response (`curl: (52) Empty reply from server`) | backend expects PROXY but gets none (e.g. direct test with `curl` without `--haproxy-protocol`) | test through sedat (`http://127.0.0.1:8080` with Host header) or `curl --haproxy-protocol …` |
| Response 400 from the backend, binary characters at the start of the request in the log | sedat sends PROXY, backend does not expect it (`proxy_protocol` at `listen` or `RemoteIPProxyProtocol On` missing) | add it in the backend **or** set `outbound = "off"` in sedat and restart |
| The backend log shows `127.0.0.1` as the client everywhere | `real_ip_header proxy_protocol` / `set_real_ip_from 127.0.0.1` (nginx) or `mod_remoteip` missing | add it |

### Routing

| Symptom | Remedy |
|---|---|
| 404/421 from sedat (with `x-request-id`) | Host matches no route: `host = "www.ppcshop.online"` exactly as in the browser. For `ppcshop.online` without `www`, create a second `[[routes.hosts]]` (and add it to `acme.domains`) |
| 502, `upstreams` shows the upstream as unhealthy | backend not running or listening elsewhere: `sudo ss -tlnp \| grep 9080` |
| 502 although the backend is running | `upstream_allowlist` does not match the upstream address (e.g. `localhost` resolves to `::1`). Write the upstream as `http://127.0.0.1:9080` |

### ACME

| Symptom | Cause / remedy |
|---|---|
| No certificate, log says "challenge timeout" | TXT not public in time. `dig +short TXT _acme-challenge.www.ppcshop.online @1.1.1.1`; raise `dns_propagation_wait_secs` (e.g. 600), restart |
| TXT value does not match | an old value from the previous attempt is still in DNS; delete old TXT records, enter only the current one from `/var/lib/sedat/acme-dns-challenge.txt` |
| Change to `[acme]` has no effect | enabling ACME for the first time and switching `directory` needs a **restart**, not a reload |
| Staging ok, production fails | rate limit of the CA, or `staging` still entered, or restart forgotten |
| Certificate expires soon | with `dns_provider = "file"`, every renewal needs a new TXT set by hand. `echo cert \| …` shows the validity period; the journal shows the new TXT value. Permanently: `cloudflare` or `webhook` |

More: sedat `docs/ACME_DNS01.md` (section "Troubleshooting") and `docs/ACME_DNS01_AUSFUEHRLICH.md`.

### Bans and 429

sedat bans IPs immediately after attack patterns (`ban_on_attack_strikes = 1`) and after repeatedly exceeding the rate (`ban_after_rate_limit_strikes`) for `ban_duration_secs`.

```bash
echo bans | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo 'unban 203.0.113.50' | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
sudo grep -E 'ip_ban|proxy_deny' /var/lib/sedat/audit.jsonl | tail -20
echo metrics | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock | grep -E 'sedat_(proxy_deny|rate_limited|ban)'
```

Own IP banned (e.g. by a scanner test): `unban`, then look up the reason in the audit log (`reason`: `path_traversal`, `smuggling`, `header_bomb`, …).

---

## 9. System: disk, memory, clock

| Check | Command | Remedy |
|---|---|---|
| Disk full | `df -h`, `sudo du -xh /var \| sort -h \| tail` | `sudo journalctl --vacuum-size=200M`, old logs in `/var/log`, `sudo apt clean`; variant C: `cargo clean` in `/opt/sedat` (saves several GB) |
| Memory | `free -m`, `journalctl -k \| grep -i oom` | swap, larger VM, lower `max_connections` |
| Clock | `timedatectl` | `sudo systemctl restart systemd-timesyncd`; outgoing UDP 123 must be allowed |
| Pending reboot | `sudo needrestart -k`, `ls /var/run/reboot-required` | [Restart](neustart.md#4-rebooting-the-machine) |
| Updates stuck | `sudo journalctl -u unattended-upgrades`, `/var/log/unattended-upgrades/` | `sudo dpkg --configure -a`, `sudo apt -f install` |

---

## 10. Where are the logs?

| What | Where |
|---|---|
| All services, since the last boot | `journalctl -b`, errors only `journalctl -p err -b` |
| Sync | `journalctl -u ppcshop-seal-abgleich.service` |
| nginx | `/var/log/nginx/ppcshop-seal.access.log`, `…error.log`, `/var/log/nginx/error.log`, `journalctl -u nginx` |
| Apache | `/var/log/apache2/ppcshop-seal.access.log`, `…error.log`, `/var/log/apache2/error.log`, `journalctl -u apache2` |
| certbot | `/var/log/letsencrypt/letsencrypt.log`, `journalctl -u certbot` |
| sedat | `journalctl -u sedat`; audit (one JSON per line): `/var/lib/sedat/audit.jsonl` |
| Firewall rejections | are not logged; to narrow it down, insert `log prefix "nft-drop: " limit rate 5/minute` in the `input` chain before the end, then `journalctl -k \| grep nft-drop` |
| SSH | `journalctl -u ssh` |

More detail from sedat: set `[logging] level = "debug"` in `/etc/sedat/sedat.toml`, reload, reproduce the error, then back to `info`.

---

## 11. Collecting information for an error report

```bash
{
  date; hostnamectl; uptime
  systemctl --failed
  sudo ss -tlnp
  systemctl status nginx apache2 sedat ppcshop-seal-abgleich.service --no-pager 2>/dev/null
  journalctl -p warning -b --no-pager | tail -100
  sudo -u seal-sync git -C /opt/ppcshop-seal status -sb
  sudo -u seal-sync git -C /opt/ppcshop-seal log --oneline -3
  /usr/local/bin/sedat --version 2>/dev/null
  nginx -v 2>&1; apache2 -v 2>/dev/null
} > /tmp/seal-diagnose.txt 2>&1
less /tmp/seal-diagnose.txt
```

Review it before passing it on: do not send any tokens, keys or passwords (e.g. do not attach `/etc/sedat/sedat.toml` unchecked if it contains an `admin_token`).
