# MotionLens: video scouting ideas

Brainstorm from 13 Dec 2026, to build over the winter break. Nothing here is built yet. Each idea has an ID (A1, B2, ...) so
sessions and issues can refer to it. Sections A–G are the video scouting pipeline; H is a second round of ideas beyond
scouting; AP is how this connects to the Autopilot (`StemleyBot2026-ap`).

**The goal:** turn match video (the broadcast, plus the videos people on the team already film and post in Slack) into
things the team actually uses: jump-to-the-moment videos, our own robot from every angle for debugging, per-team clips,
score timelines, auto paths, heatmaps, and eventually per-robot scoring counts. Mostly because it's cool. Paper
scouting works well enough, so none of this is on the critical path, and that's what lets it be ambitious.

---

## Principles

1. **Useful even when the computer vision is wrong.** The last scouting app was dropped for being unreliable. Build in
   layers (A → F below) where each layer is useful on its own and never depends on a later, less reliable one. The video
   index (B) must work even if robot tracking (D) never does.
2. **Broadcast footage + team phones, nothing to set up at events.** No cameras in the stands, no hardware. Footage we
   didn't plan for (whatever got posted in Slack) should still work.
3. **Heavy work runs on the 4090 desktop at home**, overnight or between event days. It produces small JSON results.
   Viewers (a static page, Slack, later TechNexus) only display them. No ML on Cloud Run, no ML in the app.
4. **Offline at events.** FRC events restrict wireless networks. Anything used at the event works from the laptop
   (M5 Pro) with what it already downloaded, or waits until the evening.
5. **Game-agnostic before kickoff, game-specific after.** Kickoff is early January 2027. Data, ingest, sync, overlay
   machinery, robot detection and tracking can all be built and tested on 2025/2026 footage. Only the game piece detector
   and the scoring rules (E) wait for the new game.
6. **Measure accuracy.** Keep a small hand-checked "golden set" (a few matches with true scores, true robot identities,
   true phase times) and score every layer against it (see Infra I4). "Seems to work" is how the last app happened.

---

## Where things live

| Repo | Role |
|------|------|
| **MotionLens** (this repo) | The pipeline: data layer, video ingest, sync, overlay reading, tracking, reports. Rebuilt with uv at the start of the winter break. The 2024 Zebra heatmap code moves to `legacy/` (or just lives in git history). |
| **auto-scout** | Folded into MotionLens as the data layer (A1). Its TBA client and REEFSCAPE breakdown notes are the starting point. Archive it on GitHub afterwards. |
| **A copy of det-trainer** (e.g. `frc-robot-detector`) | Trains the detectors (robots, game pieces, field landmarks). MotionLens only loads the exported weights. Keeps training data and experiments out of the pipeline repo. |
| **TechNexus** | Not the pipeline. At most a viewer later (G2): the teams tab's stats (planned anyway, server-side, plain TBA/Statbotics) and links to videos. No video processing, no user-uploaded video in the public app. |

---

## Architecture sketch

```
 sources                     ingest                      per-match processors                 outputs
 ───────                     ──────                      ────────────────────                 ───────
 TBA / Statbotics / Nexus ─▶ A1 data layer (SQLite) ───┐
 YouTube match videos ─────▶ B1 fetch ─────────────────┤
 full-day stream VODs ─────▶ C3 cut into matches ──────┼─▶ B3 match registry ─▶ B4/B5 sync ─▶ C1/C2 overlay ─▶ G1 static report
 Slack #match-videos ──────▶ B2 Slack bot ─────────────┤   (match key ↔ videos        D1–D9 robots          G2 TechNexus
 robot logs (.wpilog) ─────▶ B7 log alignment ─────────┘    + time offsets)           E1–E5 game events     G3 Slack posts
                                                                                      F1–F4 LLM helpers     G4 CSV / Sheets
```

**Data model (first draft):**
- `Match`: key (`2027qcmo_qm34`), teams per alliance, scheduled/actual times (TBA `actual_time`, Nexus status times),
  official score breakdown.
- `Video`: a file or a YouTube id, source (broadcast / phone / stream), who posted it, resolution, fps, recording start
  time if known.
- `VideoMatchLink`: video ↔ match with an **offset**: the video time where the match starts (t=0 = auto start). Every
  other result is in **match time**, so results from different angles line up for free.
- Per-match artifacts as JSON next to the video: `overlay.json` (timer and scores over time), `tracks.json` (robot boxes per
  frame), `field_tracks.json` (field coordinates per team), `events.json` (shots, scores, deaths, climbs).

**On disk:** `events/<event_key>/<match>/{sources/, overlay.json, tracks.json, ...}` + one SQLite file as the index.
Simple to inspect, easy to reprocess one match.

---

## A. Data (no video)

### A1. Data layer (auto-scout reborn)
- **What:** one cached source of truth for teams, schedules, results, score breakdowns, match videos and match times.
- **How:** TBA API v3 (`/event/{key}/matches`: `alliances`, `score_breakdown`, `videos`, `actual_time`,
  `post_result_time`), Statbotics API v3 (EPA per team, per event, per match), Nexus for live times during an event
  (TechNexus `docs/nexus-api.md` has what it really does; it purges past events, so history comes from TBA). Optionally
  the official FRC Events API (needs its own key). Cache in SQLite; use TBA's `If-Modified-Since`/ETag to poll cheaply.
  `httpx` + `pydantic` models per season for `score_breakdown`.
- **Effort:** S · **Reliability:** high · **When:** pre-kickoff

### A2. Component OPR
- **What:** a per-team estimate for each scoring category (auto pieces, teleop pieces, endgame...) from alliance-only
  data. Free per-robot stats with zero scouting.
- **How:** for every breakdown field, solve `A x = b`, where `A` is the alliances' team membership (one row per alliance
  per match) and `b` is the alliance's value for that field. Least squares with a small ridge term so it's stable early in
  an event when there are few matches. `numpy.linalg.lstsq` is enough. Show it next to Statbotics EPA to sanity-check.
- **Effort:** S · **Reliability:** medium (it's a statistical estimate; noisy before ~8 matches per team)

### A3. Paper scouting, digitized (OMR sheets)
- **What:** keep paper, but read it automatically. Bubble sheets like exam answer sheets, photographed with a phone.
- **How:** generate printable sheets per match and position from the schedule (team number, match and alliance
  **pre-printed**, so nobody writes them wrong) with four ArUco markers in the corners and a QR code holding
  `match/station`. Photo → OpenCV finds the markers → perspective warp → measure how filled each bubble is →
  threshold. Handwritten notes boxes are cropped and stored as images (F3 can transcribe them). Sheet layout defined in a
  YAML per season, so the sheet and the reader come from the same definition.
- **Why it's good:** OMR is a solved, very reliable technique, and it keeps the scouting process the team already trusts.
- **Effort:** M · **Reliability:** high · **When:** pre-kickoff for the machinery, the season's layout after kickoff

### A4. Scout accuracy check
- **What:** compare what scouts recorded against what officially happened.
- **How:** the three scouts on an alliance should add up to the official alliance total for each category (A1's breakdown).
  Flag matches with big gaps, and track each scout's average error over the event. Per-robot fields TBA has directly
  (auto leave, endgame status in most games) can be checked exactly. Needs A3 (or any digital scouting data).
- **Effort:** S · **Reliability:** high

### A5. Reconcile scout counts with official totals
- **What:** adjust per-robot scouted counts so they add up to the official alliance total.
- **How:** constrained least squares: stay close to the scouts' numbers, but alliance sums must equal the official
  values; weight each scout by their A4 accuracy. Same math later reconciles video counts (E5).
- **Effort:** S · **Reliability:** high (it can only make totals more consistent)

### A6. Match predictions and alliance selection helper
- **What:** win probability for upcoming matches, ranking point odds, and "what if we pick X" for alliance selection.
- **How:** Monte Carlo over per-team component estimates (A2/E5) with their variance; compare against Statbotics' own
  predictions as a baseline.
- **Effort:** M · **Reliability:** medium · **When:** nice-to-have

---

## B. Video ingest and index (no ML)

### B1. Broadcast fetch
- **What:** get the broadcast video for every match of an event.
- **How:** TBA's match `videos` field gives YouTube ids, usually one video per match. Download with `yt-dlp` at 1080p
  (enough for everything here), keep audio. Keep downloads internal: don't re-host FIRST's broadcast.
- **Effort:** S · **Reliability:** high (when TBA has the video; some events only have a full-day stream, see C3)

### B2. Slack bot that files team videos
- **What:** someone posts a phone video in `#match-videos`; the bot figures out which match it is and files it.
- **How:**
  - Slack Bolt for Python in **Socket Mode** (no public URL needed, runs on the home desktop). Listen for `file_shared`
    and `message` events with video files, then download with the bot token.
  - Read the recording time with `ffprobe`: iPhones write `com.apple.quicktime.creationdate` (local time with a
    timezone offset), and most Android phones write `creation_time` (UTC). Recording time + duration → a time window.
  - Match the window against TBA `actual_time` / Nexus times for that event → candidate match(es). Confirm with B4 (the
    match-start sound in the audio) when possible.
  - Reply in a thread: "Looks like **Qual 34** (3990, 1234, 5678 vs ...). React ✅ or reply with the right match."
    Human correction is part of the design, not a failure.
  - Videos that cover no match (pit, practice field) go to an "unmatched" bucket, still searchable by time.
- **Check first:** does Slack keep the video's original metadata? If it doesn't, fall back to the message's post time
  (the video ended before it was posted) + the audio match-start detection.
- **Test data:** last season's videos already in Slack. Perfect for measuring how often the guess is right.
- **Effort:** M · **Reliability:** high with the confirmation step · **When:** pre-kickoff

### B3. Match registry
- **What:** the index everything else builds on: for every match, every video of it and each one's offset to match
  start.
- **How:** the `VideoMatchLink` table from the architecture sketch. Fed by B1, B2, C3; offsets from B4/C1.
- **Effort:** S · **Reliability:** high

### B4. Match start/end detection from audio
- **What:** find exactly when auto starts (and when teleop starts and the match ends) in any video, from the sound.
- **How:** the field plays distinctive sounds at match start, teleop start, endgame and match end. Record a clean
  template of each from one video per season, then cross-correlate the video's audio (`librosa` or `scipy.signal`, on a
  log-mel spectrogram for robustness to crowd noise) and take peaks above a threshold. Works for broadcast and phones.
  Fallback for the broadcast: the overlay's timer (C1).
- **Effort:** S–M · **Reliability:** high (loud, standardized sounds) · **When:** pre-kickoff (sounds rarely change; verify after kickoff)

### B5. Multi-angle sync
- **What:** every video of a match lined up to the frame, so they can play side by side.
- **How:** start from B4's offsets, then refine pairwise with audio cross-correlation (GCC-PHAT) over the whole match.
  Accuracy to about one frame is realistic. Phone clock drift over 2.5 minutes is negligible.
- **Effort:** S · **Reliability:** high

### B6. Phase links
- **What:** "jump to auto / teleop / endgame" for every match, for every team.
- **How:** B4 offsets → YouTube `?t=` links for the broadcast; local players seek for phone videos. A team page lists
  each match with its three links. This is the smallest useful thing to put in TechNexus (G2), since it's only links.
- **Effort:** S · **Reliability:** high

### B7. Robot-debug reel: video + robot logs
- **What:** for our own matches, every angle synced, plus our robot's logs at the same moment: "the arm faulted at 1:12,
  here's what it looked like from three angles."
- **How:** WPILib DataLog / AdvantageKit logs record FMS info (event, match type and number) and match time, so a log
  maps to a match key and a match-time axis, the same axis B3/B5 use.
  **Check AdvantageScope first:** it has a video tab that syncs match video with a log. The cheapest version may be
  "MotionLens finds and syncs the right videos, AdvantageScope shows them", with no viewer of our own.
- **Effort:** S–M · **Reliability:** high · **When:** pre-kickoff. Probably the most useful idea for the team itself.

### B8. Static match viewer
- **What:** a generated website (no server) per event: match grid, multi-angle synced player, phase links, score
  timelines (C2) and later paths (D5).
- **How:** Python generates JSON + one HTML/JS page. Several `<video>` elements kept in sync by JavaScript using B5's
  offsets. Open it locally at the event, or host it privately (team videos stay private; see Risks).
- **Effort:** M · **Reliability:** high

---

## C. Broadcast overlay (light vision, no training)

### C1. Overlay reader
- **What:** read the broadcast's on-screen match timer, scores and match name over time.
- **How:** per season, a YAML template with the overlay's crop boxes (it changes every year but is fixed within a
  season). Sample 2–5 frames per second. Digits on the overlay are a fixed font on a fixed background, so template
  matching or a tiny digit classifier is more reliable than general OCR. Use PaddleOCR/Tesseract only for the match name.
  Detect "overlay not on screen" (replays, interviews, camera cuts) and mark those spans as missing.
- **Effort:** M · **Reliability:** high once the season's template exists · **When:** machinery pre-kickoff on 2026
  footage, new template after week 0 broadcasts

### C2. Score timeline
- **What:** each alliance's score over match time, as a chart, plus a list of the moments points changed.
- **How:** C1's readings, cleaned (scores never go down, except penalties added to the other side), with match time from
  the timer. **Built-in check:** the last value must equal TBA's final score (before fouls, depending on the overlay).
  The score jumps become the ground truth that later attributes points to robots (E2).
- **Effort:** S (after C1) · **Reliability:** high

### C3. Cutting full-day streams into matches
- **What:** some events only have one long stream video per day.
- **How:** run B4 (sounds) and C1 (overlay match name) over the whole stream to find each match's start and name, then
  cut it into matches with `ffmpeg` (`-c copy`, no re-encode, fast).
- **Effort:** S–M · **Reliability:** high

### C4. Overlay sub-scores
- **What:** some seasons' overlays show more than the score (pieces scored, bonus progress, climbs).
- **How:** extra crop boxes in C1's template. A per-time breakdown, not just the final one.
- **Effort:** S · **When:** after kickoff, depends on the overlay

---

## D. Robots (ML)

### D1. Robot detector
- **What:** boxes around every robot in a frame, labeled red or blue alliance.
- **How:** a det-trainer copy. Classes `red_robot`, `blue_robot` (bumper color decides). Data: frames from 2023–2026
  broadcasts and team phone videos, auto-labeled with prompts like "robot with red bumpers" then corrected. YOLO26s at
  `imgsz` 960–1280, because robots are small in a wide broadcast shot. If small robots are missed, slice the image into
  tiles (SAHI-style sliced inference). Train on the 4090.
- **Also:** a classifier for "wide field shot vs close-up/replay/crowd", trained on the same frames. Everything after this
  step only runs on wide shots.
- **Effort:** M · **Reliability:** high (robots and bumpers look similar every year) · **When:** pre-kickoff

### D2. Tracking
- **What:** the same robot keeps the same ID through the match.
- **How:** Ultralytics `model.track()` (ByteTrack/BoT-SORT) as the base, plus what we know: **exactly 3 red and 3 blue
  robots** at all times, so lost tracks are re-matched to the missing robot of that color, by Hungarian assignment on
  position + appearance (an embedding of the robot crop). Split the video at camera cuts with PySceneDetect and re-match
  across cuts.
- **Effort:** M–L · **Reliability:** medium (pile-ups at goals swap IDs; this is where most errors will be)

### D3. Team identification
- **What:** which track is which team.
- **How:** **The key point:** per alliance it's only a choice between 3 known teams (A1's schedule), not "read any number".
  Combine:
  - **Bumper number reads**: crop the bumper, read digits (PaddleOCR, or a VLM on a few good crops). Even one confident
    digit usually decides among 3 teams. Carried across the whole track by D2.
  - **Appearance over the event:** once a team is identified in one match, its crop embeddings recognize it in later
    matches (re-identification). Robots don't change much between matches.
  - **Priors:** starting position (robot cards record one), drivetrain, size.
  - Output a confidence per match, and show "unsure" rather than guessing.
- **Effort:** L · **Reliability:** medium → high as the event goes on (more matches, better gallery)

### D4. Field calibration (pixels → field meters)
- **What:** convert pixel positions into field coordinates, even though the broadcast camera pans and zooms.
- **How**, in order of what to try:
  1. **AprilTags experiment (one evening):** OpenCV `aruco` with `DICT_APRILTAG_36h11` (the FRC family since 2024,
     ~16.5 cm tags; 2023 used 16h5) on frames from a few 2025/2026 broadcasts and phone videos. Count how often tags are
     found. With WPILib's published field layout JSON, a few tags give the camera pose directly. Guess: rarely in
     broadcast, sometimes in phone video from close seats.
  2. **Field landmark model:** a keypoint model (YOLO-pose in det-trainer) trained on field corners, line intersections
     and structure corners, with their field positions from the season's field drawings. Homography per frame,
     smoothed over time (the camera moves smoothly).
  3. **Manual fallback:** click 4+ points once per camera angle. Good enough for fixed phone shots.
- **Effort:** M–L · **Reliability:** medium · **When:** machinery pre-kickoff, landmarks per season

### D5. Paths and heatmaps (MotionLens, the original idea)
- **What:** each team's path in every match, heatmaps per event, time spent per field zone.
- **How:** D2 + D3 + D4 → field coordinates per team over match time, smoothed (a Kalman filter also fills short gaps). The
  2024 code already draws paths and heatmaps on a field image. Speed and zone times come from the same data.
- **Effort:** S (once D2–D4 exist) · **Reliability:** inherits D2–D4

### D6. Follow cam clips per team
- **What:** a cropped clip that follows one robot for the whole match. "Every match of team X, zoomed on team X."
- **How:** a virtual camera: a crop window centered on the team's track, smoothed so it doesn't jitter, rendered with
  `ffmpeg`. Phone videos (higher resolution, closer) look much better than the broadcast. Highlight reels: concatenate
  a team's autos, or its endgames, across the event.
- **Effort:** S–M (once D2/D3 exist) · **Reliability:** inherits D2/D3

### D7. Auto routine clustering
- **What:** "team X has 2 autos: left side 3-piece, and center 2-piece", with how often each succeeds.
- **How:** take each team's auto paths (D5), resample them to fixed length, cluster them (DTW distance + hierarchical
  clustering), and draw each cluster on the field. Could feed TechNexus's Strategy board one day.
- **Effort:** S–M · **Reliability:** medium

### D8. Defense detection
- **What:** who plays defense, how much, and against whom.
- **How:** time spent in the opponent's half near opponent robots, sustained proximity / pushing (relative motion), from D5.
- **Effort:** S · **Reliability:** medium

### D9. Dead robot / breakdown detection
- **What:** "robot stopped moving at 1:12 and never moved again." A reliability stat for picklists, and a debugging aid
  for our own robot (feeds B7).
- **How:** from D2's track: no movement for N seconds during teleop while its alliance's score keeps changing. Also
  tipped robots (the box's shape suddenly changes and stays changed).
- **Effort:** S · **Reliability:** high (stationary robots are easy to see)

---

## E. Game-specific (after kickoff)

### E1. Game piece detector
- **How:** det-trainer on week 0 / week 1 footage, auto-labeled with a text prompt for the new piece, then corrected.
  If pieces are small and fast (shots), use high `imgsz`, and maybe frame differencing to find motion.
- **Effort:** M · **When:** January–February

### E2. Scoring attribution
- **What:** which robot scored which points.
- **How:** the simple version first: each score jump in C2 → which robot of that alliance was in a scoring position
  (D5 zones) within the last ~2 s. If exactly one, attribute it; otherwise mark it "unattributed". The fancier version:
  track game pieces (E1) from the robot to the goal.
- **Effort:** M · **Reliability:** medium; reports how much it couldn't attribute

### E3. Shot / attempt counting
- **What:** attempts, not just makes (makes come from C2): accuracy per robot.
- **How:** game piece leaving a robot at speed (E1 tracks), or a classifier on short clips around the robot.
- **Effort:** L · **Reliability:** medium–low. The video you saw did this, so it's possible, but it's the hardest piece.

### E4. Endgame classification
- **What:** climb level per robot.
- **How:** a classifier on each robot's crop in the final seconds. Free labels for training: TBA's per-robot endgame
  field. Check against the same field.
- **Effort:** S–M · **Reliability:** high (and checkable)

### E5. Reconcile video counts with official totals
- **How:** the same constrained least squares as A5: per-robot video counts adjusted so alliance sums equal the official
  breakdown. Combines with scout data (A3) when both exist.
- **Effort:** S

---

## F. LLM / VLM helpers

### F1. Qualitative robot notes
- **What:** "fast swerve, ground intake, plays defense late in the match, struggled in two climbs."
- **How:** a video-capable model on D6 follow cam clips, or Claude on a handful of keyframes. Good for qualitative
  descriptions, **not for counting** (counting comes from E). Ask it for structured output (fixed fields) so results can
  be compared across teams.
- **Effort:** S · **Reliability:** medium; good as a draft for humans to check

### F2. Ask the event database
- **What:** "which teams scored in auto from the left?", "who died the most?"
- **How:** an LLM with a read-only SQL tool over the SQLite index.
- **Effort:** S

### F3. Handwritten notes transcription
- **How:** the cropped notes boxes from A3 → VLM transcription. Searchable notes per team.
- **Effort:** S

### F4. Pre-match briefing
- **What:** a one-page brief per upcoming match: opponents' and partners' stats, auto clusters (D7), dead-robot history
  (D9), clips, and a suggested plan as a draft.
- **How:** templated page + an LLM-written summary from the structured data. Print it or put it in the viewer.
- **Effort:** S–M (after the data exists)

---

## G. Outputs

### G1. Static event report
- B8's viewer plus team pages: stats (A2, E5), clips (D6), paths and heatmaps (D5), auto clusters (D7). Generated
  HTML; works offline from the laptop.

### G2. TechNexus (later, optional)
- The teams tab's TBA/Statbotics stats are planned anyway (server-side, plain API work).
- Smallest integration: B6's phase links per team: links only, no hosting, nothing private.
- Bigger: paths/heatmaps as images or JSON drawn natively, auto clusters on the Strategy board. The worker on the
  desktop POSTs results to a new authenticated server route.
- **Keep out of the public app:** team phone videos (people in the stands, many of them minors; App Store rules expect
  moderation for user content shown publicly). If ever, behind the pit team code and private to the team.
- Robot cards never reach a server by design. Any use of them (D3 priors) has to happen on a device, or with cards the
  team exported on purpose.

### G3. Slack posts
- After each match is processed, a short summary in the thread of the video that was posted: which match, which
  angles, our robot's moments, any dead-robot event. And `/clips 1234` → links to that team's clips.

### G4. Picklist export
- CSV / Google Sheets of per-team stats for the picklist meeting.

---

## H. More ideas (beyond video scouting)

A second round of brainstorming, the same day. Shorter entries; ⭐ = best value or most fun. Driver skill metrics moved
to AP1, where they're compared with the Autopilot.

### Our own robot and drive team

#### H1. ⭐ Post-match robot health report
- **What:** right after each match, a Slack post from the robot log and the driver station log: brownouts, CAN errors,
  motor temperatures, loop overruns, comms drops, compared with earlier matches. Anything unusual links to the synced
  video of that second (B7).
- **How:** read `.wpilog` with WPILib's Python DataLog reader, and the DS logs (`.dslog`/`.dsevents`, community
  parsers exist). A rules file per robot (thresholds, which signals matter). Runs on the laptop at the event, offline;
  posts when there's a connection.
- **Effort:** S–M · **Reliability:** high · **When:** pre-kickoff. Probably the most useful item during an event.

#### H2. Battery vs performance
- **What:** which batteries are really tired, with evidence.
- **How:** TechNexus's battery tracker readings + each match's log (voltage sag under load, brownouts) + cycle times.
  Rank batteries; flag ones that sag more than the rest.
- **Effort:** S · **Needs:** H1, TechNexus battery data

#### H3. ⭐ Practice field analytics at the shop
- **What:** a fixed camera at the shop, our own AprilTags wherever we want, the robot tracked in real time during
  driver practice: cycle times, path efficiency, progress over the weeks.
- **How:** one camera on a tripod or ceiling mount, calibrated once (D4.3), robot tracking from D1/D2 (easy here: one
  robot, known background). Also gives ground truth for the Autopilot (AP3).
- **Why:** the easiest place to develop the D layer, and useful to drivers on its own.
- **Effort:** M · **Reliability:** high (controlled setting)

#### H4. Ghost replay
- **What:** a match or practice run with our best run drawn on top, like a racing game ghost.
- **How:** two runs' paths (logs or H3) aligned on match time or by trip start, drawn on the field image or the video.
- **Effort:** S

### Strategy and other teams

#### H5. ⭐ Pre-scouting before our events
- **What:** arrive at an event already knowing most teams: autos, paths, reliability, stats.
- **How:** run the pipeline on the earlier events those teams attended (week 1–2 broadcasts via TBA). Pure reuse of B, C,
  D; just pointed at other events. Process the week before we travel.
- **Effort:** S once the pipeline exists · **Value:** the biggest strategic edge here

#### H6. Live alliance selection helper
- **What:** during alliance selection, the best remaining picks re-ranked by how well they **complement** our alliance
  (we lack a climber → climbers rank higher), not by raw rank.
- **How:** per-category estimates (A2/E5) → expected alliance score with each candidate, with variance (A6). A simple
  page on the laptop; picks entered by hand as they happen.
- **Effort:** S–M

#### H7. Replay matches on the Strategy board
- **What:** animate a past match's tracked positions on TechNexus's Strategy board for the pre-match meeting.
- **How:** D5's field tracks as JSON → the board draws robots moving over time. Needs the G2 route.
- **Effort:** M (mostly app work)

#### H8. Opponent autos as PathPlanner paths
- **What:** an opponent's auto path from video, exported as a PathPlanner path.
- **How:** D7's cluster center → waypoints → PathPlanner's `.path` JSON. Copy good ideas, practice defense or avoidance
  against it in the simulator.
- **Effort:** S (after D7)

#### H9. Foul analysis
- **What:** which situations get robots fouled, which teams draw fouls, what to avoid ourselves.
- **How:** TBA foul counts (and C1's overlay if it shows fouls live) lined up with D5 positions around those moments.
- **Effort:** S–M · **Reliability:** medium (fouls aren't timestamped in TBA; the overlay helps)

#### H10. Traffic maps
- **What:** where this game's field gets crowded, over match time.
- **How:** all tracked robots from all processed matches → density per cell per match phase. A heatmap for strategy;
  also see AP9.
- **Effort:** S (after D5)

### Build season

#### H11. ⭐ Game manual bot in Slack
- **What:** `/rule can we extend past the frame perimeter in endgame?` → an answer that quotes the rule numbers. When a
  Team Update is published, a summary of what changed.
- **How:** the manual (PDF/HTML) split by rule, embedded for search; an LLM answers only from retrieved rules and must
  cite them. Team Updates: diff the rule text before/after and summarize. Slack Bolt, like B2.
- **Effort:** S–M · **When:** ready for kickoff day

#### H12. Kickoff strategy calculator
- **What:** points per second for each scoring action, given estimated cycle times; Monte Carlo of match outcomes for
  each robot design option.
- **How:** the usual kickoff spreadsheet, as code: actions, times, points, RP rules from the manual → simulated matches
  per design. Feeds H13.
- **Effort:** S

#### H13. ⭐ Game simulator + RL
- **What:** a simplified 2D simulator of the new game. RL agents find which strategies and routes score most, and
  whether defense pays.
- **How:** a Gymnasium env in an rl-trainer copy (like `GoToTarget`, but the whole game): robots as boxes, pieces,
  scoring zones, simple collisions; PPO. Calibrate speeds and cycle times with real data later (D5, H3). Self-play for
  defense. A good way to learn RL on a problem we care about. Related: AP8.
- **Effort:** M–L · **When:** right after kickoff

#### H14. Robot design catalog
- **What:** searchable robot designs from reveal videos and week 0–1 footage: "turret shooter", "climbs to L3",
  "ground intake".
- **How:** keyframes → a VLM tags them with a fixed vocabulary per season (like robot cards' game fields) → SQLite +
  a page. For the design team and to know what to expect.
- **Effort:** S–M

### Cool and fun

#### H15. 3D scans of robots in the pit
- **What:** walk around a robot filming → a 3D model you can rotate.
- **How:** Gaussian splatting or photogrammetry from a phone video (current open-source tools run well on the 4090).
  Ask the team before scanning their robot.
- **Effort:** S–M

#### H16. Search the event's video in plain language
- **What:** "every failed climb", "robots tipping over".
- **How:** short clips (from D6 or fixed windows) → video-text embeddings → nearest neighbors for a text query.
- **Effort:** M

#### H17. Highlight reels for the media team
- **What:** our robot's best moments per event, cut, captioned, with music.
- **How:** moments from C2 (our alliance's score jumps), D9, E2 → clips from the best angle (B5) → `ffmpeg`
  assembly with captions from the match data.
- **Effort:** S–M

#### H18. Scouting as a game
- **What:** a scout accuracy leaderboard (A4) and a match prediction contest (Brier score), to keep scouts engaged.
- **How:** predictions on the OMR sheet (A3) or a form; scores updated after each match.
- **Effort:** S

#### H19. Publish the robot detector and dataset
- **What:** open-source D1's model and labeled data on Chief Delphi / Hugging Face.
- **Why:** outreach, award material, and other teams' fixes make it better. Only footage we're allowed to share.
- **Effort:** S (after D1)

#### H20. Spec check
- **What:** measured top speed and size from tracking vs what robot cards claim.
- **Effort:** S (after D5) · Fun, slightly spicy.

#### H21. Season meta tracker
- **What:** across all events, which robot types and strategies win, and how scoring changes week to week.
- **How:** Statbotics for scores + H14's tags for robot types + D5/D7 where processed.
- **Effort:** M

---

## AP. Links with the Autopilot

The Autopilot is in `StemleyBot2026-ap` (`src/main/java/frc/lib/autopilot`; the design and its rules are in that
folder's README). These are ideas from MotionLens's side that help it. **The Autopilot's design and rules decide**; an
idea here that conflicts with them loses.

### AP1. ⭐ Driver skill metrics, and humans vs FSD
- **What:** measure how our drivers drive, and compare them with FSD on the same trips. "Is FSD faster than our drivers?"
  is a great demo, and it's a real metric for the Autopilot.
- **Metrics, per trip (start → goal):**
  - trip time, and average speed in passages (trench, gaps)
  - path efficiency: path length vs the length of the **Planner's own line** for the same start and goal
  - least room: closest approach to any solid shape, computed with the Autopilot's own `ShapeCheck` on the logged poses
  - wasted time: stopped or nearly stopped while not at a goal; hesitation while holding a piece
  - contacts: acceleration spikes from the IMU
  - consistency: spread over repeated trips
- **How:**
  - **Trips from logs:** robot logs have the pose and the controller inputs. Split them into trips between stops or
    zones, and label start/goal with the same goal rules (`PoseGoal`, `ZoneGoal`) the Autopilot uses.
  - **FSD runs on the same trips:** the Navigation already drives to named goals (`NavigationGoals`), so a script can run
    FSD from each human trip's start to its goal, in the simulator first, on the real robot later.
  - **A standard course:** a fixed set of trips at the shop (or in the simulator), timed. Drivers and FSD both run it. Ground
    truth from the shop camera (H3) on the real robot.
  - **Output:** each trip drawn on the field with the human path and FSD's line on top, a table of the metrics, and a
    season leaderboard where FSD is one of the "drivers".
- **Before there's a real robot:** drivers drive the 2026 robot in the simulator with a controller, and FSD runs the
  same trips. Already possible today.
- **Other teams:** the same metrics from MotionLens tracking (D5), coarser, for "how does FSD compare with a top team's
  driver?"
- **Effort:** M · **Reliability:** high for our robot's logs · **When:** pre-kickoff, in the simulator

### AP2. ⭐ Real traffic in the simulator (stage 7)
- **What:** stage 7 needs moving robots. Replay **real robots' tracked paths** from match video (D5) as the other
  robots in the simulator.
- **How:** D5's field tracks per match → time series of poses with each robot's size → simulated robots that follow
  them. Many real matches = many realistic test cases for the brake, "held", and the mental map.
- **Effort:** M (after D5) · **When:** with stage 7

### AP3. ⭐ Ground truth at the shop
- **What:** two things the README lists as unknown need a position measured **from outside the robot**: how far off the
  robot's own position is in tight places like a trench, and how to tell the robot is held (the wheels still spin).
- **How:** the shop camera (H3) with our own AprilTags gives the robot's true pose. Compare it with the robot's estimate
  along a mock trench. For "held": push the robot against something on purpose, label those moments from the camera,
  and find what in the logs (IMU acceleration vs wheel speed) tells them apart.
- **Effort:** M · **When:** as soon as a real robot drives

### AP4. Autopilot section in the log report
- **What:** H1's post-match report, plus the Autopilot's own numbers from every match and practice log.
- **How:** reaction time (the time shift between `Autopilot/Driver/speed asked` and `Swerves/Linear Velocity`, by
  cross-correlation, as the README describes), distance from the line, `plans late`, `no way` counts, plan
  milliseconds on the SystemCore. Track them over the season.
- **Effort:** S · **When:** first real robot logs

### AP5. A realistic simulated camera (stage 5)
- **What:** "the real range and error of the object detection" is unknown, and stage 5 needs a simulated camera.
- **How:** run the game piece / robot detector (det-trainer) on footage from the robot's own camera with known distances
  (H3 gives them). Measure detection rate, position error and false detections vs distance and angle → a noise model
  the simulated camera uses.
- **Effort:** M · **When:** before or during stage 5

### AP6. Mental map priors from video
- **What:** `FloorMemory` drifts back to a "normal level" for places it hasn't looked at. That normal level, per place
  and per match time, can be learned.
- **How:** game piece detections in broadcast video (E1) → where pieces usually are at each point of a match → a
  table the field model ships with each season.
- **Effort:** M (after E1)

### AP7. Field model from the CAD
- **What:** each new game needs its solid shapes. Generate them from FIRST's field CAD at kickoff.
- **How:** load the STEP file, slice it at bumper height **and at each mechanism's height**, simplify the slices into
  convex polygons. Per-height slices may also answer the README's open question about a shape that stops the bumpers
  but lets the intake reach over it (the 2026 depot). Check against `FieldConstants`.
- **Effort:** M · **When:** kickoff weekend

### AP8. Tuning or learning the Selector
- **What:** the Selector's scores are written by hand. Two options, from safest to most ambitious:
  1. **Tune its weights** with black-box optimization (Optuna, CMA-ES) over many simulated matches.
  2. **Learn the goal choice with RL**, with the Planner and Driver underneath (RL picks the goal, never the motion).
- **How:** both need a fast simulator. Wrapping the Java simulator from Python (accurate, slower) or a simplified Python
  copy (fast, can disagree with the real code). H13's game sim is a natural start for option 2.
- **Effort:** M–L · **When:** after milestone A/B

### AP9. Predicting other robots' motion
- **What:** for the brake, extrapolate robots that are seen moving, using motion learned from real tracked matches.
- **How:** short-horizon trajectory prediction (constant velocity as the baseline, then a small learned model) trained on
  D5's tracks.
- **Careful:** the Autopilot's rules say a line never says how to avoid something, and comfort room is the one tuned
  number of the search. Any "busy area" cost from H10 would be a deliberate design decision there, not something
  added on the side.
- **Effort:** M

---

## Infrastructure

### I1. Worker
- Runs on the 4090 desktop. A simple job table in the same SQLite (`pending` → `running` → `done`/`failed`), one worker
  process per stage. No Redis, no Celery. Reprocess a match by resetting its rows. CUDA for D/E, CPU for A–C.

### I2. At events
- The laptop can run A–C offline (and D with a nano model, slower than real time). Plan for "processed tonight, ready
  tomorrow morning", not live.

### I3. Storage
- A 2.5-minute 4K phone video is often 0.5–1 GB. On ingest, keep the original for a while, transcode to 1080p H.265
  for everything else. Broadcast at 1080p is roughly 50–100 MB per match. One event is roughly tens of GB: fine on the desktop.

### I4. Golden set and accuracy reports
- 5–10 matches hand-labeled once: true phase times, true scores over time, robot identities at a few timestamps, true
  per-robot endgame. Every layer reports its accuracy on them (`motionlens eval`). Rerun after every change.

### I5. Per-season config
- One folder per season (`seasons/2027/`): overlay template (C1), field landmarks and dimensions (D4), sheet layout
  (A3), breakdown field names (A1/A2), zone definitions (D5/E2). Kickoff work = filling in this folder.

---

## Risks and rules

- **YouTube terms and broadcast rights:** downloading for internal analysis is common, but **don't re-host** cuts of
  FIRST's broadcast. Link to YouTube timestamps instead (B6).
- **Privacy:** team videos show people in the stands, often minors. Team-only, never public.
- **Event wireless rules:** events restrict Wi-Fi networks and hotspots (check the season's event rules). Offline-first (I2).
- **The broadcast changes:** camera cuts, replays, a new overlay every season. D1's shot classifier, C1's
  "overlay missing" detection and I5 exist because of this.
- **Scope creep:** the layers are ordered so stopping at any point still leaves something that works.

---

## Quick experiments (an evening each, do these first)

1. **AprilTags in broadcast and phone footage** (D4.1): how often are tags detected?
2. **Match-start sound detection** (B4): template from one video, run on 20 others. Precision and timing error?
3. **Slack metadata** (B2): download last season's Slack videos. Is the creation time there? How many match TBA times?
4. **Overlay digits** (C1): crop the 2026 overlay timer and scores, and read them over one match. Does the final score
   equal TBA's?
5. **Robot auto-labeling** (D1): auto-label 200 broadcast frames with det-trainer, check with `det-preview`. How much
   manual fixing would it need?
6. **AdvantageScope video sync** (B7): load one of our 2026 matches with its log. Does it already do what B7 wants?

---

## Suggested order for the winter break

1. Repo setup: MotionLens rebuilt with uv, legacy code moved, auto-scout's TBA client folded into A1.
2. Quick experiments 1–6. Their results decide D4's approach and whether B7 needs its own viewer.
3. **First real milestone:** B2 → B3 → B4 → B5 → B7 on last season's Slack videos: "post a video, get it filed and synced,
   see our robot's log next to it." Useful to the team even if nothing else gets built.
4. C1 → C2 on 2026 broadcasts (machinery ready for the new overlay).
5. D1 (in the det-trainer copy) → D2 → D9 → D3. D4 and D5 if time allows.
6. After kickoff: I5 for 2027, the new overlay template from week 0 broadcasts, then E1 → E2 → E4.

**Alongside, whenever it's fun:** AP1 (drivers vs FSD) in the simulator needs none of the above, only the
Autopilot's logs and a controller. H1 + AP4 (the log report) as soon as there are robot logs. H11 (the game manual bot)
before kickoff day.

## Open questions

- Who else on the team would use this, and for what: drivers (own robot debug), strategy (picklist), media (highlights)?
- Where do team videos live long-term: the desktop only, or a private bucket?
- What's in last season's Slack videos: mostly our own matches, or others too?
- Is the 4090 desktop reachable from events (for "process tonight"), or does everything wait until we're home?
