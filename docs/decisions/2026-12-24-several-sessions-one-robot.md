# Several Sessions, One Robot

Status: accepted, owner decision of 2026-12-24. The power board joined as the third session the same evening, the arm as the fourth on 2026-12-25, both by owner decision.

## Context

Two sessions develop the robot at the same time: one the Unitree L2, one navigation and the driving simulation. The owner asked how to keep them from drifting apart and building contradictions. By then it had happened: both had changed `src/homemy_l2` for a day.

## Decision

The four rules in `AGENTS.md`, section "Mehrere Sitzungen": every area belongs to one session; join after every finished piece; what holds for all is written there and not only in a chat; GitHub checks after every push whether the branches still fit together.

The check is `.github/workflows/branches.yml` with `tools/branches/fit.py`. It joins the pushed branch with each of the others without changing them and turns red if

- Git cannot join a file,
- a function, a constant, or a parameter would be defined twice although neither side defines it twice, or a file would not run any more,
- the ROS checks fail with the joined state. They run if both sides have changed code since they last met.

Not selected: one branch for both, where one unfinished change stops the other session; joining automatically, because somebody must decide which of two answers is right.

## Evidence

The merge of 2026-12-24, 10:22 (`a68d280`): conflicts in 12 files. Besides, Git had put five things in twice without a word: the scan callback of the filter, the parameter `scan_topic`, a fixture, and two tests. They were found by hand then; `fit.py` finds exactly these five in the same merge. Every later merge of that day, with one owner per area, had at most one conflict, in the list of the simulated drives, which both sessions edited to start them. Now each has a file of its own for that (`tools/fahrsimulation/anlass/`).

The same day both sessions searched for the same error at the same time and both built a remedy, one of which was thrown away.

The branch of the power board had been apart since 2026-11-16. A trial merge had conflicts in 7 files, all of them additions on both sides. After that every test of both sides was green, and still the programs did not hear each other: one topic had two names, one side sent it so that the other never received it, and nobody sent the emergency stop. `test_the_motion_gate_hears_this_chain` in `src/homemy_boot_manager` now runs across that border.

## Impact

`AGENTS.md`, two workflows, `tools/branches`. Nothing on the robot. The ROS checks take another run of about 25 minutes when both sides have changed code; for a public repository that costs nothing.

## Validation

`python3 -m unittest discover -s tools/branches`: 16 tests with small repositories. Replayed with six real merges. First run on GitHub, with two commits here and three there: joined in 13 s, then 1308 tests of the joined state in 27 minutes, no error. The red case has only been seen in the tests and the replays.

## Risks and Rollback

- A contradiction that is no conflict, defines nothing twice, and fails no test stays unseen, such as two rules that each make sense alone. What two packages must agree on therefore belongs in a test that reads both, such as `src/homemy_l2/test/test_same_robot.py`. That was so with the power board.
- The check knows only the branches named in the workflow. The bell has its own and is not in it.
- Rollback: delete `.github/workflows/branches.yml`; without it `ros-checks.yml` works as before.
