# Offline artifact reviews

Use the desktop review queue to send a project thumbnail, short gameplay clip, or build notes to someone for feedback. The HTML packet carries its preview with it and can be opened offline. You can share it manually via AirDrop, Files, or another file-sharing method you already use. Each packet includes the full selected artifact, the review title, and the prompt.

## Prepare and share a packet

Run these commands from the Roblox Forge Studio repository using Python 3.9 or later. Replace the project and artifact paths. Use forward slashes within the project-relative artifact argument.

```sh
python3 scripts/review.py --project "../Shell Room" add game-forge/playtests.md --title "Shell Room playtest notes" --prompt "Is the restart behavior clear?"
python3 scripts/review.py --project "../Shell Room" list
python3 scripts/review.py --project "../Shell Room" export ITEM_ID "../Shell Room/shell-room-review.html"
```

Copy the ID printed by `add` into the `export` command. Export writes a new file and refuses to overwrite an existing one. Share the finished HTML file with the reviewer. Each successful export supersedes the previous packet for the same item. If you need to resend an unchanged packet, send the existing file.

| Artifact | Extensions | File limit | Preview |
| --- | --- | --- | --- |
| Thumbnail or screenshot | `.png`, `.jpg`, `.jpeg`, `.webp` | 4 MiB | Inline image |
| Short gameplay clip | `.mp4`, `.webm` | 12 MiB | Inline video player, subject to browser codec support |
| Build or playtest notes | `.md`, `.txt` | 128 KiB | UTF-8 plain text |

For a mobile review, MP4 with H.264 video is a practical starting format. If the clip is too large or the viewer cannot play it, queue a shorter export, a screenshot, or a note. The queue accepts a regular file inside the chosen project, outside dot-prefixed folders and without symbolic links or hard-link aliases. HTML and SVG are outside the supported artifact formats. Notes display their original text with markup escaped.

## Review on a phone or desktop

1. Save and open the HTML packet in a browser or a viewer that can display local HTML. Some phone file previews disable JavaScript or downloads, and video playback depends on the viewer and codec.
2. Review the artifact. Choose **Approve** or **Request changes**. A request for changes needs a note.
3. Choose **Prepare response**, then **Download response JSON**. If downloads are unavailable, use **Select JSON to copy**, then save or send the full text. If scripting is unavailable, open **Respond without JavaScript** and fill out the response template in a text editor.
4. Return the response file or complete JSON text to the sender. If you receive text, save it as a plain UTF-8 `.json` file before importing.

## Record the decision

```sh
python3 scripts/review.py --project "../Shell Room" import "../Shell Room/review-response.json"
python3 scripts/review.py --project "../Shell Room" list
```

The importer checks the project ID, queue item, current packet version, packet digest, and local artifact bytes. It rejects responses for another project, stale packet versions, changed or missing artifacts, and repeat or conflicting decisions. If the artifact changes before you import a response, export a fresh packet and ask the reviewer to review that version. To review a revision after an item already has a decision, add a new item.

The queue stores its project ID and history in `.forge/review/queue.sqlite3` inside the chosen game project. Keep that local state with the project to continue accepting outstanding responses. An imported decision records the review of specific artifact bytes. It does not change game files, execute code, publish a Roblox place, or grant remote control. Digests associate a response with its packet. The return channel determines who you can attribute the decision to.
