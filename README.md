# Yogi Associates website

A bilingual website (English and Hindi) with a 3D walk, meeting requests and an admin panel. It needs Python 3.12 or newer and nothing else.

The user manual for the office is [docs/Admin-panel-manual.pdf](docs/Admin-panel-manual.pdf). After a change to the panel, rebuild it with `bash docs/make.sh . docs/Admin-panel-manual.pdf` (needs Git Bash, Node and Microsoft Edge).

## Open it on this computer

1. Double-click `start.bat`. Keep the black window open while you use the website.
2. Website: http://localhost:8080
3. Admin panel: http://localhost:8080/admin

On the first visit, the admin panel asks you to create a sign-in. Add the others under **Setup > Team**. Each person gets a role: Main advocate, Junior, Court clerk or Website helper. The ticks can be changed.

## Enter the real details

Everything marked "sample" is a placeholder. The **Home** page of the panel shows what is left, and every page explains itself in three steps.

1. **Website > Advocates > Photos and bios**: choose an advocate, press **Add photo**, then drag the picture to move it and use the sliders to enlarge it or change its size.
2. Fill in the **Details** tab. **Add row** adds a detail and **Add advocate** adds a person. Cells copied from Excel can be pasted into any table.
3. **Contact**, **Policies** and the other parts work the same way. Drag the dots to change the order of anything.
4. Write only the English. The Hindi is written automatically and can be read and corrected under **हिंदी**. Hindi that a person wrote is never replaced.
5. **Preview** shows the draft. Visitors see nothing new until you press **Publish**.
6. In the **Title and 3D walk** tab, tick the advocates who should appear in the 3D walk. Everyone else stays in the list below it.
7. In the list of parts, the house shows a section on the home page, the sheet gives it its own page, and the crossed-out eye hides it. The eye beside a single entry does the same for that entry.
8. **Words and extras** switches the 3D walk, the pen pointer, the map, the quick buttons and more on or off, and holds the words on the buttons. The top menu follows the order of the home page until you drag a link there.

**Website > Logo and colors** holds the logo files, the colors, the heading and corner style, and the building style (Indian court or Classical). Color sets that would make text hard to read are refused.

**Undo** reverses the last change. **Setup > Backups** keeps the last 50 published versions.

## Meetings

Clients choose from the times set under **Timings**, where court holidays can be marked on a calendar or loaded as a whole list. A request is never a confirmed meeting until the office presses **Confirm**, or the client accepts another time the office offered. The client can save the reference number on the device, as a picture, or on WhatsApp.

Requests and messages are deleted after 12 months. Change this under **Setup > Go live**.

## Diary

**Diary** holds the cases, their dates and results. It starts empty. Add cases by hand, or load an Excel or CSV file, look at the list and choose which ones to add. A date typed by a person is never replaced by court data.

Clients can look up their next date at `/case` with the case number and the mobile number saved for the case. The page appears once a case has a mobile number, and can be switched off under **Setup > Court data**.

On a free Render address, real cases and the court data key are locked, because the storage there is erased.

## Connections (all optional, under Setup)

| Connection | What it does | What it needs |
|---|---|---|
| Email | Replies to clients, the newsletter | A mail account; for Gmail an app password |
| Hindi | Writes the Hindi | Nothing. Chrome and Edge translate on the device after one download. Other browsers use MyMemory, about 5,000 letters a day |
| Google Meet | A video link for each video meeting, and an entry in Google Calendar | One pasted link, or a free Google Cloud project that is **published**, not in testing |
| WhatsApp | Alerts with Confirm, Other time and Decline buttons | A Meta business app, a second number, https and hosting that never sleeps. Meta approves each message, also the one for hearings, and charges for each alert |
| Court data | Hearing lists, case details and order summaries from eCourtsIndia, a private company | A prepaid account and an API key. Spending stops at the daily and monthly limits you set |
| Google search | Verification tags, checklist | Google Search Console |

Keys are stored in the database in the `data` folder and are never sent back to the browser.

**Visitors** counts visits without cookies and without storing addresses. **Newsletter** adds a reader only after they confirm by email.

## Before the website goes live

**Setup > Go live** lists what is left. These block it: replacing every sample detail, an advocate's approval of the policies, and a website address that starts with https://. Practice areas, experience numbers and client reviews stay hidden from visitors to the live website until an advocate confirms that Bar Council rules allow them.

## Put it on the internet (for a developer)

- Use a host that runs Python 3.12+ and keeps files on disk. A host for static files only will not work.
- Run `python server.py 8080` as a service. It listens on 127.0.0.1 only, so place a web server with https (Caddy, nginx) in front. It must pass the original `Host` header, set `X-Forwarded-Proto` and append the visitor's address to `X-Forwarded-For`.
- Set `YA_PROXY=1` so the website trusts those headers. Never set it without such a server in front.
- `--public` makes it listen for outside traffic, for hosts that put their own https proxy in front.
- Set `YA_DATA` to a private folder outside the code. It holds the database and uploaded pictures.
- The first sign-in on a public server asks for the code in `setup-code.txt` in that folder.

### On Render.com

Use a **paid** web service with a **disk**. The free plan erases the database and pictures at every restart, and blocks email.

1. In Render choose **New > Blueprint** and pick this repository. `render.yaml` holds the settings. To fill in a **Web Service** by hand instead:
   - Build command: `python -m compileall -q app server.py`
   - Start command: `python server.py $PORT --public`
   - Health check path: `/healthz`
   - Environment: `YA_DATA=/var/data`
   - Disk: mount path `/var/data`, 1 GB
2. Open **Logs**, copy the setup code, open `/admin` on the new address and create the first sign-in.
3. On the old computer use **Setup > Backups > Save a backup**. On the new website use **Load a backup** in the same place, check the draft and publish.
4. Set timings, email, connections and the website address again. They are not part of the content.

Anyone with the address can open the website from the first deploy, even in preview.

## Backup and lost passwords

- The website saves a copy of everything by itself once a day and keeps the last 14 (**Setup > Backups > Daily copy**). On the office computer choose a folder of OneDrive or Google Drive there, or a USB drive, so that the copies survive a broken computer. On a hosting service the copies are on the same disk as the website, so also save a backup by hand.
- **Setup > Backups > Save a backup** saves the database and pictures. To restore, stop the website and put the files back in the `data` folder. The backup holds clients' cases and visitors' personal details, so keep it private.
- Lost password: **Forgot your password?** on the sign-in page sends a code by email, once email is set up. A main advocate can also give a new first password under **Setup > Team**.
- If nobody can sign in: `python server.py reset-password name@example.com`

## Tests

- `python -W ignore -m unittest tests.test_server tests.test_links tests.test_diary` checks the server with a temporary data folder. `test_links` uses stand-ins for Google, Meta, the translation services and the mail server. `test_diary` covers the diary, roles, court data and spending, with a stand-in for the court service, so it never costs money.
- `tests/signin.mjs OUT_FOLDER` checks the sign-in page.
- `tests/office.mjs OUT_FOLDER` uses the diary, the import, the team and each role. Fill the test folder with `tests/fill.py` first.
- `tests/panes.mjs OUT_FOLDER` checks the areas that can be resized, the calendars and the date boxes with real mouse and keyboard events.
- `YA_OWN=1` before `tests/fill.py` puts every section on its own page; then `tests/screens.mjs OUT_FOLDER own-en` and `own-hi` check those pages.
- `tests/topmenu.mjs OUT_FOLDER` changes the top menu in the panel and checks the website and the sitemap (new, empty data folder).
- `tests/restart.sh` starts a separate test copy on port 8090. Then `node --experimental-websocket tests/browser.mjs OUT_FOLDER` uses the website and the panel in Microsoft Edge. `tests/design.mjs` checks branding, picture framing and scrolling, and `tests/fit.mjs OUT 1440x760-en` measures whether each section fits the screen. `tests/table.mjs` checks choosing cells, moving columns and the marks for missing details. `tests/screens.mjs` looks for anything cut off, overlapping, too small to tap or hard to read against its background at 21 screen sizes, using the long sample details from `tests/fill.py`. The first two need a new test data folder each time (`%TEMP%\ya-test-data`).
