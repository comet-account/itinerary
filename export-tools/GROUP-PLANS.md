# Group-aware Japan 2027 source and static export (local only)

No generated share output is included here. Publication and real share-token access are separate authorized operations.

## Reproduce

The source app remains `/home/comet/itinerary`; do not initialize Git or stage the parent home directory. `group-plans.patch` applies to the exporter immediately after the existing fieldguide/public-JSON changes. Check its context before applying; it is already applied in the local app.

```sh
# Substitute an appropriate baseline app; do not apply twice to the current app.
# Explicit --directory avoids treating the parent home Git repo as the source.
git apply --check --unsafe-paths --directory=/path/to/baseline-app /path/to/export-tools/group-plans.patch
git apply --unsafe-paths --directory=/path/to/baseline-app /path/to/export-tools/group-plans.patch
# Optional repair of old source-dependent count/removed-coffee expectations:
git apply --check --unsafe-paths --directory=/path/to/baseline-app /path/to/export-tools/group-legacy-tests.patch
git apply --unsafe-paths --directory=/path/to/baseline-app /path/to/export-tools/group-legacy-tests.patch
```

`test_group_itinerary.py`, `group_browser_checks.js` and `fixtures/group-preservation.json` mirror the local app tests. The preservation fixture is a SHA-256 receipt of the entire pre-group `visits` array and its captured count, **not a replacement trip**. It compares every original field while allowing only the newly added participant/attendance fields.

## Source schema

`data/trips.json` adds `groupPlan: {version: 1, travelers: [travelerId], arrivalGroups, milestones}` to Japan 2027 and expands `startDate` to `2027-01-30` (end remains `2027-02-08`). Existing visits are unchanged except:

- `participants: ["james" | "dave" | "guni" | "dan" | "con"]`
- `attendance: "individual-plan" | "core-plan-verify-attendance"`

Arrival groups: `{participants, departureDate, arrivalDate}`. Dates are ISO calendar dates, not invented flight times. James's original timed flights remain authoritative.

Milestones: `{date, kind, participants, timePrecision: "date-only", placeRef?}`. `kind` is a curated vocabulary: `depart-chicago`, `depart-home`, `arrive-japan`, `richmond-stay`, `richmond-checkout`, `shiodome-base`, `nakano-tentative`, `friends-flexible`, `conditional-rejoin`, `kamakura-day-trip`. Presentation titles are generated from this vocabulary; arbitrary event notes, titles, flight objects, contacts and booking fields are never serialized.

Facts: Dave/Guni depart Jan 30, arrive Jan 31, Richmond Jan 31–Feb 2. All four friends are based at Mitsui Garden Hotel Shiodome Italia-gai from Feb 2; James joins Feb 3. Dan/Con depart Feb 1, arrive Feb 2. Dan-only tentative Nakano Feb 3 daytime, optional companions unconfirmed; evening hotel rejoin conditional on James's actual arrival. Feb 6 retains James's Mito route and adds a date-only four-person Kamakura plan, route/times TBD. Feb 2 and pre-hotel Feb 3 air/airport travel plus Feb 6 Mito are James's individual plan. From the Feb 3 20:00 hotel arrival onward the core schedule is aligned for all five, including Feb 8 daytime through luggage pickup; Feb 8 airport transfer and flight remain James-only because friends’ flight details are unknown. Shared means the group plan, not confirmation of five attendees or ticket quantities.

## Public schema version 2

Unchanged top-level fields: `schemaVersion`, `version`, `name`, `startDate`, `endDate`, `stops`, `restaurants`. Add **only** `groupPlan` for a non-excluded group plan. Non-group trips remain schema version 1.

Each stop additionally exposes `participants` (recognized IDs only) and `attendance` (derived enum, never source free text).

Public `groupPlan` allowlist:

- `version: 1`
- `travelers: [{id, name}]` (fixed recognized IDs and display names)
- `attendancePolicy` (fixed explanatory text)
- `arrivalGroups: [{participants, departureDate, arrivalDate}]`
- `milestones: [{date, kind, participants, timePrecision: "date-only", title, venue?}]`

`title` is a fixed enum-derived string. Optional `venue` is resolved through the saved place and uses only existing `name/category/address/googleMapsUrl` fields. `placeRef` itself is not public. Existing private/hidden/published exclusions apply to the plan, arrival groups, milestones and referenced venues. Unknown kinds, unknown participants and invalid/out-of-range dates are excluded. `version` remains a deterministic hash over all public fields. No new arbitrary notes, activity, booking, contact, token, credential, photo or flight metadata fields are admitted.

## UI / behavior

Warm ivory/forest-green phone layout; all ten dates render even without timed visits. Arrival overview and date-only context stay separate from stops. Everyone / James / Dave + Guni / Dan + Con filter uses participant overlap (Dan-only Nakano stays explicitly Dan-only even in the Dan + Con view). Together days render once; differing participant schedules have labeled lanes. No fake midnight visits, routing or tickets are created for date-only plans.

Planned-leg origins reset per day and participant lane. Primary Maps navigation still omits origin. Parallel Everyone view suppresses the single global next-up card; select a group for its timed stops. Empty groups show a truthful TBD message. Existing photos, day carousel/arrows/swipe logic, Maps, AI-copy text and user-triggered offline day summary remain; offline/AI text includes relevant group context. Offline download contains the selected day's complete group context, not a claim of a fully cached app.

## Validation

```sh
python3 -B -m unittest discover -s /home/comet/itinerary/tests -p 'test_group_itinerary.py'
python3 -B -m unittest discover -s /home/comet/itinerary/tests -p 'test_export_share.py'
python3 -B -m unittest discover -s /home/comet/itinerary/tests -p 'test_public_itinerary_json.py'
python3 -B -m unittest discover -s /home/comet/itinerary/tests -p 'test_restaurant_photos.py'
python3 -B -m unittest discover -s /home/comet/itinerary/tests -p 'test_import_tabelog_place.py'
ITINERARY_APP=/home/comet/itinerary python3 -B export-tools/test_group_itinerary.py
ITINERARY_APP=/home/comet/itinerary python3 -B export-tools/test_public_itinerary_json.py
```

Open a **scratch** export in a browser and evaluate `group_browser_checks.js` at 320, 390 and desktop widths. It exercises all 10 dates × 4 selectors, unique anchors, no horizontal overflow, participant exclusion, parallel next-up handling, combined shared schedule, offline/AI context and Planning view. Use only a disposable fixture token for unlock testing. Do not read real share state or replace generated Pages files during local QA.
