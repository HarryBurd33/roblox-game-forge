# Review a Forge project from a phone

A running Forge desktop can show its stage status, share queued artifacts and record a decision from a paired browser. The phone can approve or request changes to the exact revision it saw. Stage status and the queue update when you tap **Refresh status**. Keep the desktop command running during the review.

## Try a review on the desktop

Queue a note, image or short clip from your game project. Then start the review session. Replace the example path and title with your own.

```sh
python3 scripts/review.py --project games/greenhouse add game-forge/playtests.md --title "First delivery"
python3 scripts/phone.py --project games/greenhouse
```

Open the loopback address printed in the terminal and enter the separately printed pairing key. Select **Review**, inspect the artifact and choose **Approve** or **Request changes**. A change request requires a note. The desktop queue shows the result on the next list operation.

```sh
python3 scripts/review.py --project games/greenhouse list
```

The first time a reviewer opens a queued item, the server issues its first packet through the offline review tool. If the item already has a packet, the server reuses its current revision. Reopening the same item preserves another reviewer's outstanding packet. Issuing a newer desktop export supersedes the old one. If the artifact changed after export, issue a fresh packet from the desktop. Review imports reject stale or changed bytes and repeat or conflicting decisions. [Offline review commands and supported files](review.md)

## Connect a phone on the same LAN

1. Choose the desktop’s **private IPv4 address** on the local network. Use a TLS server certificate trusted by the phone whose subject alternative name includes that exact IP address. Use the corresponding private key only on the desktop. An organization’s existing trusted development certificate or a local development CA installed through your device’s normal trust procedure can supply this.
2. Start the server on that specific address. Substitute the actual address and certificate paths. On Windows use `py -3` for `python3`.
3. Type the printed HTTPS address into the phone, confirm the browser trusts that certificate, and enter the pairing key from the desktop. Anyone with the session’s key and network access can see the queue and record reviews. The phone view has no Studio controls or arbitrary file access.
4. Stop with **Ctrl+C**. The listener closes and restarting generates a new key. Refreshing the browser clears the key held in that page. Each server instance shares one selected project.

```sh
python3 scripts/phone.py --project games/greenhouse --host 192.168.1.20 --port 8443 --cert forge-lan.crt --key forge-lan.key
```

Loopback is the default. LAN binding requires a certificate and key. The browser carries the key in an authorization header and keeps it in page memory. The URL, request logs and referrer omit it. Requests and previews use no-store responses. Review data stays in the project's existing queue. The tool installs no background service and uses no hosted relay.

## Verification

An HTTP client exercised the paired loopback session on macOS, opened an item, read back its exact digest and recorded a change request through the existing importer. Tests cover a replacement packet, changed bytes, duplicate decisions, missing or invalid keys, bounded request size, Host/Origin checks and a trusted TLS connection on loopback. A physical phone, LAN routing and a device-trusted LAN certificate still need a run on the target network.

```sh
python3 -m unittest discover -s tests -p test_phone.py -v
```
