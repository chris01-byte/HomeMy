# App notice: why the arm did not move an object

Handover to the session that owns the app contract (`claude/fahrsimulation`), as the owner asked on 2026-12-25: if an object is too heavy, the app must say so. `grasp-notice.patch` is written against `eefc6ab` of that branch and stays here only until it is taken over there.

```bash
git apply --index integration/app/grasp-notice.patch
```

| | |
| --- | --- |
| Source | the arm's report `arm/griff`, `contracts/griff.md` in `roboterarm-robstride`, branch `claude/gewicht` (`42756d8`) |
| Interface | topic `/homemy/arm/grasp_json`, section "Grasp Result" in `contracts/api/app-bridge.md` (in the patch) |
| Checked | 98 Swift tests (Swift 6.1.2, Linux), 29 mock tests, 8 of 8 in `test_app_bridge_e2e.py` over the real bridge; without the new allowlist entry the new one fails |
| Not checked | the Xcode build and the screen on an iPhone. The two changed views are only type-checked against stand-ins for SwiftUI |
| Way back | reverse the patch; nothing else depends on it |
