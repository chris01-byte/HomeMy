import Foundation
import Testing
@testable import HomeMy

struct GraspReportTests {
    private func payload(_ changes: [String: Any] = [:]) -> [String: Any] {
        [
            "schema_version": 1,
            "id": "5f0c2f6a9b1d4c7e8a3b6d5e4f1c2b3a",
            "ergebnis": "zu_schwer",
            "gegenstand": "Dose",
            "text": "„Dose“ ist zu schwer: etwa 1,2 kg. Der Arm darf höchstens 0,85 kg heben.",
            "gewicht_kg": 1.21,
            "gewicht_mindestens": false,
            "erlaubt_kg": 0.85,
            "zeit": 1_798_186_000.0
        ].merging(changes) { _, new in new }
    }

    private func frame(_ payload: [String: Any], topic: String = "/homemy/arm/grasp_json") throws -> String {
        let inner = String(data: try JSONSerialization.data(withJSONObject: payload), encoding: .utf8)!
        let outer: [String: Any] = ["op": "publish", "topic": topic, "msg": ["data": inner]]
        return String(data: try JSONSerialization.data(withJSONObject: outer), encoding: .utf8)!
    }

    private func report(_ changes: [String: Any] = [:]) throws -> GraspReport {
        guard case let .graspReport(report) = try RosbridgeProtocol.decodeEvent(from: frame(payload(changes))) else {
            throw RosbridgeProtocolError.invalidGraspReport
        }
        return report
    }

    /// Von der Simulation des Arms aufgezeichnet (`ablauf_serie.py` im Arm-Repository, eine Dose mit 1,2 kg).
    @Test func theArmsOwnReportIsShown() throws {
        let url = URL(fileURLWithPath: #filePath)
            .deletingLastPathComponent()
            .appendingPathComponent("Fixtures/backend/arm_grasp_too_heavy.json")
        let event = try RosbridgeProtocol.decodeEvent(from: String(contentsOf: url, encoding: .utf8))
        guard case let .graspReport(report) = event else {
            throw RosbridgeProtocolError.invalidGraspReport
        }
        #expect(GraspNotice.pending(report: report, confirmedID: nil) == report)
        #expect(report.result == "zu_schwer" && !report.weightIsMinimum)
        #expect(try #require(report.weightKilograms) > 1.1 && report.allowedKilograms == 0.85)
        #expect(report.text.contains("zu schwer") && report.text.contains("0,85 kg"))
    }

    @Test func theAppSubscribesToTheArm() throws {
        let frames = try RosbridgeProtocol.setupFrames()
        #expect(frames.contains { $0.contains("subscribe") && $0.contains("arm") && $0.contains("grasp_json") })
    }

    @Test func tooHeavyIsShownWithTheReason() throws {
        let report = try report()
        #expect(report.objectName == "Dose" && report.weightKilograms == 1.21 && report.allowedKilograms == 0.85)
        let notice = try #require(GraspNotice.pending(report: report, confirmedID: nil))
        #expect(GraspNotice.title(notice) == "Zu schwer für den Arm")
        #expect(GraspNotice.systemImage(notice) == "scalemass.fill")
        #expect(notice.text.contains("1,2 kg"))
    }

    @Test(arguments: ["zu_schwer", "nicht_gefunden", "nicht_erreichbar", "leer", "verloren", "abgebrochen", "etwas_neues"])
    func everythingThatWasNotMovedIsExplained(result: String) throws {
        let report = try report(["ergebnis": result, "gewicht_kg": NSNull(), "erlaubt_kg": NSNull()])
        let notice = try #require(GraspNotice.pending(report: report, confirmedID: nil))
        #expect(!GraspNotice.title(notice).isEmpty && !GraspNotice.title(notice).contains("_"))
    }

    @Test func aSuccessfulGraspNeedsNoNotice() throws {
        #expect(GraspNotice.pending(report: try report(["ergebnis": "gegriffen"]), confirmedID: nil) == nil)
        #expect(GraspNotice.pending(report: nil, confirmedID: nil) == nil)
    }

    @Test func aConfirmedNoticeStaysAwayAndTheNextOneComes() throws {
        let first = try report(), second = try report(["id": "a1"])
        #expect(GraspNotice.pending(report: first, confirmedID: first.id) == nil)
        #expect(GraspNotice.pending(report: second, confirmedID: first.id) == second)
    }

    @Test func theTimeNamesTheDayWhenItWasNotToday() throws {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = TimeZone(identifier: "Europe/Berlin")!
        let report = try report()                       // 25.12.2026, 09:06:40 in Berlin
        let same = Date(timeIntervalSince1970: report.time + 3_600)
        let next = Date(timeIntervalSince1970: report.time + 86_400)
        #expect(GraspNotice.timeText(report, now: same, calendar: calendar) == "09:06 Uhr")
        #expect(GraspNotice.timeText(report, now: next, calendar: calendar) == "25.12., 09:06 Uhr")
    }

    @Test(arguments: [
        ["schema_version": 2], ["id": ""], ["text": ""], ["ergebnis": ""], ["zeit": 0], ["gewicht_kg": -1.0], ["erlaubt_kg": 0.0]
    ] as [[String: any Sendable]])
    func incompleteReportsAreRefused(changes: [String: any Sendable]) throws {
        #expect(throws: RosbridgeProtocolError.invalidGraspReport) {
            try RosbridgeProtocol.decodeEvent(from: frame(payload(changes)))
        }
    }
}
