# Yogi Associates website

A bilingual website (English and Hindi) with a 3D walk, meeting requests and an admin panel. It needs Python 3.12 or newer and nothing else.

## Open it on this computer

1. Double-click `start.bat`. Keep the black window open while you use the website.
2. Website: http://localhost:8080
3. Admin panel: http://localhost:8080/admin

On the first visit, the admin panel asks you to create a sign-in. Add the other advocate under **People**.

## Enter the real details

Everything marked "sample" is a placeholder.

1. **Website content > Advocates**: open an advocate, press **Upload portrait**, then drag the picture to move it and use the sliders to enlarge it or change its size.
2. Fill in the details table. **Add row** adds a detail and **Add advocate** adds a column. Switch between **English** and **हिंदी** at the top.
3. **Contact and hours**, **Notices and policies** and the other sections work the same way.
4. **Preview** shows the draft. Visitors see nothing new until you press **Publish**.
5. At the top of the same page, tick the advocates who should appear in the 3D walk. Everyone else stays in the list below it.

## Logo, colors and pictures

**Website content > Brand and style** holds the logo files, the colors, the heading and corner style, and the building style (Indian court or Classical). Choose a ready color set or your own three colors. Color sets that would make text hard to read are refused.

Practice areas, Principles, Meeting requests, Contact and Articles each have a picture you can replace, move and enlarge.

**Undo** reverses the last change. **History** keeps the last 50 published versions.

## Meeting requests

Visitors choose from the times set under **Opening times**. A request is never a confirmed meeting until the office presses **Confirm this time**, or the visitor accepts a time the office suggested. Without an email account (**Email**), requests still arrive in the panel, but visitors receive no emails.

Requests and messages are deleted after 12 months. Change this under **Launch**.

## Before the website goes live

The **Launch** page lists what is left. These block the launch: replacing every sample detail, an advocate's approval of the notices, and a website address that starts with https://. Practice areas, experience figures and client feedback stay hidden from visitors to the live website until an advocate confirms that Bar Council rules allow them.

## Put it on the internet (for a developer)

- Use a host that runs Python 3.12+ and keeps files on disk. A host for static files only will not work.
- Run `python server.py 8080` as a service. It listens on 127.0.0.1 only, so place a web server with https (Caddy, nginx) in front. It must pass the original `Host` header, set `X-Forwarded-Proto` and append the visitor's address to `X-Forwarded-For`.
- Set `YA_PROXY=1` so the website trusts those headers. Never set it without such a server in front.
- Set `YA_DATA` to a private folder outside the code. It holds the database and uploaded pictures.
- The first sign-in on a public server asks for the code in `setup-code.txt` in that folder.

## Backup and lost passwords

- **History > Download a backup** saves the database and pictures. To restore, stop the website and put the files back in the `data` folder. The backup holds visitors' personal details, so keep it private.
- Lost password: `python server.py reset-password name@example.com`

## Tests

- `python -W ignore -m unittest tests.test_server` checks the server with a temporary data folder.
- `tests/restart.sh` starts a separate test copy on port 8090. Then `node --experimental-websocket tests/browser.mjs OUT_FOLDER` uses the website and the panel in Microsoft Edge. `tests/design.mjs` checks branding, picture framing and scrolling, and `tests/fit.mjs OUT 1440x760-en` measures whether each section fits the screen. The first two need a new test data folder each time (`%TEMP%\ya-test-data`).
