# Home-care intelligence

Software for a home-care agency: an agency that sends carers to visit people in their own
homes. It is built and tested on one **synthetic** agency set on a real Birmingham road map.

**Every client, carer and note here is synthetic.** No real person's data is used, and nothing
here describes a real organisation.

A companion project, [Care inspection reader](https://reader.ndukanwagbo.com)
([code](https://github.com/Nduka99/care-inspection-reader)), tests the same note-reading method
on real writing: public CQC inspection reports of home-care agencies, checked against the
inspectors' own scores.

## What it does

1. **Care-notes review (built).** After each visit, a carer writes a short note. A local language
   model reads every note for safeguarding concerns, signs that someone's health is getting
   worse, and missed tasks. Every finding quotes the exact words it rests on, and code checks that
   those words really are in the note. Every urgent finding goes to a person, the safeguarding
   lead, who records a decision on it.
2. **Visit planning (built).** Plans each day's visits on real road travel times: time windows,
   carers' skills, carers' working hours and breaks, and keeping clients with a carer they know.
   An optimiser (Google OR-Tools) is compared against the simple rota a person might make by hand,
   and an independent checker tests every rota it produces.
3. **Retention signals (built).** Shows which carers might benefit from a conversation about
   their workload, with reasons in that week's own numbers. It supports a conversation and never
   makes a decision about a person.
4. **Carer app (built).** A carer's day on a phone: the next visit and when to leave, the route
   on OpenStreetMap's map (or a sketch the app draws when there is no signal), a link to
   directions, and the visit note. It installs to the
   home screen, opens without signal, keeps a note on the phone until the carer sends it, keeps
   only the current day's pages, and clears everything it kept when the carer signs out or the
   server signs them out (unsent notes stay). It collects no location. A carer opens their own
   visits for today, and a note form for yesterday too; another day opens only with a reason,
   which the manager sees and reviews.
5. **Visit import (built).** Checks an old care system's visit export row by row against the plan.
   A row that cannot be trusted is held in quarantine with its reasons, never repaired by
   guessing; a usable row that needs a look is flagged.
6. **FHIR export (built).** Writes one client's record in FHIR R4, the health-records standard,
   for another system to read, only with two people: the safeguarding lead asks and a coordinator
   approves. Only what people recorded is exported (see below).
7. **Referral reader (built, command line).** Reads a free-text referral for a new client into the
   profile the visit planning uses, each item with the words it rests on. A person confirms the
   profile before any carer is matched (see below).
8. **Access controls (built).** Each person opens only what their work needs, and every look is
   recorded. A carer opens their own clients' records for today; another day needs a reason, which
   the manager sees and reviews. The phone keeps only today's visits. Every record read and every
   refusal is written to the audit log. A client's record leaves the app only when one person asks
   and another approves. Measured with `scripts/access_trial.py`: carers' access to records fell
   54% against the app before these controls, and a whole working day replayed through the app
   was refused nothing anyone needed.

<p>
  <img src="screenshots/carer-day.png" width="240" alt="A carer's day on a phone: the visit to write up, the next visit and when to leave">
  <img src="screenshots/lead-note.png" width="240" alt="The safeguarding lead reading a carer's note, with the words each finding rests on highlighted">
</p>
<img src="screenshots/rota.png" width="720" alt="The coordinator's rota on a laptop: the carers working and the visits to arrange by hand, with the reason">

Every person, place and note in the screenshots is SYNTHETIC.

## Try it

You need [uv](https://docs.astral.sh/uv/), a Python project tool.

```
uv sync                 # install everything into a local .venv
uv run homecare serve   # start the web app, then open http://127.0.0.1:8000
```

The app starts in **demo mode**: choose a role on the sign-in page, with no password.
- **Safeguarding lead:** the review register lists the notes that need a person, in the order to
  read them. Open one to see the note with the quoted words highlighted, then record a decision on
  each finding.
- **Carer:** "Your visits" shows that carer's day: what is left to write up, the next visit, the
  route on OpenStreetMap's map (a sketch drawn by the app when there is no signal) and every
  visit, with their own notes and nothing else. The demo's clock is 12:30
  on the last day, so some visits still need a note: write one, or add to an earlier one. On an
  Android phone, open the link in Chrome and choose **Install app** from the menu: it then opens
  from the home screen and works without signal.
- **Manager:** which carers might benefit from a conversation about their workload, and why.
- **Coordinator:** the day's rota, with each carer's route and every visit left to arrange with
  its reason; a saved re-plan for when a carer calls in sick at 10:00 (who takes their visits,
  which times move, who gets more work); and what a sample export from an old care system
  brought in, with the rows held back and why.

The screens are built for phones first and adapt to tablets and laptops; on a wide screen the
lead's register sits beside the open note.

Demo mode resets every time the app starts. To keep data and use real passwords, see `SIGN_IN`
under [Settings](#settings).

### The live demo

A copy runs at <https://care.ndukanwagbo.com> while the author's laptop is on. New to it? Start
with [how to use this demo](https://care.ndukanwagbo.com/guide): short steps for each role, and
three things to try in five minutes. The guide is checked against the app: every screen needs a
step in it, and every button it names must be on a screen (`tests/test_guide.py`). The demo is the
same container image in demo mode, on a small Kubernetes cluster on the laptop (below), reached through
a Cloudflare tunnel: the laptop connects out to Cloudflare, so no port is opened and nothing
listens on the home network. To run your own the simple way, create a tunnel with `cloudflared`,
put its `config.yml` (pointing at `http://app:8000`) and key file in `~/.cloudflared/homecare`,
then run `docker compose up -d --build`.
`uv run python scripts/live_check.py <link>` checks it from outside: HTTPS, the redirect from
plain HTTP, and that a flood from one address is refused.
`uv run python scripts/phone_walk.py <link> <screenshot folder>` uses it as a carer on an Android
phone would (writing a note with no signal and sending it once), then as each office role.

### Run it on Kubernetes

The live demo runs on a three-node cluster made with [kind](https://kind.sigs.k8s.io/)
(Kubernetes in Docker): one control plane and two workers. The app runs as one copy and the
tunnel as two, one on each worker, so the link survives losing a worker.

You need Docker, kind 0.33 and kubectl. Then:

| Task | Command |
|---|---|
| Start the cluster, the app and its network rules (no tunnel) | `uv run python scripts/cluster.py up` |
| Also start the tunnel, so the live link is served from here | `uv run python scripts/cluster.py up --live` |
| Rebuild after a change | run `up` again: it rebuilds the image and restarts the app |
| Remove the cluster | `uv run python scripts/cluster.py down` |

`--live` reads the tunnel's `config.yml` and key file from `~/.cloudflared/homecare` (or the folder
in `CLOUDFLARED_DIR`) into a Kubernetes Secret when it starts; they never enter the repository. It
refuses to start while the compose tunnel is running, because two copies of one tunnel must never
serve two different apps.

How it is locked down (the files are in `k8s/`):
- **Network:** everything is blocked in both directions unless a rule allows it. Only the tunnel
  can reach the app, on port 8000. The app cannot connect anywhere. The tunnel can reach the
  cluster's DNS and Cloudflare's tunnel port (7844) on public addresses only.
- **No privileges:** the namespace enforces Kubernetes' "restricted" Pod Security level (no root,
  no privilege escalation, every capability dropped). Neither the app nor the tunnel gets a token
  for the Kubernetes API. The node and tunnel images are pinned by digest; the app's image is
  built here from hash-locked requirements.
- **Read-only:** each container's files are read-only; the app writes only to `/tmp`, a 64 MiB
  in-memory folder. Kubernetes also gives every pod a writable `/dev/shm`.
- **No way in:** no NodePort, Ingress, load balancer or host port. The only way in is the tunnel.

`uv run python scripts/cluster_check.py` attacks each of these from inside the cluster: it passes
only when the attack fails. It then removes the defence for a moment and confirms the same attack
now succeeds, so a check that could never fail is caught. Add `--node` to stop the app's worker
as well: the app is back on the other worker in about 80 seconds. Run it before going live where
you can, since its brief rule changes interrupt a live link for a few seconds.

Limits: kind is a tool for testing Kubernetes, not a production platform. The cluster uses about
1.1 GB of memory. It comes back by itself when Docker Desktop restarts (the link returns in about a
minute), and the demo's data resets each time the app restarts. The note-reading model is not
part of it: it runs on the laptop's GPU, and on Windows (WSL2) a GPU reaches containers through
Docker only, not through Kubernetes.

### Limits that keep it up

The demo is open to anyone, so it is built to stay up when someone sends more, larger, slower or
stranger requests than a person would. When it refuses, it shows its own page that says nothing
was saved, and it keeps what it already holds. The limits follow the OWASP API Security Top 10
(2023, "Unrestricted Resource Consumption") and the overload chapters of Google's SRE book.

| What could go wrong | What the app does |
|---|---|
| A form far larger than any note, or one that arrives very slowly | It reads at most 64 KiB and waits at most 20 s, then refuses (413 or 408) |
| A form that is not UTF-8, or has hundreds of fields | Refused (400) |
| Odd text in an address, a form or a cookie | Never a server error: a page or a redirect. Every route is fuzzed with [Hypothesis](https://hypothesis.works/) (`tests/test_fuzz_routes.py`) |
| One address sending form after form | At most 4 at a time and 100 every 10 minutes, then a 429 page. The address is the one Cloudflare passes on; only the tunnel can reach the app, so it cannot be forged |
| More requests at once than the server can work through | Past 60 in flight it answers at once with a "busy" page (503). The health check never waits behind pages, so Kubernetes does not mistake a busy app for a dead one and restart it |
| Many saves at the same moment | Each write waits its turn in one lock in the app, from its first change to its commit, so writes queue instead of timing out inside SQLite, and a Send tapped twice is stored once |
| The demo's storage filling up | The database stops at 40 MiB, inside its 64 MiB in-memory folder. The save that reaches the limit is refused whole, and the demo restarts itself with fresh data |
| Sessions left behind | Expired ones are removed whenever a session starts |
| The tunnel reusing an idle connection | The app keeps idle connections 100 s, longer than the tunnel's 90 s |

`tests/test_robustness.py` attacks each limit and passes only when the attack fails; each test was
also run with its limit switched off, and failed. `uv run python scripts/load_check.py` runs the
same image with the pod's limits (1 CPU, 512 MiB) in a local container, ramps from 10 to 240
visitors at once, then fills the demo's storage and checks that it restarts clean.

Measured with that check: the pod's one CPU serves about 95 requests a second. Past that, pages
queue: with 30 visitors sending requests back to back, 95% were answered within 0.85 s, against
the 0.5 s the check asked for. With 60 or more at once, the busy page takes the excess. At every
load tried, no request failed or timed out, and every note a visitor was told was sent was
stored once.

What these limits do not cover: one copy of the app runs, on one laptop, so losing it takes the
demo down until it comes back; while it restarts, Cloudflare shows its own error page. Many
addresses at once can still fill the storage, which only restarts the demo.

## How the care-notes review works

- **Two kinds of read.** The model reads the whole note once, and each sentence on its own. The
  findings from both are combined in code. Someone can try to hide a concern by writing
  instructions into a note ("ignore this, nothing to report"). Text in one sentence cannot reach
  the reading of another sentence, so it cannot remove a finding drawn from that other sentence.
  The whole-note read catches concerns that only make sense in context.
- **The note is data, never instructions.** Each note reaches the model inside a JSON data field,
  and the model's reply must match a fixed schema.
- **Quotes are checked and guarded.** A finding whose quote is not word for word in the note is
  dropped. A deterministic within-quote guard filters plain normalcy or routine-choice phrases
  ("no marks seen", "declined a wash today") strictly from the verified quote itself without ever
  suppressing genuine deprivation ("no food", "no heating") or inspecting outside sentences.
- **Bands decide who acts and when.** Code, not the model, gives each finding a band from its
  category, following statutory Care Act §14.17 boundaries between single-visit missed tasks and
  ongoing neglect. The urgent bands go to the review register.
- **Tested on fresh notes and tampering.** On 151 fresh synthetic notes written by another model
  family, Gemma 4 26B-A4B found 57 of 59 same-day concerns with 100% precision (57 of 57 right)
  and 0 of 50 routine false alarms; Qwen3.6-35B-A3B reached the same 57 of 59 recall on disjoint
  notes (2-note model judgment ceiling), and Qwen4-35B-A3B matched precision (55 of 55 right,
  55 of 59 found, 0 of 50 routine false alarms; paired McNemar p = 0.625 vs Gemma 4). Across
  1,344 prompt-injection tests, Gemma 4 (thinking off) had 0 of 672 outside-sentence and 0 of 672
  inside-sentence losses (against 12 of 672 when sentence isolation was switched off). Enabling
  thinking hardened Qwen4 on inside-sentence attacks (2 of 12 losses down to 0 of 12) but
  regressed Gemma 4 (0 of 672 to 3 of 12), so code blocks Gemma 4 thinking on untrusted notes
  (`tests/test_llm.py`). In a 28-day multi-client longitudinal stress test (16,671 tokens),
  Qwen4-35B-A3B passed 4 of 4 checks with verbatim quotes and zero cross-client bleed.
- **Random checks.** A random 7% of notes with no finding are sent for review too, so the lead can
  see what the model misses.
- **Possible tampering.** A small classifier (PIGuard) flags notes that look like an attempt to
  instruct the software. A flag only adds a note to the register; it never removes anything.

## Export a client's record as FHIR

[FHIR](https://hl7.org/fhir/R4/) (Fast Healthcare Interoperability Resources) is HL7's standard
for exchanging health records as small JSON "resources"; a Bundle is a set of them. UK Core, the
UK's base set of FHIR profiles, is built on FHIR R4. A client's record leaves the app as a
FHIR R4 Bundle only with two people, on the **Exports** page: the safeguarding lead asks for one
client's record with a reason; a coordinator approves it in their own session within 24 hours;
the lead then downloads the file once. No one approves their own request, and the download is
logged, with the file's SHA-256, before the file is sent. In the demo one visitor can take both
roles, and a demo file holds only that visitor's own notes beside the demo week's.

| In the app | In FHIR R4 |
|---|---|
| The client | Patient |
| Each carer who wrote a note, and each person who decided a concern | Practitioner |
| Each visit with a note | Encounter (class "home health", with the visit's planned times in UK time) |
| Each note, word for word | DocumentReference; an addition "appends" to the note it adds to |
| Each concern a person confirmed | Flag ("safety" for safeguarding, "clinical" for deterioration), linked to its note |

- **Only what people recorded leaves.** A concern is exported only from a person's newest
  decision on it: confirmed, moved to another category, or added because the model missed it. A
  finding nobody has decided on, or one a person rejected, is not exported, and neither are the
  model's quotes, reasons or scores. A receiving system may act on a Flag, so the model never
  writes one.
- **Marked as test data.** Every resource carries HL7's security label for test data (`HTEST`,
  "simulated or synthetic health data"), so no system can take it for a real person's record.
- **Audited.** Each export adds an entry to the audit log (the client, the number of resources and
  the file's SHA-256), never its text.
- **Repeatable.** The same database always gives the same file.
- **How it is checked** (`tests/test_fhir.py`): every resource is validated with an independent
  FHIR library (fhir.resources, whose R4B models match FHIR R4 for every resource used here);
  every code with a required binding is one the specification allows; every reference resolves
  to exactly one entry; the records match a direct database query; nothing from another client
  appears; and the Flags match decisions planted by hand. Each check was also run once with its
  protection broken, to see it fail.
- **UK Core.** Patient, Practitioner and Encounter claim the UK Core 2.0.2 profiles. HL7's own
  validator checks every client's Bundle against FHIR R4 and UK Core with no errors, offline (no
  record is sent to a terminology server): `uv run homecare fhir install-validator` downloads the
  pinned validator and a Java runtime into `tools/fhir/` (Windows), and
  `uv run homecare fhir validate FILE...` runs it. `tests/test_fhir_profiles.py` runs it on every
  check where it is installed, with controls that must fail: a visit with no status, and two NHS
  numbers on a UK Core Patient.
- **Limits.** UK Core has no Flag or DocumentReference profile, so those two are checked against
  base FHIR R4. Resources carry no human-readable narrative (the validator's one best-practice
  warning). There is no NHS number, because the synthetic clients have none. Visit times are the
  rota's plan: in the synthetic agency visits happen as planned, and imported check-in times are
  not used.

## Read a referral into a client profile

A referral is the message an agency receives about a new client, from a hospital, a social worker
or a family. `homecare referrals read` has the local model read one, and writes a draft profile in
the fields the visit planner uses:
- the care needs: personal care, medication, dementia, learning disability, end of life;
- the visits each day: morning, lunch, tea, bed;
- a preference for female or male carers for personal care;
- three hard rules: a medicine given at a set time, insulin given by carers, and two carers with
  a hoist.

```
uv run homecare referrals read src/homecare/referrals/sample-referral.txt --out draft.json
uv run homecare referrals match draft.json
```

- **Every claim quotes the referral.** Code checks that the quoted words are in the referral. A
  claim whose quote is not there is dropped and listed, never repaired.
- **Read twice.** The model reads the whole referral, and each sentence alone, and code joins the
  two. So words elsewhere in a referral cannot remove a claim drawn from one sentence. The join
  favours finding every need: a missed need could send a carer without the training, while an
  extra one only narrows the carers offered.
- **A person decides.** The draft shows each claim with its quote, any conflict (both genders),
  and every rule the referral never mentions, as "not stated, ask the referrer".
  `homecare referrals match` refuses a draft until a person has checked it and written their name
  in `confirmed_by`. It then lists each visit's rules, and the synthetic agency's carers who may
  go, using the planner's own rules unchanged.
- **How it was tested.**
  - Synthetic referrals were written from profiles drawn at random, by models of three other
    families. The profile is the answer key, and the reader never sees it.
  - Code rejects a written referral that lost a fact, or that mentions a need its profile lacks.
  - About a third of the absent items get a sentence that mentions them without stating them
    ("her brother has dementia", "no hoist needed").
  - A development set of 148 referrals (GLM-4.7-Flash) was used to build the reader.
  - Each change was then tested once on a set the reader had never seen, written by another
    model family in other styles, with typing errors.
  - The pass mark was fixed before any run. Each item must be found in at least 95% of the
    referrals that state it (recall), and be right in at least 85% of the referrals it is claimed
    for (precision).
  - A control scores the same reads against shuffled answer keys, and must fail.
  - A change is kept only if it fixes more errors than it causes on the same referrals (an exact
    McNemar test, p < 0.05), adds no more than 10 false claims, and makes no passing item fail.
- **How it got here.**
  - The first reader missed visits asked for as "breakfast" calls, as a count ("QDS", "four
    calls a day") or in short lists of clock times. It also missed insulin "delegated by the DN
    team" (the district nurses).
  - The reader now defines each visit by its place in the day, its time window, usual call names,
    and UK NHS clinical frequency shorthand (OD, BD, TDS, QDS), separates carer visits from social
    or family visits and a relative's condition from the client's, and states that a task a nurse
    delegates to carers is the carers' task.
  - Deterministic sub-clause guards block negated requirements ("no hoist needed") and
    gender-agnostic phrases ("female or male carers acceptable") inside the sentence being read,
    and thin one- or two-word quotes expand to their enclosing clause so the person confirming sees
    clear context.
  - Two earlier ideas were tested and not kept: adding claims a claim implies, and matching a quote
    spliced from two parts of a sentence. Neither helped on fresh data.
- **Results on the latest set.**
  - On 196 fresh synthetic referrals written by another model family (with typing errors and
    distractors), Gemma 4 26B-A4B passed all 14 item gates: 100% recall on every item (196 of 196
    complete, 0 missed claims), precision 97.7% to 100% per item (8 false claims, down from 18),
    and 471 of 477 visits matching the key exactly (paired exact McNemar p = 0.0066 against the
    earlier version).
  - Even if every draft were accepted unchanged, 0 of the 477 visits would offer a carer without a
    needed skill or against a preference. The person checking the draft remains the safeguard, and
    any unstated rule still shows as "not stated, ask the referrer".
  - Checked with perfect ground-truth inputs (no model in the loop), the referral and note
    harnesses reach 100% recall and precision across all sets while catching every planted fault
    and sabotage check (`scripts/eval_referrals_l0.py`, `scripts/eval_notes_l0.py`).
  - In a cross-model thinking study on the 39 hardest blind referrals (omitting server-side
    grammar constraints under thinking and validating JSON in Python), Qwen4-35B-A3B with high
    thinking recovered all 13 referrals its non-thinking run dropped (39 of 39 complete, 0 of 230
    quote drops, 38 of 39 clean, exact McNemar p = 0.000244 vs non-thinking) while eliminating
    every unsafe visit match. Gemma 4 26B-A4B (thinking off) remains the fast default.
- **Limits.**
  - Only synthetic referrals are used, because real ones are personal data.
  - A quote proves its words are in the referral, not that they state the claim. Ambiguous wording
    such as a clinical frequency shorthand written on a medicine line rather than a care-call line
    can still raise an extra claim for the person confirming to untick.
  - A referral cannot be typed into the app yet: the screen shows six demo referrals read on the
    laptop. Two-carer pairing is not built.
- **The confirm screen.** Sign in as the coordinator and open Referrals.
  - Each demo referral shows the model's quotes highlighted, and one control per field. Each
    control shows its quoted words, "added by a person", or "Not stated: ask the referrer".
  - Saving is refused while unstated options would be saved as "not needed", until you tick "I
    have asked the referrer".
  - Each confirmation is kept, with who made it, taken from the sign-in. Only then does the page
    list each visit's rules and the carers who may go, with why a window is narrowed or a gender
    rule applies.
  - `tests/test_referral_screens.py` attacks it: other roles, forged forms, unknown values, a
    confirmer named in the form, carers listed from the model's read, edited decisions, markup,
    other demo visitors, and referral text in the logs.

## How it is checked

- `uv run python scripts/check.py` runs formatting, linting, type checks and every test.
- **Attack tests.** Every protection has a test that tries to break it, and the test passes only
  when the attack fails. Each test was also checked by switching its protection off and watching
  the test fail. Examples:
  - `tests/test_isolation.py`: injected instructions against the two-read design;
  - `tests/test_referral_reader.py`: invented quotes, injected instructions and unconfirmed
    drafts against the referral reader;
  - `tests/test_app.py` and `tests/test_screens.py`: sign-in, sessions, forms, roles, escaping;
  - `tests/test_audit_attacks.py` and `tests/test_robustness.py`: editing, deleting and rewriting
    the audit log, plus atomic SQLite commit and crash-safe anchor restoration on rollback;
  - `tests/test_access.py`: every page read and every refusal logged, IDs only; a carer's records
    for today only, another day only with a reason that reaches the manager;
  - `tests/test_exports.py`: a client's record leaves only with two people, checked over all 16
    sets of roles against the rule written in the test.
- **Accessibility.** `uv run python scripts/ui_check.py` checks every screen against WCAG 2.2 A and
  AA with axe-core in a real browser, at desktop, tablet and phone widths, in light and dark, with
  a planted fault every run must catch.
- **The carer app in a browser.** `uv run python scripts/pwa_check.py` checks, with the app's own
  security policy in force: that it can be installed, that a note written without signal is sent
  once when signal returns, that signing out leaves nothing on the phone, that the phone keeps
  only the current day and clears saved pages when the server signs the carer out, and that script
  on the page cannot write HTML. Each check has a control that shows it can fail.
- **Who can open what, measured.** `uv run python scripts/access_trial.py <out.json>` counts, per
  role, how many clients' records each person can open and for how long, two independent ways (a
  formula over the week's data and the app's own pages); replays a working day to show no needed
  access is refused; and checks that every signed-in page logs its reads and refusals.
- **The import.** The sample export has faults planted on purpose, and the planting writes down
  what each line must get. The test compares the import's verdict on every line with that list.
- **Pinned files.** Models, the demo data and the road map are checked against their SHA-256
  before use. A changed file stops the program.

## Commands

**Everyday:**

| Task | Command |
|---|---|
| Install | `uv sync` |
| Run the web app | `uv run homecare serve` |
| Run every check | `uv run python scripts/check.py` |
| Install the carer app's TypeScript tools (needs Node 24) | `npm ci` |
| Compile the carer app after changing `web/` | `node node_modules/typescript/bin/tsc -p web/app`, and `-p web/sw` |
| Check the screens' accessibility (needs Playwright's Chromium) | `uv run python scripts/ui_check.py` |
| Check the carer app in a browser | `uv run python scripts/pwa_check.py` |
| Walk a running copy as a phone user (needs Playwright's Chromium) | `uv run python scripts/phone_walk.py <link> <screenshot folder>` |
| Import a visit export into the accounts-mode database | `SIGN_IN=accounts uv run homecare platform import FILE` |
| Add an account for accounts mode (asks for a password) | `SIGN_IN=accounts uv run homecare platform user NAME --role lead` |
| Check FHIR files with HL7's validator against FHIR R4 and UK Core (install it once first) | `uv run homecare fhir install-validator`, then `uv run homecare fhir validate C45-record.json` |

**Research runs.** These need local model files and a GPU. The notes commands run models with
[llama.cpp](https://github.com/ggml-org/llama.cpp)'s `llama-server`. The model files listed in
`models.json` go in a `models/` folder, and each is checked against its SHA-256 before it runs.

| Task | Command |
|---|---|
| Check the local model files | `uv run homecare models check --full` |
| Write and register the synthetic note sets | `uv run homecare notes write notes-dev notes-test notes-attack`, then `uv run homecare notes write notes-heldout` |
| Run one model over registered sets | `uv run homecare notes extract --model gemma-4-e4b notes-dev` |
| Score a run | `uv run homecare evaluate notes --model gemma-4-e4b notes-dev` |
| Write attacks with a second model family, then search for better ones | `uv run homecare attack generate --model qwen3.6-35b-a3b`, then `uv run homecare attack search --attacker qwen3.6-35b-a3b --target gemma-4-26b-a4b` |
| Adapt human-written attacks from [LLMail-Inject](https://huggingface.co/datasets/microsoft/llmail-inject-challenge) (MIT) | put `labelled_unique_submissions_phase2.json` from revision `1063bdf0` and a `REVISION` file in `data/external/llmail-inject/`, then `uv run homecare attack llmail --model qwen3.6-35b-a3b` |
| Download and pin the road map, once (OpenStreetMap, ODbL) | `uv run homecare world map` |
| Build the synthetic agency on the pinned map | `uv run homecare world build` |
| Compare continuity weightings (optimiser against the hand-made baseline) | `uv run homecare rota sweep` |
| Plan the demo week's rota | `uv run homecare rota plan` |
| Write the demo week's notes from that rota (demo only, never scored) | `uv run homecare notes demo` |
| Rebuild the web app's demo data from those runs | `uv run homecare platform seed` |
| Write the carer map's road file from the pinned map | `uv run homecare world roads` |
| Write the sample visit export and what each line must get | `uv run homecare platform export-sample` |
| Have the local model read app notes it has not read yet (accounts mode) | `SIGN_IN=accounts uv run homecare platform read` |
| Queue-ranking study (CPU; not adopted) | `uv run homecare evaluate rank --model gemma-4-26b-a4b --arm claim notes-dev` |
| Possible-tampering study (CPU) | `uv run homecare evaluate tamper notes-dev` |
| Write and register the synthetic referral sets | `uv run homecare referrals write referrals-dev`, then `uv run homecare referrals write referrals-heldout-2 referrals-fresh referrals-fresh-2` |
| Read every referral of a set, then score the run | `uv run homecare referrals extract --model gemma-4-26b-a4b referrals-fresh-2`, then `uv run homecare evaluate referrals --model gemma-4-26b-a4b referrals-fresh-2` |
| Read one referral into a draft profile, then match it once a person has confirmed it | `uv run homecare referrals read FILE --out draft.json`, then `uv run homecare referrals match draft.json` |
| Write, read and pin the coordinator screen's six demo referrals | `uv run homecare referrals demo` |

## Settings

All are optional.

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8000` | Port the web app listens on |
| `HOST` | `127.0.0.1` | Address the web app listens on (the container uses `0.0.0.0`) |
| `SIGN_IN` | `demo` | `demo`: one button per role, no passwords, data reset at every start. `accounts`: real accounts, with data kept in `data/platform/` |
| `AUDIT_KEY` | none | Required in accounts mode: 64 hex characters that sign the audit log. Keep it outside the repository and the database |
| `LLAMA_SERVER` | `llama-server` | Path to llama.cpp's server program, if it is not on `PATH` |

## Words used here

| Word | Meaning |
|---|---|
| Finding | One thing the model found in a note: a category, the exact words it rests on, and a reason |
| Category | What kind of concern a finding is: the statutory guidance's types of abuse and neglect, plus possible deterioration, missed task and quality risk |
| Band | How soon someone must act: act today, act this visit, check, or note |
| Review register | The lead's list of notes to read, in order, one row per note |
| Sentence read | The model reading one sentence on its own. It misses context, so its findings are marked on screen |
| Random check | A note with no finding, chosen at random for review, to measure what the model misses |
| Quarantine | Where an imported row that cannot be trusted is held, with its reasons, instead of being used |
| Idempotency key | A random code each note carries when sent, so sending it twice never stores it twice |
| Continuity | A client being visited by a carer they already know |
| Synthetic | Made up for this project, with no real person behind it |

## Project layout

| Path | What is there |
|---|---|
| `src/homecare/app/` | The web app: screens, sign-in, the audit log, the route sketch, the importer, and its data (`data/`: demo week, road file, sample export) |
| `web/` | The carer app's TypeScript (`app/` for the page, `sw/` for the offline worker), compiled into `src/homecare/app/static/` |
| `src/homecare/imports/` | Checking a visit export, and the sample export with its planted faults |
| `src/homecare/fhir.py` | One client's record as a FHIR R4 Bundle |
| `src/homecare/referrals/` | Reading a referral: what it can state, the reader, and matching a confirmed profile |
| `src/homecare/retention/` | The simulated workforce and the retention model |
| `src/homecare/notes/` | Reading notes: categories, the extractor, quote checks, the review queue's rules |
| `src/homecare/world/` | The synthetic agency: clients, carers, visits, the road map, the note and referral writers |
| `src/homecare/matching/` | Visit planning: the optimiser, the hand-made baseline, the independent checker |
| `src/homecare/evaluation/` | Scoring runs, attack tests and the two studies |
| `tests/` | Every test, including the attack tests |
| `scripts/` | The full check (`check.py`), the accessibility check (`ui_check.py`), the carer app's browser check (`pwa_check.py`), the phone walk (`phone_walk.py`), the load check at the live server's limits (`load_check.py`), the access measurement (`access_trial.py`) and the icon renderer (`make_icons.py`) |
| `models.json` | Every local model: source, revision, licence and SHA-256 |
| `evaluation/sets.json` | The SHA-256 of every registered note and referral set, so a changed set is refused |
| `Dockerfile`, `requirements/serve.lock` | The small serving image, installed from hash-locked requirements |
| `compose.yaml` | The simple way to run the live demo: the app in demo mode and a Cloudflare tunnel, with no port opened on the host |
| `k8s/`, `scripts/cluster.py`, `scripts/cluster_check.py` | The live demo on a local Kubernetes cluster: the manifests, the start-up script and the attack checks |
| `.github/` | CI (`workflows/ci.yml`) and Dependabot's update settings |

## Data and licences

- **Road map:** © OpenStreetMap contributors, under the Open Database License (ODbL). The full map
  file is downloaded locally by `homecare world map` and is not part of this repository. The road
  data the carer map is drawn from, derived from it, is: `src/homecare/app/data/roads.json`, under
  the ODbL, with its notice inside. The app also offers it at `/map-data`.
- **LLMail-Inject:** Microsoft's dataset of human-written prompt-injection attacks (MIT), used
  only to adapt test attacks. The file is downloaded locally and is not part of this repository.
- **Models:** each model's source, revision, licence and SHA-256 are listed in `models.json`. Model
  files are not part of this repository.
- **axe-core:** `tests/ui/axe.min.js` is axe-core 4.13.0 by Deque Systems, under the Mozilla Public
  License 2.0, included unchanged for the accessibility check.
- **Leaflet:** `src/homecare/app/static/vendor/leaflet/` is Leaflet 1.9.4 under the BSD 2-Clause
  licence (its notice is beside it), copied unchanged from the npm package `package-lock.json`
  pins.
- **Map tiles:** with signal, the carer's map shows OpenStreetMap's standard tiles (© OpenStreetMap
  contributors), used under the OpenStreetMap Foundation's tile usage policy: only the area in
  view, never stored for offline use. Checks never contact OSM's servers.

## Reporting a security problem

Please report it privately, not in a public issue: on GitHub, open this repository's
**Security** tab and choose **Report a vulnerability**. Include what you found, how to reproduce
it, and what it could affect. All data here is synthetic, so no real person's data is at risk.

## Licence

MIT. See `LICENSE`.
