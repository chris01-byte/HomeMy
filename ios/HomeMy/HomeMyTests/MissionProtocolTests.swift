import Foundation
import Testing
@testable import HomeMy

struct MissionProtocolTests {
    private func jsonObject(_ text: String) throws -> [String: Any] {
        let object = try JSONSerialization.jsonObject(with: Data(text.utf8))
        return try #require(object as? [String: Any])
    }

    private func innerCommand(_ frame: String) throws -> [String: Any] {
        let outer = try jsonObject(frame)
        let msg = try #require(outer["msg"] as? [String: Any])
        let data = try #require(msg["data"] as? String)
        return try jsonObject(data)
    }

    private func statusFrame(_ payload: [String: Any]) throws -> String {
        let inner = String(data: try JSONSerialization.data(withJSONObject: payload), encoding: .utf8)!
        let outer: [String: Any] = [
            "op": "publish",
            "topic": "/homemy/mission/status_json",
            "msg": ["data": inner]
        ]
        return String(data: try JSONSerialization.data(withJSONObject: outer), encoding: .utf8)!
    }

    private func payload(
        state: String = "running",
        event: String = "status",
        ok: Bool = true,
        requestID: Any = NSNull(),
        blockReason: Any = NSNull(),
        attempt: Int = 1,
        maxAttempts: Int = 3,
        distance: Any = 2.5
    ) -> [String: Any] {
        let idle = state == "idle"
        return [
            "schema_version": 1,
            "event": event,
            "ok": ok,
            "request_id": requestID,
            "message": "Auftrag läuft.",
            "mission": [
                "state": state,
                "command": idle ? NSNull() : "go_to_room",
                "room_id": idle ? NSNull() : "kueche",
                "room_name": idle ? NSNull() : "Küche",
                "phase": idle ? NSNull() : "driving",
                "attempt": idle ? 0 : attempt,
                "max_attempts": idle ? 0 : maxAttempts,
                "distance_remaining_m": idle ? NSNull() : distance,
                "result": NSNull()
            ] as [String: Any],
            "start_block_reason": blockReason,
            "time": 1_731_790_000.0
        ]
    }

    private func decode(_ payload: [String: Any]) throws -> MissionStatus {
        guard case let .missionStatus(status) = try RosbridgeProtocol.decodeEvent(from: statusFrame(payload)) else {
            Issue.record("kein Auftragsstatus")
            throw RosbridgeProtocolError.invalidMissionStatus
        }
        return status
    }

    // MARK: - Hinweise des Roboters

    private func reason(_ payload: [String: Any], hint: Any?) throws -> String? {
        var payload = payload
        payload["hint"] = hint
        let status = try decode(payload)
        #expect(status.isValid)
        return MissionText.reason(status)
    }

    @Test
    func theWordsOfTheRobotComeFirst() throws {
        let words = "In einer Tür steht etwas im Weg."
        let waiting = payload(blockReason: "busy")
        let older = try reason(waiting, hint: nil)                  // ältere Software schickt das Feld nicht
        let nothing = try reason(waiting, hint: NSNull())
        let blocked = try reason(waiting, hint: words)
        #expect(older == nil)
        #expect(nothing == nil)
        #expect(blocked == words)

        var failed = payload(state: "failed")
        var mission = try #require(failed["mission"] as? [String: Any])
        mission["result"] = "localization_lost"
        failed["mission"] = mission
        let withoutWords = try reason(failed, hint: NSNull())
        let withWords = try reason(failed, hint: words)
        #expect(withoutWords == MissionText.result("localization_lost"))
        #expect(withWords == words)
    }

    @Test
    func aForgottenOrderIsExplained() throws {
        let words = "Gib ihn bitte noch einmal."
        let explained = try reason(payload(state: "idle"), hint: words)
        #expect(explained == words)
    }

    // MARK: - Befehle

    @Test
    func goToRoomFrameCarriesRoomAndRequest() throws {
        let frame = try RosbridgeProtocol.missionCommandFrame(.goToRoom(roomID: "kueche"), requestID: "ios-go-1")
        let outer = try jsonObject(frame)
        #expect(outer["op"] as? String == "publish")
        #expect(outer["topic"] as? String == "/homemy/mission/command_json")
        let inner = try innerCommand(frame)
        #expect(inner["command"] as? String == "go_to_room")
        #expect(inner["room_id"] as? String == "kueche")
        #expect(inner["request_id"] as? String == "ios-go-1")
        #expect(inner.count == 3)
    }

    @Test
    func cancelFrameHasNoRoom() throws {
        let inner = try innerCommand(
            RosbridgeProtocol.missionCommandFrame(.cancel, requestID: "ios-cancel-1")
        )
        #expect(inner["command"] as? String == "cancel")
        #expect(inner["room_id"] == nil)
        #expect(inner.count == 2)
    }

    @Test(arguments: ["", " kueche", String(repeating: "x", count: 129)])
    func invalidRoomIDsAreRefused(roomID: String) {
        #expect(throws: RosbridgeProtocolError.invalidCommand) {
            try RosbridgeProtocol.missionCommandFrame(.goToRoom(roomID: roomID), requestID: "ios-go-1")
        }
    }

    @Test
    func invalidRequestIDIsRefused() {
        #expect(throws: RosbridgeProtocolError.invalidCommand) {
            try RosbridgeProtocol.missionCommandFrame(.cancel, requestID: "bad id")
        }
    }

    // MARK: - Status

    @Test
    func runningAndIdleStatusesDecode() throws {
        let running = try decode(payload())
        #expect(running.mission.state == .running)
        #expect(running.mission.roomName == "Küche")
        #expect(running.mission.distanceRemainingMeters == 2.5)

        let idle = try decode(payload(state: "idle", blockReason: "not_localized"))
        #expect(idle.mission.state == .idle)
        #expect(idle.startBlockReason == "not_localized")
    }

    @Test
    func implausibleStatusesAreRejected() throws {
        var unknownState = payload()
        var mission = unknownState["mission"] as! [String: Any]
        mission["state"] = "flying"
        unknownState["mission"] = mission
        for bad in [
            unknownState,
            payload(event: "explore_result"),
            payload(attempt: 4, maxAttempts: 3),
            payload(distance: -1.0),
            payload(blockReason: "")
        ] {
            #expect(throws: RosbridgeProtocolError.invalidMissionStatus) {
                _ = try RosbridgeProtocol.decodeEvent(from: statusFrame(bad))
            }
        }
    }

    // MARK: - Bedienregeln

    @Test
    func goToRoomNeedsAFreshIdleStatusWithoutBlockReason() throws {
        let idle = try decode(payload(state: "idle"))
        let blocked = try decode(payload(state: "idle", blockReason: "not_localized"))
        let running = try decode(payload())
        func can(_ status: MissionStatus?, fresh: Bool = true, goal: Bool = true, pending: Bool = false,
                 connected: Bool = true) -> Bool {
            MissionPolicy.canGoToRoom(connected: connected, statusIsFresh: fresh, status: status,
                                      roomHasGoal: goal, commandPending: pending)
        }
        #expect(can(idle))
        #expect(!can(idle, fresh: false))
        #expect(!can(idle, goal: false))
        #expect(!can(idle, pending: true))
        #expect(!can(idle, connected: false))
        #expect(!can(nil))
        #expect(!can(blocked))
        #expect(!can(running))
    }

    @Test
    func cancelIsOfferedWhileRunningOrUnknown() throws {
        let running = try decode(payload()).mission
        let idle = try decode(payload(state: "idle")).mission
        #expect(MissionPolicy.cancelIsOffered(connected: true, statusIsFresh: true, everReceived: true, snapshot: running))
        #expect(!MissionPolicy.cancelIsOffered(connected: true, statusIsFresh: true, everReceived: true, snapshot: idle))
        #expect(MissionPolicy.cancelIsOffered(connected: true, statusIsFresh: false, everReceived: true, snapshot: idle))
        // A robot without missions never reported one: no cancel button.
        #expect(!MissionPolicy.cancelIsOffered(connected: true, statusIsFresh: false, everReceived: false, snapshot: nil))
        #expect(!MissionPolicy.cancelIsOffered(connected: false, statusIsFresh: true, everReceived: true, snapshot: running))
    }

    @Test
    func pendingCommandsResolve() throws {
        let go = PendingMissionCommand(kind: .goToRoom(roomID: "kueche"), requestID: "ios-go-1", sentAt: Date())
        let accepted = try decode(payload(event: "go_to_room_result", requestID: "ios-go-1"))
        let refused = try decode(payload(state: "idle", event: "go_to_room_result", ok: false,
                                         requestID: "ios-go-1", blockReason: "not_localized"))
        #expect(MissionPolicy.resolution(of: go, with: accepted) == .confirmed)
        #expect(MissionPolicy.resolution(of: go, with: refused) == .refused("Auftrag läuft."))
        #expect(MissionPolicy.resolution(of: go, with: try decode(payload())) == .stillPending)

        let cancel = PendingMissionCommand(kind: .cancel, requestID: "ios-cancel-1", sentAt: Date())
        #expect(MissionPolicy.resolution(of: cancel, with: try decode(payload(state: "idle"))) == .confirmed)
        #expect(MissionPolicy.resolution(of: cancel, with: try decode(payload())) == .stillPending)
    }

    @Test
    func textsExplainEveryBlockReason() {
        for reason in ["busy", "mapping_active", "emergency_stop", "drive_not_ready", "not_ready", "no_map", "rooms_not_bound",
                       "not_localized", "navigation_unavailable", "room_invalid", "table_unavailable", "arm_unavailable", "hand_full"] {
            let text = MissionText.blockReason(reason)
            #expect(text != nil)
            #expect(!(text ?? "").contains(reason))
        }
        #expect(MissionText.blockReason(nil) == nil)
    }

    @Test
    func textsExplainWhyAMissionEnded() {
        for result in ["app_cancel", "mapping_started", "emergency_stop", "motor_power_lost", "motor_fault", "drive_lost", "localization_lost",
                       "protection_lost", "arms_lost", "wheels_spin", "too_close", "too_tight", "table_leave_failed", "table_no_edge", "table_blocked", "table_out_of_reach", "table_not_reached",
                       "table_invalid", "navigation_failed:103", "goal_rejected", "lifecycle_fault", "arm_zugestellt", "arm_silent",
                       "arm_unavailable"] {
            let text = MissionText.result(result)
            #expect(text != nil)
            #expect(!(text ?? "").contains(result))
        }
        #expect(MissionText.result("arrived") == nil)
        #expect(MissionText.result("brought") == nil)
    }

    /// Ein Hol-Auftrag kommt noch nicht aus der App, aber sie zeigt ihn an, wer immer ihn gegeben hat.
    @Test
    func aMissionThatBringsSomethingIsShown() throws {
        func bringing(_ state: String, carries: Bool, phase: String, room: String) throws -> MissionSnapshot {
            var said = payload(state: state)
            var mission = try #require(said["mission"] as? [String: Any])
            mission["command"] = "bring"
            mission["object"] = "Tasse"
            mission["carries"] = carries
            mission["phase"] = phase
            mission["room_name"] = room
            mission["to_room_name"] = "Wohnzimmer"
            said["mission"] = mission
            let snapshot = try decode(said).mission
            #expect(snapshot.isValid)
            return snapshot
        }
        let taking = try bringing("running", carries: false, phase: "taking", room: "Küche")
        #expect(MissionText.state(taking) == "Tasse: holt es in Küche")
        #expect(MissionText.phase(taking) == "der Arm greift")
        let carrying = try bringing("running", carries: true, phase: "arm_to_driving_pose", room: "Wohnzimmer")
        #expect(MissionText.state(carrying) == "Tasse: unterwegs nach Wohnzimmer")
        #expect(MissionText.phase(carrying) == "der Arm macht sich bereit zum Fahren")
        #expect(MissionText.state(try bringing("succeeded", carries: false, phase: "arrived", room: "Wohnzimmer")) == "Tasse steht in Wohnzimmer")
        #expect(MissionText.state(try bringing("failed", carries: true, phase: "failed", room: "Wohnzimmer")).contains("hält es noch"))
    }
}
