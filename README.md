# RoomPlan Hybrid: the Gemini plan check (cloud half)

The cloud half of RoomPlan Hybrid, a #BuildHybridAI 2026 entry
(Devpost: https://devpost.com/software/roomplan-hybrid-n9tyih).

RoomPlan Hybrid captures a room with LiDAR and settles the plan
entirely on the phone. Measurements are hybrid too: hand-entered
tape and laser numbers sit beside the scan numbers, and a verified
number wins where it was taken. That is the anchor rule: verified
measurements never move, and corrections absorb into the
least-verified geometry where the user can see and redirect them.

When a room is settled, this piece makes exactly one Gemini call
with a structured summary of the room (dimensions, wall list,
which measurements are verified, anchor-rule status) and gets back
a plain-language plan check: anything that looks inconsistent, and
what to re-measure first. The script writes a side-by-side report
so the hybrid split is visible: device result on one side, cloud
check on the other. Gemini checks and advises; it never changes
geometry.

In the shipped iOS app this same call goes through Firebase AI
Logic. This standalone script is the runnable proof of the call
path, using the Gemini API directly with the same prompt and
payload shape.

## Run it

```
GEMINI_API_KEY=<key> python3 plan_check.py sample-room.json
```

See the exact request without calling:

```
python3 plan_check.py sample-room.json --print-prompt
```

Python 3, standard library only. Without a key the script stops
with an error and makes no call; it never invents a check result.

## The sample room

`sample-room.json` is the Office from Taco_Rico, a real restaurant
plan from the author's rescued plan catalog (hand-drawn plans
recovered from a dead floor-plan app). Every wall run in it is
exactly 0.10 m longer than the matching interior dimension, half
the source wall thickness: the walls are dimensioned center to
center while the room polygon is the interior face.

`sample-room.plan-check.md` is the real output of a live run
(gemini-3.5-flash, free tier). Gemini flagged the 0.10 m pattern
and the resulting area mismatch (6.9 m2 reported vs about 7.47 m2
from the wall lengths), and advised verifying one depth wall and
one width wall first, since nothing in the room is tape-verified
yet.

Stated limits: the rescued plans are hand plans, not LiDAR
captures, and they carry no tape or laser verification flags, so
the sample's anchor-rule status says so plainly instead of
pretending a verified measurement exists.

## Credits

Directed and designed by Nestor Montemayor. Code written with
Muse, an AI collaborator, in reviewed rounds.
