# Restart: services and machine

[Deutsch](../../docs/neustart.md) · **English**

How to restart the seal web server in an orderly way, what happens automatically at boot, and how to check afterwards that everything is running again. Applies to all three variants from the [Installation](installation.md) (A nginx, B Apache, C sedat).

In case of problems: [Troubleshooting](fehlersuche.md).

## 1. What starts automatically at boot

| Order | Service | Variant | Note |
|---|---|---|---|
| 1 | `systemd-timesyncd` | all | clock (TLS needs it) |
| 2 | `nftables` | all | firewall, before the network |
| 3 | `ssh` | all | |
| 4 | `nginx` or `apache2` | A, B, C | in C only on 127.0.0.1:9080 |
| 5 | `sedat` | C | `After=network-online.target`, `Restart=on-failure` |
| 6 | `ppcshop-seal-abgleich.timer` | all | first sync 2 minutes after boot, catches up on missed runs (`Persistent=true`) |
| 6 | `certbot.timer` | A, B | certificate renewal |
| 6 | `apt-daily-upgrade.timer` | all | security updates |

All of them are registered with `systemctl enable`; no manual work is needed after a reboot. To check that this is the case:

```bash
systemctl is-enabled nftables ssh ppcshop-seal-abgleich.timer
systemctl is-enabled nginx      # variant A, C (with nginx)
systemctl is-enabled apache2    # variant B, C (with Apache)
systemctl is-enabled sedat      # variant C
systemctl is-enabled certbot.timer   # variant A, B
```

## 2. Reload or restart?

| Change | Command | Connections |
|---|---|---|
| nginx configuration | `sudo nginx -t && sudo systemctl reload nginx` | stay up |
| Apache configuration | `sudo apachectl configtest && sudo systemctl reload apache2` | stay up (graceful) |
| Apache modules (`a2enmod`), `ports.conf` | `sudo apachectl configtest && sudo systemctl restart apache2` | are dropped |
| sedat: routes, limits, bans, headers, static TLS | `sudo sedat --config /etc/sedat/sedat.toml --validate && sudo systemctl kill --kill-whom=main -s HUP sedat` (SIGHUP; the unit has no `ExecReload`, so `systemctl reload` does not work) or `echo reload \| sudo socat - UNIX-CONNECT:/run/sedat/admin.sock` | stay up |
| sedat: `listen*`, `[hardening]`, `metrics_listen`, enabling ACME for the first time, `directory` staging→production | `sudo systemctl restart sedat` | are dropped |
| new sedat program | `sudo systemctl restart sedat` | are dropped |
| sync unit changed | `sudo systemctl daemon-reload` | – |
| Firewall rules | `sudo nft -c -f /etc/nftables.conf && sudo systemctl reload nftables` | existing SSH session stays up |

Always **check first** (`nginx -t`, `apachectl configtest`, `sedat --validate`), then load. On reload, nginx and Apache reject a faulty configuration and keep running with the old one; sedat also rejects it ("fail-closed"). On a **restart** with a faulty configuration, however, the service no longer starts.

After a reload, sedat shows whether a restart is still needed:

```bash
echo status | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock    # restart_required=…
echo ready  | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock    # ERR not_ready = restart needed
```

## 3. Restarting individual services

### Variant A (nginx)

```bash
sudo nginx -t
sudo systemctl restart nginx
systemctl status nginx --no-pager
curl -sI https://www.ppcshop.online/seal/README.md | head -1
```

### Variant B (Apache)

```bash
sudo apachectl configtest
sudo systemctl restart apache2
systemctl status apache2 --no-pager
curl -sI https://www.ppcshop.online/seal/README.md | head -1
```

### Variant C (sedat + backend)

Order: **backend first, then sedat**. sedat would start without a backend, but would return 502 until then.

```bash
# backend (one of the two)
sudo nginx -t && sudo systemctl restart nginx
# sudo apachectl configtest && sudo systemctl restart apache2

# sedat
sudo /usr/local/bin/sedat --config /etc/sedat/sedat.toml --validate
sudo systemctl restart sedat
systemctl status sedat --no-pager
echo ready     | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo upstreams | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
```

Note: after a restart of sedat, the temporary IP bans are gone unless a shared ban list (`ban_share_path`) is set up. The certificate is kept (it is stored in `/var/lib/sedat`).

### Running the sync with GitHub immediately

```bash
sudo systemctl start ppcshop-seal-abgleich.service
journalctl -u ppcshop-seal-abgleich.service -n 20 --no-pager
```

## 4. Rebooting the machine

### 4.1 When it is needed

* after a kernel update or an update of `systemd`/`libc` (`needrestart` reports it; so does the file `/var/run/reboot-required`, if present),
* after changes to the firmware or hardware of the VM.

```bash
sudo needrestart -k -r l      # shows whether a new kernel is waiting
ls /var/run/reboot-required 2>/dev/null
```

### 4.2 A good time

Not between **02:00 and 02:45 Vienna time**: at 02:15 the daily seal run pushes, and the sync fetches it shortly afterwards. A reboot during this time does no harm (the sync catches up), but it delays publication.

### 4.3 Procedure

```bash
# 1. Beforehand: record the state
systemctl --failed
sudo -u seal-sync git -C /opt/ppcshop-seal log --oneline -1

# 2. Optionally check the configuration so that nothing gets stuck after boot
sudo nginx -t                    # A, C with nginx
sudo apachectl configtest        # B, C with Apache
sudo /usr/local/bin/sedat --config /etc/sedat/sedat.toml --validate   # C

# 3. Reboot
sudo systemctl reboot
```

After one to two minutes, log in again and go through section 5.

If the server does not come back: log in via the console of the provider/hypervisor. The most common cause is a firewall rule that blocks SSH (see [Troubleshooting](fehlersuche.md#3-network-and-firewall)).

### 4.4 Shutting down

```bash
sudo systemctl poweroff
```

At the next start, the sync timer catches up on missed runs. Seals are not lost: they are on GitHub; the server only delivers them.

## 5. Checks after the reboot

```bash
uptime
systemctl --failed                                   # expected: 0 loaded units listed
timedatectl | grep synchronized                      # yes
sudo nft list ruleset | head -5                      # firewall loaded
sudo ss -tlnp | grep -E ':(80|443|9080|8080)\b'
```

Expected ports:

| Variant | Port 80 | Port 443 | 127.0.0.1:9080 | 127.0.0.1:8080 |
|---|---|---|---|---|
| A | nginx | nginx | – | – |
| B | apache2 | apache2 | – | – |
| C | sedat | sedat | nginx or apache2 | sedat |

Services and site:

```bash
systemctl status nginx --no-pager      # or apache2 / sedat
systemctl list-timers ppcshop-seal-abgleich.timer certbot.timer
curl -sI https://www.ppcshop.online/seal/README.md | head -1     # HTTP/2 200 or HTTP/1.1 200
```

Variant C only, additionally:

```bash
echo health   | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo ready    | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo cert     | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
echo selftest | sudo socat - UNIX-CONNECT:/run/sedat/admin.sock
```

After about 3 minutes at the latest:

```bash
journalctl -u ppcshop-seal-abgleich.service -b --no-pager | tail -5   # successful run since boot
sudo -u seal-sync git -C /opt/ppcshop-seal status -sb                   # ## main...origin/main
```

All green: done. Otherwise continue with [Troubleshooting](fehlersuche.md).
