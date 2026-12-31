# NaV12

Flask automotive website with car collections, brand previews, engine guides, personal garages, and secure account storage. Production accounts live in PostgreSQL on Neon. SQLite is used only for local development when DATABASE_URL is unset. Signup and login no longer read or write Excel.

## Public catalogue

Anyone can search and filter the car collection (`/collection`), browse brand and car detail pages, and read the engine guides (`/engines`) and photography credits (`/collection/credits`). Anonymous catalogue requests use the bundled catalogue data without querying the database or starting a session.

The collection covers 24 cars from 12 marques. Each model links to its matching engine guides and offers three recommendations with a reason for each choice. The suggestions use engine layout, marque, driving character, body style and induction. The 14 guides use the same selectors as the catalogue filters, and link to other guides that share cars.

## Virtual cockpit

Visit `/cockpit` to start in the Ferrari 812 Superfast. Use **Change car** to search all 24 cars across 12 marques by model, brand or engine, or use the arrows to cycle through them. Each car links to a public `/cars/<car_slug>/cockpit` page with its own illustrated instruments, road scenery and synthesised engine sound. Performance, gauges and shift controls are illustrative. The engine sounds are generated in the browser without recorded samples.

- **Controls** — Press Start engine, then hold Accelerate (↑) or Brake (↓). Click the − and + controls on the wheel or use ← and → for manual shifts. Select Manual to return to automatic shifting. Switch between Cockpit and Exterior during a run.
- **Telemetry** — Watch speed, RPM, gear, longitudinal G and pedal inputs. Replay the last 30 seconds, pause or scrub the chart, then exit replay to continue. Stopping preserves the run in memory until you restart or leave the page.
- **Sound studio** — Pick any two cars, including two from the same marque, and press A or B to compare them at a shared RPM. The lower rev limit sets the slider maximum. End comparison to resume the cockpit.

Web Audio starts on a user gesture. The page suspends playback when hidden. Reduced motion keeps the road still and skips the ignition sweep. All data stays in the page and guest visits use no account database connections.

Use `node tests/cockpit_model.js` to check all 24 calibrations. With Playwright and Chromium installed, run `python tests/cockpit_audio.py` to render and compare every engine sound and `python tests/cockpit_browser_review.py` to test the controls, sound comparison, replay and responsive layouts.

## Time Machine and engineering views

Open `/time-machine` to start with Ferrari, or choose a brand at `/time-machine/<brand_slug>`. Each of the 12 timelines draws five dated stories and credited photographs from the existing brand archive. Scroll on larger screens, choose a year, use the left and right arrow keys or press Play. **Compare eras** places any two milestones from the same brand side by side. Links such as `/time-machine/bugatti#year-2016` open a specific story.

All 24 catalogue cars link to two public views. Choose **Change car** to keep the current view while switching models.

- **Wind Tunnel** at `/cars/<car_slug>/wind-tunnel` animates airflow from the side, overhead and rear. Adjust the speed from 0 to 320 km/h and try a 10° or 20° experimental wing. These sketches illustrate airflow and force directions. They provide no measured drag or downforce figures.
- **X-Ray Mode** at `/cars/<car_slug>/x-ray` illustrates the engine, gearbox, drive, suspension and brakes. Adjust the body opacity, follow power to the driven wheels or separate the components in Exploded view. The drawings simplify component shapes and spacing.

The studio uses local images, SVG profiles and browser animation. Guest requests use no account database connections. With reduced motion enabled the engineering animations start paused and year selection stays manual. Run `python tests/studio_browser_review.py` with Playwright and Chromium to exercise the interactions. Set `CHROMIUM_PATH` to use an existing Chromium executable.

## Find your drive

Start the public quiz at `/find-your-drive` from the homepage or collection. Pick a road, a priority, an engine preference, a style and a dream drive. The result shows one of six driver identities and three ranked matches with reasons, model links and a guide to the winning engine. **Edit answers** keeps your choices. **Retake** starts fresh.

Engine and priority each contribute 25% of the score, road and dream drive each contribute 20%, and style contributes 10%. Engine fit uses the car’s induction and powertrain, including hybrid assistance. Other ratings come from the editorial profiles in `drive_match.py`. The percentages express how closely a car fits the choices. Ties use engine fit, then priority, then the car slug. Driver identities use a separate vote across the five answers.

Answers travel in the result URL, so a shared link includes your selections. Taking or retaking the quiz leaves your profile and garage unchanged. Anonymous visits use no database connection and set no session cookie. The form and results work without JavaScript. The interactive version shows one question at a time and honours reduced motion.

The unit suite checks all 1,024 answer combinations, including a winning path for every car. Run `python tests/drive_browser_review.py` with Playwright and Chromium for the keyboard, desktop, phone and no-script journeys. Set `CHROMIUM_PATH` to override the executable.

## Driver DNA

On the quiz result, choose **Save my Driver DNA** to keep the five choices on your account. Guests can log in or sign up and return to the same result before saving. Open the private profile at `/garage/driver-dna` from My Garage or the Driver’s Lounge. **Edit answers** restores the five choices and **Retake quiz** starts fresh. Only **Update my Driver DNA** replaces a saved result. **Manage Driver DNA** lets the member confirm deletion without changing favourites or rankings.

The profile maps each choice to six editorial preference ratings in `driver_profile.py`, weighted by the same question weights as the quiz. Select a radar label or open the matching row to see what influenced each score out of 100. These ratings describe preferences and have no effect on the quiz ranking. The chart, values and explanations also work without motion, with native disclosures available without JavaScript.

**Heart vs DNA** compares the current first-ranked favourite with the quiz winner. A shared winner reveals **Perfect match**, even when the compatibility score is below 100%. **Best match for me** at `/collection?sort=match#catalogue` keeps the full quiz order while applying filters. Open **Why this car suits you** on any model for the five component scores and their weights.

The app creates `driver_dna_answers` on startup using the existing PostgreSQL or SQLite connection. Each member has at most one row, keyed by account ID. Only the five answers are persisted. Scores, recommendations and the comparison are computed when needed. Saving and deletion use authenticated, CSRF-protected POSTs. Run `python tests/dna_browser_review.py` for the sign-up, save, edit, chart, comparison and deletion journeys.

## Interactive engine guides

All 14 guides at `/engines` have their own reference car and 3D model. Try the Ferrari 812 Superfast at `/engines/na-v12`, the Porsche 911 GT3 at `/engines/flat-six` and the Bugatti Chiron at `/engines/w16`. The three air and boost guides illustrate one specific engine each. Their matching car lists cover all the layouts that use that intake system.

Choose Assembled, Cutaway or Exploded. Drag the model or use the arrow keys and press Home to reset. The motion is slowed to 1/120 speed. A four-stroke engine with all cylinders active averages `rpm × cylinders / 120` power strokes per second. The illustrated range ends at a reference power setting for each car. It does not indicate a rev limiter. The component dimensions, turbine speeds and firing sequences are illustrative.

The cylinder lesson has its own slower clock. Pause it, scrub through two turns, or choose another piston to see its stroke at the same crankshaft position. Row and piston numbers refer to the illustration. Reduced motion starts both animations paused. Without WebGL 2, the guide displays a local render and keeps the interactive cylinder lesson. With JavaScript disabled the illustration, labelled section, explanations, sources and matching cars remain available. The standalone V12 study at `/engine` is separate.

Reference cars, captions, photography keys and sources are in `catalogue/engine_stories.json`. The model geometry starts in `static/engine/guide-spec.js`. For a new story, select a car that matches the guide filters, use one of its credited photos, and check the crankshaft and cylinder motion. To regenerate local WebP previews from the models, run `python tests/render_engine_posters.py` with Playwright and WebGL 2. Append a space-separated list of guide slugs to update a subset. Render still runs the app without a frontend build step.

### Comparing engines in My Garage

Members can compare any two of the 14 guides, giving 91 distinct pairings. No saved cars are required. Open **Compare engines** from My Garage to start with the Bugatti Chiron W16 and Porsche 911 GT3 flat-six, or start from any public guide to put its engine on the left. Signing in or creating an account preserves the selection.

Choose either car name to change engines. Use **Swap engines** to switch sides. The URL records both choices, so you can bookmark a pair such as `/garage/compare-engines?left=na-v12&right=twin-turbo-v12` for the Ferrari 812 Superfast and Aston Martin Vanquish. Changing the view or speed only affects the current page.

Choose Assembled, Cutaway or Exploded. Drag either engine, use the arrow keys, or unlink rotation to turn them independently. The shared speed ranges from 800 rpm to the lower reference power setting of the two engines. At 3,000 rpm the W16 averages 400 power strokes per second and the flat-six averages 150. Each peak in the trace represents one power stroke during a single revolution.

Scrubbing the 720° crankshaft control pauses both models and updates the colour of each cylinder in the diagrams. Reduced motion starts paused. Without WebGL 2, all three views use rendered images and the rate controls and cylinder diagrams still work. Without JavaScript, choose two different engines from the menus and select **Compare** to see the assembled models and figures at 3,000 rpm.

Run `python tests/engine_comparison_browser_review.py` with Playwright and Chromium for a local member-session check. Use `python tests/render_engine_posters.py --comparison` to regenerate the 28 Cutaway and Exploded WebP images.

## Exploring the catalogue

For guests, **Save to garage** opens **Log in**. Both **Log in** and **Sign up** return you to the same car or filtered page so you can save the car there.

All 24 cars have their own cover, chapter navigation, animated figures and a full-screen photo viewer. Swipe, use the arrow keys or zoom in to explore. The Ferrari 812 Superfast and Lamborghini Revuelto each have six photos. Each of the other 22 has four. Reduced motion is supported, and gallery links still open JPEGs without JavaScript.

The Revuelto diagram highlights its V12, front motors, rear motor and battery. On the 22 newer pages you can select the engine, gearbox or driven wheels. Try the rear-engined [911 GT3](https://nav12.onrender.com/cars/porsche-911-gt3) and the three-seat [McLaren F1](https://nav12.onrender.com/cars/mclaren-f1). All the explanations are available without JavaScript. Members can use the comparison shortcut to save the car and open My Garage with it preselected. The Ferrari 812 keeps its original photographic engine study.

The 22 model stories in `catalogue/model_stories.json` pair each chapter with a photograph from the model’s own gallery and link to additional sources. The `roof` and `lines` paths use a 300 × 80 view box. Each cover mask is drawn on a 300 × 200 grid and scales with the first photo. The interactive illustrations use `model_layouts.py` for component placement. They show the arrangement of parts at a readable scale. Keep the special Ferrari and Lamborghini templates in `FEATURE_TEMPLATES` separate from these records. A future model without a story uses the basic car page.

Catalogue cards load their second angle on hover or keyboard focus.

All 12 brand pages at `/brands/<slug>` have distinct covers, typography and colours. Each pairs five sourced milestones with a verified quote, interactive powertrain illustrations and two model galleries. Select a year with the arrow keys, swipe a photograph or link to a milestone like `/brands/porsche#year-1972`. Both engineering layouts and all five milestones are readable without JavaScript. Motion respects the visitor’s reduced-motion preference.

The stories in `catalogue/brand_stories.json` supply the cover, dates, sources and engine positions. The diagrams use the catalogue’s engine layouts and driven wheels. They illustrate the arrangement of components and are not to scale. Future brands without a story use the standard page.

Sources, creators, licences and editing notes for 100 model photographs and 38 brand history photographs are stored in `catalogue/assets.json` and published at `/collection/credits`. The responsive WebP files and JPEG fallbacks are served locally. Check the individual CC BY, CC BY-SA or CC0 terms before reusing an image. The Inter font licence is included in `static/collection/fonts`.

## My Garage and favourites

**My Garage**, **Dashboard**, and **Account Security** require an account. Signed-in members can save or remove cars from catalogue cards and individual car pages, then open **My Garage** from the header.

My Garage opens on the member’s #1 car. Swipe the stage, use the arrows, or choose a thumbnail to preview another car without changing its rank. **Make my dream car** moves it to first place. Drag the grip to reorder cars, use the grip’s arrow keys, or open **Specs & ranking** and select a position. The native ranking, removal and comparison forms also work without JavaScript. Reduced motion disables the animated transitions.

All 24 cars have individual showroom treatments. Each entry in `catalogue/showrooms.json` pairs a credited photo with its SVG outline, framing, shadow direction, palette and optional light pattern. The outline and crop use the photo’s coordinate system, while light patterns use a 1000 × 400 backdrop. The stage, reflection and ranking card share one image. Only the first car starts at full resolution. Other saved cars start at 480 px and load their larger image when selected. The photography credits at `/collection/credits` identify the adapted photographs and their licences.

The garage derives statistics from saved cars, preserves published top-speed bounds and only names a favourite brand when there is a single leader. If both cars in a pair have exact 3D reference models, **Compare engines** opens that pair.

### Driver’s Lounge

The member dashboard at `/dashboard` uses the first-ranked car for its lighting, performance figures and engine guide. Select the crown on another podium car to make it your number one. The engineering spotlight switches between assembled and exploded illustrations and names the reference model when it differs from your car.

New members get a three-car shortlist. As you save cars, the dashboard shows garage statistics, suggests up to three unsaved cars with reasons and offers a duel between two saved cars. A complete garage gets a collection-complete message. The daily quotation favours the most represented marque, with ranking breaking ties. All selections use the existing garage and catalogue. The dashboard records no browsing history and needs no database migration.

Run `python tests/dashboard_browser_review.py` with Playwright and Chromium to check all 24 cars, ranking, saving, engine views, duels and navigation without JavaScript. Set `CHROMIUM_PATH` to override the browser executable.

### The Duel

Select 2–4 saved cars in My Garage and choose **Compare cars**. The Duel (`/garage/compare`) supports all 24 cars. **Edit cars** changes the lineup without changing favourites or rankings. Every request checks that the signed-in member has saved each distinct car.

- **Performance** compares published power, torque, 0–100 km/h time and top speed. Bars scale to the largest figure in each row. A leading `>` denotes a lower bound.
- **0–100 km/h** lets you start, pause, replay and scrub a timer. Each line shows elapsed time divided by the car’s published time. Unverified times are excluded. The timer makes no assumptions about intermediate speeds or distances.
- **Engineering** shows the engine position, transmission and driven wheels alongside the illustrated layouts from the brand pages.
- **Full specs** preserves the reference variants, output notes and source links. All four sections remain readable without JavaScript.

Run `python tests/garage_browser_review.py` and `python tests/duel_browser_review.py` with Playwright and Chromium to check both pages using disposable local accounts. Set `CHROMIUM_PATH` to override the browser executable.

Favourites and ranks are stored in `garage_favourites` in the same database as accounts: Neon PostgreSQL in production, SQLite for local development. Startup creates this additional table automatically using the existing `DATABASE_URL`; no installer or Excel workbook is needed. Existing accounts and password hashes remain intact. Favourites saved by the old local Excel installer are not imported automatically.

The public front page (`/`) showcases featured cars, the V12 engine study, and a daily verified automotive quote, with **Log in** and **Sign up** controls in the top-right navigation and a full primary-sourced archive at `/quotes`. Login and signup share a split-screen automotive showcase with a Log in / Sign up tab switch; login uses a headlight password toggle and signup has a Show/Hide control. New accounts are signed in immediately upon signup, and protected links return members to the page they requested after signing in.

## Local development

Use Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. A private development database is created at data/nav12.sqlite3. Test signup, login, and logout. Development accounts are separate from Neon unless you explicitly set DATABASE_URL.

## Deploy on Render with Neon

1. Create a Neon project named nav12 on the Free plan. Choose AWS Singapore so the database is near the Render service.
2. In Neon, select Connect, the production branch, and the database (usually neondb). Use the pooled connection URL, including its sslmode and channel_binding parameters. Copy only the URL, without a psql command. This URL contains a password: keep it out of GitHub, screenshots, logs, and chat.
3. In Render, create a Web Service from kaveeshsinha/nav12, branch main. Select Python, Singapore, and the Free instance. Leave Root Directory blank.
4. Build command: pip install -r requirements.txt
5. Start command:

```bash
gunicorn --workers 1 --threads 1 --bind 0.0.0.0:$PORT --timeout 60 --access-logfile - --error-logfile - app:app
```

6. Add these environment variables in Render's private settings:

| Name | Value |
|---|---|
| APP_ENV | production |
| DATABASE_URL | Paste the full pooled Neon PostgreSQL URL |
| SECRET_KEY | A private random value of at least 32 characters |

Generate SECRET_KEY locally with python -c "import secrets; print(secrets.token_hex(32))" and paste the result only in Render. Keep the value stable across deployments. Render supplies PORT. DATA_DIR is unnecessary in production.

7. Set Health Check Path to /healthz and deploy. Startup creates the users and garage_favourites tables if absent; it never drops or empties an existing table. Production refuses to start without an external PostgreSQL DATABASE_URL.
8. Open the HTTPS onrender.com address supplied by Render. Register a test account, log in and out, redeploy, and verify the same account can still log in. Neon holds the accounts outside Render's temporary filesystem.

Alternatively, use the included render.yaml Blueprint. It selects the Free instance, prompts for DATABASE_URL, and generates SECRET_KEY. Do not create a Render Postgres service: this setup uses the existing Neon database.

Render's Free instance sleeps after inactivity, so the next visitor can see a startup delay. Both services have Free-plan usage limits. The old avada.pythonanywhere.com site is separate and is not changed by this deployment.

## Existing accounts from Excel

Old accounts are not transferred automatically. Obtain a current private backup of the old users.xlsx from the old server when account access is restored. An older downloaded workbook contains only the accounts present when it was copied.

Run the importer in a private environment with DATABASE_URL set to the destination database:

```bash
python import_users.py /private/path/users.xlsx
python import_users.py /private/path/users.xlsx --apply
```

The first command previews counts without changing accounts. The second imports them in one transaction. Existing Werkzeug password hashes are copied unchanged so users keep their passwords. Plaintext passwords, malformed rows, and duplicate usernames are rejected. An existing identical account is skipped; a different existing hash aborts the import rather than replacing that account. The workbook is never modified. Do not upload it to GitHub or place it in static/.

## Password recovery

Login includes **Forgot password?**. Signed-in users can open **Account security** to add a recovery email (current password required), confirm the verification link, or change their password. Recovery is available only after an address has been verified. Signup and existing usernames remain unchanged.

Reset links are single-use and expire after 30 minutes; verification links expire after 24 hours. Password changes, recovery and successful email verification sign out old sessions on their next request. Users must log in once again after installing this update. Recovery state is stored in the new `account_security` table in the same Neon/PostgreSQL database, or in the existing local SQLite database during development. Startup adds the table without changing existing account or garage rows.

Email delivery requires Resend or SMTP settings. See [PASSWORD-RECOVERY.md](PASSWORD-RECOVERY.md) for configuration, behavior and verification. Change-password works before email delivery is configured.

## Administrator password reset

With the same DATABASE_URL configured:

```bash
python reset_password.py
```

The tool asks for the username and a hidden, confirmed new password. It changes only an existing account; no credentials are embedded in source.

## Operating behavior

- Usernames are case-insensitive, 3–30 ASCII letters/digits/underscores; passwords are case-sensitive, 8–128 characters.
- The users table stores username, a unique normalized username_key, password_hash, created_at, and id. Passwords are salted Werkzeug hashes, never plaintext.
- Bound SQL parameters and a database uniqueness constraint protect account queries and duplicate registrations. Write transactions serialize the registration cap and imports. MAX_USERS defaults to 1000 and can be adjusted deliberately.
- Production requires TLS, a stable signing key, Secure/HttpOnly/SameSite cookies, CSRF checks, and HTTPS. Database errors produce a generic 503 page without credentials or SQL parameters.
- Keep one Gunicorn worker/thread: the existing in-memory auth rate limiter is designed for one process. PostgreSQL itself handles persistent account data.
- Login and signup are limited per visitor address (30/minute) and per username (10/minute). There is no site-wide cap, so one client cannot lock every member out. Login shows the same "Invalid username or password." message for unknown usernames and wrong passwords.
- Behind Render's proxy every request arrives from a shared proxy address, so production reads the visitor address from the `True-Client-IP` header that Render's edge sets. Override with `CLIENT_IP_HEADER` (for example `CF-Connecting-IP`), or set `CLIENT_IP_HEADER=none` on hosts without a trusted edge to use the socket address only. Development ignores forwarded headers unless `CLIENT_IP_HEADER` is set.
- /healthz checks the application process without continually querying Neon, allowing idle database compute to sleep.
- Follow the providers' backup, recovery, billing, and usage controls. Automatic table creation supports this initial schema; future schema changes should use reviewed migrations.

## Verification

```bash
python -m unittest discover -s tests -v
find static -type f -name '*.js' -print0 | xargs -0 -n1 node --check
node tests/engine_mechanism.mjs
node tests/cockpit_model.js
```

For the mechanism checks, use Node 22.7 or newer. To check the interactive guides, install Playwright and Chromium in a development environment. With the local server running, use `NAV12_TEST_URL=http://127.0.0.1:5000 python tests/engine_guides_browser_review.py`. Set `CHROMIUM_PATH` to use a local Chromium executable. This review exercises the desktop and phone layouts, reduced motion, the RPM slider, stroke selection and both fallback views.

Tests use disposable development databases and synthetic credentials. They never use DATABASE_URL from your normal environment. NAV12_TEST_DATABASE_URL is an optional explicit override for a disposable PostgreSQL test database only.

## Source layout

app.py contains Flask routes and session/CSRF behavior; accounts.py contains database transactions; recovery.py and recovery_store.py handle verified email and password recovery; mailer.py provides Resend/SMTP delivery; garage.py handles member favourites, rankings and comparisons; collection.py and catalogue/ provide automotive content; templates/ and static/ provide the UI; import_users.py is a private one-time Excel migration tool. openpyxl remains a dependency only for that importer.

COLLECTION-UPDATE.md, NAVIGATION-UPDATE.md, and docs/ record the earlier UI work; their older Excel storage references are historical. Use this README for current deployment and storage configuration.

Official documentation: https://render.com/docs/deploy-flask, https://render.com/docs/free, https://neon.com/docs/connect/connect-from-any-app, https://neon.com/docs/connect/connection-pooling.
