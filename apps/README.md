# Apps

Run as your normal Linux user, without sudo. Requires Bash, systemd's user
manager, util-linux `flock`, and Podman for containers. Status uses iproute2 `ss`
for listeners, coreutils `timeout` to bound registry checks, and optional
Tailscale plus `jq` to show existing Serve URLs. First installs retain the
app's existing prompts and dependencies (`curl`, `jq`, etc.).

```sh
cd ~/env/apps
./apps.sh status                 # running state, live ports, URLs, available updates
./apps.sh update                 # pull images and restart all enabled containers
./apps.sh restart                # restart all enabled apps, including native services
./apps.sh update sonarr radarr   # select apps
./apps.sh enable sonarr          # install/start and start on subsequent logins
./apps.sh disable sonarr         # stop and disable; preserve configuration/downloads
./apps.sh serve                  # Tailscale HTTPS for running loopback-only web apps (sudo)
```

The app list comes from `*/<app>.container`. `apps.status` is an automatically
refreshed inventory of this machine, not a file to edit for desired state. It
records manager, enabled state, running state, live listening TCP/UDP endpoints,
web URLs, update availability, and the last successful update
through `apps.sh` in UTC (`-` means no recorded update). It refreshes after each
operation and on `status`, including changes made outside this command.
Update timestamps mean the pull and systemd restart succeeded, not that the
application passed a health check. Calls to individual `run.sh` scripts do not
record an update timestamp.

`status` checks registries using [Podman's read-only auto-update dry run](https://docs.podman.io/en/stable/markdown/podman-auto-update.1.html),
bounded to 45 seconds. `available` means a newer image exists, `current` means
the running image matched the registry, `not-running` means it could not check a
stopped container, and `OS-package` means updates belong to the distro. Failures,
missing tools, or missing auto-update metadata show `unknown`. Other commands do
not perform this extra registry check. No image is pulled by `status`.
Listeners come from the service's cgroup (requires cgroup v2); unavailable
listener details show `-`. Running/listening does not guarantee application health.
Web URLs prefer existing Tailscale Serve routes; other running apps show their
direct web port with the repository's default protocol and path. Wildcard listeners use
the connected Tailscale hostname (or `127.0.0.1` without Tailscale); loopback-only
listeners keep a local URL. Stopped apps have no live URL. This only reports
existing endpoints; it does not change exposure or enable HTTPS on other ports.
Terminal reports use green for active/current, yellow for updates and other
non-active states, and red for failures/conflicts. `NO_COLOR` or `TERM=dumb`
disables colors. Redirected output and the `apps.status` file stay plain text.

For Quadlets, the installed link enables startup through `WantedBy=default.target`.
Disabling stops the service, removes only this checkout's installed link, and
reloads systemd. App data and the shared media network remain. Conflicting files
are preserved and reported. This follows [Quadlet's generated-unit rules](https://docs.podman.io/en/stable/markdown/podman-systemd.unit.5.html#enabling-unit-files),
which differ from enabling/disabling ordinary systemd services.

Native services with a matching app name use systemd directly. On Pulse,
Syncthing is native: restart/enable/disable manage that existing service, while
`update` reports it skipped; update its package with your distro's package manager.
The manager never replaces it with the repository's Syncthing container.

Bulk update/restart includes enabled but stopped apps; these commands start them.
Disabled apps are skipped. A failure is reported with a nonzero exit status;
remaining selected apps are still attempted. Concurrent manager calls are refused.
Updating may migrate app databases; back up app data before upgrading if you need
rollback. No image cleanup, volume deletion, or OS upgrades are performed.

Existing `*/run.sh` commands remain available for app-specific tasks such as
password changes. Their historical `stop` behavior varies; use `apps.sh disable`
for consistent disabling. Startup before login requires user lingering, configured
separately by an administrator.

## Jellyfin media mount

Jellyfin reads `/mnt/data/media` at `/data/media` inside the container, matching
Sonarr and Radarr's host media directory. The old `~/media` source no longer
exists on Pulse and caused Podman startup failures. Unlock/mount the media disk
before starting Jellyfin. To reapply the Quadlet correction and clear a previous
startup rate limit:

```sh
systemctl --user daemon-reload
systemctl --user reset-failed jellyfin.service
./apps.sh enable jellyfin
```

Read failure details with `journalctl --user-unit=jellyfin.service -n 30 --no-pager`.

## MLDonkey web download list

The bundled mldonkey-next frontend polls every second. Its download manager
previously published each row separately, removed rows based on byte counts
(including 0-of-0 metadata entries), and kept entries missing from later server
snapshots. This could cause flicker, lost selections, and ghost downloads.

`mldonkey/patch-webui.py` makes each full snapshot update the collection once,
preserving existing row objects and removing absent IDs. Progress notifications
still update the UI. It does not send cancellation commands or change downloads.
The patch targets the shipped
[MLDownloadManager](https://github.com/carlonluca/mldonkey-next/blob/80ebec2cea94294dc884aa1c5e772740787a3394/mldonkey-next-frontend/src/app/core/MLDownloadManager.ts).

The Quadlet applies the patch after each container start. Reapply to the running
container without a restart, then hard-refresh the browser (Ctrl+Shift+R):

```sh
systemctl --user daemon-reload
podman exec -i mldonkey python3 - < mldonkey/patch-webui.py
```

It backs up the original bundle as `main.js.before-env` inside the container and
replaces the JavaScript atomically. Unknown/partially patched bundles are rejected
without modification. The startup hook logs failures but lets the download daemon
continue running; if a future image changes the bundled code, review/revise the
patch rather than assuming it applied. Check
`journalctl --user-unit=mldonkey.service -n 40 --no-pager`.
Test with `python3 ../tests/test-mldonkey-webui.py` (requires Node.js).

## Sonarr access

On Pulse, open **https://pulse.rat-gorgon.ts.net:8989/** while connected to
Tailscale. Tailscale Serve handles HTTPS and proxies to `http://127.0.0.1:8989`.
Port 8989 on the Tailscale address accepts HTTPS, so HTTP on that port fails.
Use the full hostname for TLS, not `https://100.127.9.116:8989/`;
[Tailscale certificates use the full tailnet DNS name](https://tailscale.com/docs/how-to/set-up-https-certificates).

Check without changing services:

```sh
tailscale serve status
curl --noproxy '*' --fail --location --max-time 15 --output /dev/null \
  https://pulse.rat-gorgon.ts.net:8989/
../os/linux/setup/system/check-network.sh
```

The existing network script's `--fix` reapplies DNS/browser policy and Serve
configuration with sudo and restarts Sonarr; see the repository README for scope.
A successful check on Pulse does not verify connectivity from another device.

## Sonarr and Transmission downloads

Both containers mount `~/downloads/torrents` (plural) at `/downloads`.
Transmission's default directory is `/downloads`; Sonarr's Transmission category
`tv` selects `/downloads/tv`, which is `~/downloads/torrents/tv` on the host.
The category directory must exist and be accessible to both app users; an extra
remote path mapping is unnecessary when both containers share the same path.
Sonarr installation and updates now create this directory. Reapply without
restarting or moving any existing downloads:

```sh
mkdir -p ~/downloads/torrents/tv
podman exec --user 1000:1000 sonarr sh -c 'test -r /downloads/tv && test -w /downloads/tv && test -x /downloads/tv'
podman exec --user 1000:1000 transmission sh -c 'test -r /downloads/tv && test -w /downloads/tv && test -x /downloads/tv'
```

Run Sonarr's System → Tasks → Check Health to refresh a cached warning.
Files already in other download folders are left in place.

Validation: `python3 ../tests/test-app-manager.py` and
`python3 ../tests/test-app-lifecycle.py` use disposable homes and mock service
commands; neither test restarts real apps.
