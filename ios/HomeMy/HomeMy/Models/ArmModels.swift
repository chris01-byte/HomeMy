import Foundation

/// Wie der letzte Griff des Arms ausging, laut `contracts/api/app-bridge.md`,
/// Abschnitt Grasp Result. Die Schlüssel kommen unverändert vom Arm.
struct GraspReport: Decodable, Equatable, Sendable {
    static let succeeded = "gegriffen"

    let schemaVersion: Int
    let id: String
    let result: String
    let objectName: String?
    let text: String
    let weightKilograms: Double?
    let weightIsMinimum: Bool
    let allowedKilograms: Double?
    let time: Double

    enum CodingKeys: String, CodingKey {
        case schemaVersion = "schema_version"
        case id
        case result = "ergebnis"
        case objectName = "gegenstand"
        case text
        case weightKilograms = "gewicht_kg"
        case weightIsMinimum = "gewicht_mindestens"
        case allowedKilograms = "erlaubt_kg"
        case time = "zeit"
    }

    var isValid: Bool {
        schemaVersion == 1 &&
            !id.isEmpty && id.count <= 64 &&
            !result.isEmpty &&
            !text.isEmpty && text.count <= 500 &&
            (weightKilograms.map { $0.isFinite && $0 >= 0 } ?? true) &&
            (allowedKilograms.map { $0.isFinite && $0 > 0 } ?? true) &&
            time.isFinite && time > 0
    }
}

/// Der Hinweis, warum ein Gegenstand nicht bewegt wurde. Er bleibt stehen, bis
/// ihn jemand bestätigt oder ein späterer Griff gelingt.
enum GraspNotice {
    static func pending(report: GraspReport?, confirmedID: String?) -> GraspReport? {
        guard let report, report.isValid,
              report.result != GraspReport.succeeded,
              report.id != confirmedID else {
            return nil
        }
        return report
    }

    static func title(_ report: GraspReport) -> String {
        switch report.result {
        case "zu_schwer":
            return "Zu schwer für den Arm"
        case "nicht_gefunden":
            return "Gegenstand nicht gefunden"
        case "nicht_erreichbar":
            return "Gegenstand nicht erreichbar"
        case "leer":
            return "Gegenstand war nicht mehr da"
        case "verloren":
            return "Gegenstand verloren"
        case "abgebrochen":
            return "Griff abgebrochen"
        default:
            return "Gegenstand nicht bewegt"
        }
    }

    static func systemImage(_ report: GraspReport) -> String {
        report.result == "zu_schwer" ? "scalemass.fill" : "exclamationmark.triangle.fill"
    }

    /// Uhrzeit des Griffs, an einem anderen Tag mit Datum.
    static func timeText(
        _ report: GraspReport,
        now: Date = Date(),
        calendar: Calendar = .current
    ) -> String {
        let date = Date(timeIntervalSince1970: report.time)
        let parts = calendar.dateComponents([.day, .month, .hour, .minute], from: date)
        let clock = String(format: "%02d:%02d", parts.hour ?? 0, parts.minute ?? 0)
        guard !calendar.isDate(date, inSameDayAs: now) else { return "\(clock) Uhr" }
        return "\(parts.day ?? 0).\(parts.month ?? 0)., \(clock) Uhr"
    }
}
