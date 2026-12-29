import Foundation

/// Was auf dem Steuerkreuz der App gedrückt ist. Die App sagt nur, wohin;
/// wie schnell HomeMY fährt, bestimmt allein der Roboter
/// (`contracts/hardware/manual-drive.md`).
struct DrivePadDirection: Equatable, Sendable {
    /// 1 vorwärts, -1 rückwärts.
    let drive: Int
    /// 1 nach links, -1 nach rechts.
    let turn: Int

    static let released = DrivePadDirection(drive: 0, turn: 0)

    /// Bis hierher ist es die Mitte, als Anteil des Radius: Dort liegt keine Richtung.
    static let middle = 0.22
    /// Weiter draußen liegt der Finger nicht mehr auf dem Steuerkreuz. Wer auf den
    /// Roboter schaut, rutscht leicht ein Stück hinaus.
    static let outside = 1.35
    /// So weit neben einer Achse, in Grad, zählt noch nur diese. Dazwischen gelten beide,
    /// wie auf dem Steuerkreuz des Controllers: Er fährt einen Bogen.
    static let axisDegrees = 30.0

    /// Die Richtung unter dem Finger. `right` und `up` zählen von der Mitte aus, als Anteil des Radius.
    static func under(right: Double, up: Double) -> DrivePadDirection {
        let away = (right * right + up * up).squareRoot()
        guard away >= middle, away <= outside else {
            return .released
        }
        let across = sin(axisDegrees * .pi / 180) * away
        return DrivePadDirection(
            drive: abs(up) > across ? (up > 0 ? 1 : -1) : 0,
            turn: abs(right) > across ? (right > 0 ? -1 : 1) : 0
        )
    }

    var text: String {
        switch (drive, turn) {
        case (1, 0): return "vorwärts"
        case (-1, 0): return "rückwärts"
        case (0, 1): return "nach links drehen"
        case (0, -1): return "nach rechts drehen"
        case (1, 1): return "vorwärts im Bogen nach links"
        case (1, -1): return "vorwärts im Bogen nach rechts"
        case (-1, _): return "rückwärts im Bogen"
        default: return "losgelassen"
        }
    }
}

/// Was die App dem Roboter als Nächstes über das Steuerkreuz sagt und wann.
///
/// Der Roboter fährt nur, solange er das hier hört: Solange jemand drückt, sagt die
/// App es gut zwanzigmal je Sekunde. Sonst sagt sie ab und zu „losgelassen“, damit der
/// Roboter weiß, dass sie da ist, und jeden Druck von Anfang an hört.
struct DrivePadTalk: Equatable, Sendable {
    static let whilePressed: TimeInterval = 0.035
    static let whileReleased: TimeInterval = 0.5

    private(set) var direction = DrivePadDirection.released
    private var liftedSinceSaid = true
    private var saidAt: TimeInterval?

    mutating func press(_ wanted: DrivePadDirection) {
        if wanted == .released, direction != .released {
            liftedSinceSaid = true
        }
        direction = wanted
    }

    /// `nil`: Gerade ist nichts zu sagen. Auch wer nur ganz kurz losgelassen hat, während die
    /// Verbindung stockte, hat losgelassen: Das kommt immer zuerst.
    mutating func next(now: TimeInterval, isOffered: Bool) -> DrivePadDirection? {
        if !isOffered {
            press(.released)
        }
        if liftedSinceSaid {
            liftedSinceSaid = false
            saidAt = now
            return .released
        }
        let pause = direction == .released ? Self.whileReleased : Self.whilePressed
        guard isOffered, now - (saidAt ?? -.infinity) >= pause else {
            return nil
        }
        saidAt = now
        return direction
    }
}

/// Sekunden seit dem Beginn einer Verbindung. Diese Uhr stellt niemand, und sie läuft
/// weiter, auch wenn das iPhone schläft.
struct ConnectionClock: Sendable {
    private let began = ContinuousClock.now

    var seconds: TimeInterval {
        let passed = began.duration(to: .now).components
        return Double(passed.seconds) + Double(passed.attoseconds) * 1e-18
    }
}

enum DrivePadPolicy {
    /// Das Steuerkreuz erscheint nur, solange der Roboter frisch bestätigt, dass jemand
    /// von Hand fahren darf, mit oder ohne neue Karte.
    static func isOffered(
        connected: Bool,
        statusIsFresh: Bool,
        snapshot: MappingModeSnapshot?,
        commandPending: Bool,
        stopPending: Bool
    ) -> Bool {
        connected && !commandPending && !stopPending &&
            MappingModePolicy.isConfirmedOn(statusIsFresh: statusIsFresh, snapshot: snapshot)
    }
}
