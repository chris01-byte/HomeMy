# One Repository per Robot, Shared Parts Once

Status: accepted, owner decision of 2026-12-26 in the chat of the driving simulation: "du hast die Freigabe von mir, den Plan, den du erstellt hast, durchzuführen".

## Context

The arm, orders in words, and finding objects with the OAK apply to Amadeus and HomeMY alike. The owner asked how the sessions that build them are assigned to the repositories, how they get connected with each robot, and how everything comes together without losing anything. On that day:

| Part | For | Where it lay | On `main` |
| --- | --- | --- | --- |
| Arm | both | `chris01-byte/roboterarm-robstride` | yes, but bound into neither robot |
| Orders in words (`ki_auftraege/`, app page) | both | `Roboter_ws`, branch `claude/ki-auftraege` | no |
| Finding objects (`ki_sehen/`, `src/semantic_perception`) | both | `Roboter_ws`, branch `claude/oak-gegenstaende` | no |
| Driving, L2, PMU, app | HomeMY | this repository, pull request 4 | no |
| Driving, maps, app | Amadeus | `Roboter_ws`, pull request 108 | no |

## Decision

- Each robot has one repository with what only it has: body, sensors and their places, driving, maps and rooms, power, its app.
- What both have is built once, in a shared repository: the arm in `roboterarm-robstride`, orders in words and finding objects in a second one, still to be created. A robot binds a shared repository in at a fixed commit through a `.repos` file. A change reaches a robot only when its own repository names the newer commit.
- No copies. When the arm is bound in here, `src/homemy_gripper` goes: the arm repository keeps the maintained version, and two packages of one name do not build together. On 2026-12-26 both were still identical.

## Order

1. HomeMY: pull request 4 to `main`.
2. Amadeus: pull request 108 to `main` once the K-7 drive has worked, then `claude/ki-auftraege` and `claude/oak-gegenstaende`. Its own session does that.
3. The shared AI repository comes after two tests that wait for the owner, the model comparison P-1 and the camera test S-2, because their instructions name the present branches.
4. The arm and the AI are bound into both robots, the arm here by the arm session.
5. Old branches are deleted only after that and only with the owner's yes. Four in `Roboter_ws` hold work that is nowhere else: `claude/nifty-curie-urvhlm` (earlier arm concept), `codex/hwt601-encoder-shadow`, `codex/fix/stationary-mapping-local-dds`, and `fix/ap06-source-timing`.

`main` takes merge commits only. A squash makes one new commit out of many; the branches of the other sessions build on the old ones and would no longer fit.

## Evidence

Every branch was compared with the joined state by `git rev-list`. In this repository exactly one commit was missing, the slotted LiDAR window ring on `claude/clever-heisenberg-ikkshx`; it is in since `d2d126f`. The newest CAD export of the robot lay only in `Roboter_ws` and is now `hardware/cad/export-2026-11-20/Roboter_HomeMY.step`. Trial merges in `Roboter_ws` (`git merge-tree`): orders in words fits the main line without conflict, finding objects conflicts in `AGENTS.md` and `docs/PROJECT_MEMORY.md` only.

## Impact

Documents and one CAD file. Nothing on the robot, no actuator.

## Risks and Rollback

- What lies only on the computers of the robots cannot be seen from here. The owner has no files left on the local computer (2026-12-26).
- Finding objects needs message types of Amadeus (`robot_interfaces`) and names ROS 2 Humble; HomeMY runs Jazzy. That is to be separated when the shared repository is made.
- Rollback of the merge to `main`: revert the merge commit; the branches stay.
