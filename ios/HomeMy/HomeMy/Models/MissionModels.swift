import Foundation

/// Zustand eines Auftrags laut `contracts/api/app-bridge.md`, Abschnitt Missions.
enum MissionState: String, Equatable, Sendable {
    case idle
    case running
    case succeeded
    case failed
    case canceled
}

enum MissionCommandKind: Equatable, Sendable {
    case goToRoom(roomID: String)
    case cancel
}

struct MissionSnapshot: Decodable, Equatable, Sendable {
    let state: MissionState
    let command: String?
    let roomID: String?
    let roomName: String?
    let phase: String?
    let attempt: Int
    let maxAttempts: Int
    let distanceRemainingMeters: Double?
    let result: String?
    /// Nur beim Bringen: was, ob er es schon hat, und wohin damit.
    let object: String?
    let carries: Bool?
    let toRoomName: String?

    enum CodingKeys: String, CodingKey {
        case state
        case command
        case roomID = "room_id"
        case roomName = "room_name"
        case phase
        case attempt
        case maxAttempts = "max_attempts"
        case distanceRemainingMeters = "distance_remaining_m"
        case result
        case object
        case carries
        case toRoomName = "to_room_name"
    }

    init(
        state: MissionState,
        command: String?,
        roomID: String?,
        roomName: String?,
        phase: String?,
        attempt: Int,
        maxAttempts: Int,
        distanceRemainingMeters: Double?,
        result: String?,
        object: String? = nil,
        carries: Bool? = nil,
        toRoomName: String? = nil
    ) {
        self.state = state
        self.command = command
        self.roomID = roomID
        self.roomName = roomName
        self.phase = phase
        self.attempt = attempt
        self.maxAttempts = maxAttempts
        self.distanceRemainingMeters = distanceRemainingMeters
        self.result = result
        self.object = object
        self.carries = carries
        self.toRoomName = toRoomName
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        let rawState = try container.decode(String.self, forKey: .state)
        guard let state = MissionState(rawValue: rawState) else {
            throw DecodingError.dataCorruptedError(
                forKey: .state,
                in: container,
                debugDescription: "Unbekannter Auftragszustand."
            )
        }
        self.state = state
        command = try container.decodeIfPresent(String.self, forKey: .command)
        roomID = try container.decodeIfPresent(String.self, forKey: .roomID)
        roomName = try container.decodeIfPresent(String.self, forKey: .roomName)
        phase = try container.decodeIfPresent(String.self, forKey: .phase)
        attempt = try container.decode(Int.self, forKey: .attempt)
        maxAttempts = try container.decode(Int.self, forKey: .maxAttempts)
        distanceRemainingMeters = try container.decodeIfPresent(
            Double.self,
            forKey: .distanceRemainingMeters
        )
        result = try container.decodeIfPresent(String.self, forKey: .result)
        object = try container.decodeIfPresent(String.self, forKey: .object)
        carries = try container.decodeIfPresent(Bool.self, forKey: .carries)
        toRoomName = try container.decodeIfPresent(String.self, forKey: .toRoomName)
    }

    static let knownCommands = Set(["go_to_room", "go_to_table", "bring"])

    var isValid: Bool {
        guard attempt >= 0, maxAttempts >= 0, attempt <= maxAttempts else {
            return false
        }
        if let distanceRemainingMeters {
            guard distanceRemainingMeters.isFinite, distanceRemainingMeters >= 0 else {
                return false
            }
        }
        if state == .idle {
            return command == nil && roomID == nil
        }
        guard let command, Self.knownCommands.contains(command), let roomID, !roomID.isEmpty, maxAttempts >= 1 else {
            return false
        }
        return true
    }
}

struct MissionStatus: Decodable, Equatable, Sendable {
    static let knownEvents = Set([
        "status",
        "go_to_room_result",
        "go_to_table_result",
        "bring_result",
        "cancel_result",
        "command_result"
    ])

    let schemaVersion: Int
    let event: String
    let ok: Bool
    let requestID: String?
    let message: String
    /// Worauf der Roboter wartet oder warum es nicht ging, in seinen Worten. Ältere Software schickt das Feld nicht.
    let hint: String?
    let mission: MissionSnapshot
    let startBlockReason: String?
    let time: Double

    enum CodingKeys: String, CodingKey {
        case schemaVersion = "schema_version"
        case event
        case ok
        case requestID = "request_id"
        case message
        case hint
        case mission
        case startBlockReason = "start_block_reason"
        case time
    }

    var isValid: Bool {
        schemaVersion == 1 &&
            MissionStatus.knownEvents.contains(event) &&
            !message.isEmpty &&
            (hint.map { !$0.isEmpty } ?? true) &&
            time.isFinite &&
            (startBlockReason.map { !$0.isEmpty } ?? true) &&
            mission.isValid
    }
}

struct PendingMissionCommand: Equatable, Sendable {
    let kind: MissionCommandKind
    let requestID: String
    let sentAt: Date
}

/// Bedienregeln für Aufträge. Wie beim Kartiermodus schaltet nur ein frischer,
/// eindeutiger Status eine Fahrt frei; im Zweifel bleibt nur das Abbrechen.
enum MissionPolicy {
    static let staleAfter: TimeInterval = 2.5
    static let commandConfirmationTimeout: TimeInterval = 4
    static let cancelResendInterval: TimeInterval = 0.4
    static let cancelConfirmationTimeout: TimeInterval = 4

    static func canGoToRoom(
        connected: Bool,
        statusIsFresh: Bool,
        status: MissionStatus?,
        roomHasGoal: Bool,
        commandPending: Bool
    ) -> Bool {
        guard connected, statusIsFresh, !commandPending, roomHasGoal,
              let status, status.isValid else {
            return false
        }
        return status.mission.state != .running && status.startBlockReason == nil
    }

    /// Abbrechen wird angeboten, solange ein Auftrag läuft oder sein Zustand
    /// unbekannt ist, aber nur, wenn der Roboter überhaupt Aufträge kennt.
    static func cancelIsOffered(
        connected: Bool,
        statusIsFresh: Bool,
        everReceived: Bool,
        snapshot: MissionSnapshot?
    ) -> Bool {
        guard connected, everReceived else { return false }
        guard statusIsFresh, let snapshot, snapshot.isValid else { return true }
        return snapshot.state == .running
    }

    static func resolution(
        of pending: PendingMissionCommand,
        with status: MissionStatus
    ) -> PendingMappingCommandResolution {
        if status.requestID == pending.requestID {
            return status.ok ? .confirmed : .refused(status.message)
        }
        if case .cancel = pending.kind, status.mission.state != .running {
            return .confirmed
        }
        return .stillPending
    }
}

/// Deutsche Anzeige der Kennungen aus dem Vertrag.
enum MissionText {
    static func state(_ snapshot: MissionSnapshot) -> String {
        if snapshot.command == "bring" {
            return bringing(snapshot)
        }
        let room = (snapshot.command == "go_to_table" ? "Tisch in " : "")
            + (snapshot.roomName ?? snapshot.roomID ?? "Raum")
        switch snapshot.state {
        case .idle:
            return "Kein Auftrag"
        case .running:
            return "Fährt zu \(room)"
        case .succeeded:
            return "\(room) erreicht"
        case .failed:
            return "\(room) nicht erreicht"
        case .canceled:
            return "Fahrt zu \(room) abgebrochen"
        }
    }

    private static func bringing(_ snapshot: MissionSnapshot) -> String {
        let object = snapshot.object.flatMap { $0.isEmpty ? nil : $0 } ?? "Etwas"
        let target = snapshot.toRoomName ?? "Ziel"
        switch snapshot.state {
        case .idle:
            return "Kein Auftrag"
        case .running where snapshot.carries == true:
            return "\(object): unterwegs nach \(target)"
        case .running:
            return "\(object): holt es in \(snapshot.roomName ?? snapshot.roomID ?? "Raum")"
        case .succeeded:
            return "\(object) steht in \(target)"
        case .failed where snapshot.carries == true:
            return "\(object) nicht abgestellt, der Arm hält es noch"
        case .failed:
            return "\(object) nicht geholt"
        case .canceled:
            return "\(object) nach \(target) bringen abgebrochen"
        }
    }

    static func phase(_ snapshot: MissionSnapshot) -> String? {
        guard snapshot.state == .running else { return nil }
        switch snapshot.phase {
        case "starting":
            return "Fahrt wird gestartet"
        case "driving":
            if let distance = snapshot.distanceRemainingMeters {
                return String(format: "unterwegs, noch %.1f m", distance)
            }
            return "unterwegs"
        case "leaving_table":
            return "fährt zuerst vom Tisch weg"
        case "approaching_table":
            return "fährt an den Tisch"
        case "taking":
            return "der Arm greift"
        case "putting_down":
            return "der Arm stellt ab"
        case "arm_to_driving_pose":
            return "der Arm macht sich bereit zum Fahren"
        case "waiting_retry":
            return "wartet und versucht es erneut (Versuch \(snapshot.attempt) von \(snapshot.maxAttempts))"
        case let .some(other):
            return other
        case .none:
            return nil
        }
    }

    /// Warum es nicht weitergeht oder ging. Der Roboter weiß es genauer als der Vertrag, seine Worte gehen vor.
    static func reason(_ status: MissionStatus) -> String? {
        status.hint ?? result(status.mission.result)
    }

    static func result(_ result: String?) -> String? {
        switch result {
        case .none, "arrived", "brought":
            return nil
        case "arm_silent", "arm_unavailable":
            return "das Programm des Arms antwortet nicht"
        case let .some(other) where other.hasPrefix("arm_"):
            return "der Arm kam nicht zurecht"
        case "app_cancel":
            return "in der App abgebrochen"
        case "mapping_started":
            return "abgebrochen, weil jemand begann, von Hand zu fahren"
        case "emergency_stop":
            return "der Not-Halt wurde gedrückt; weiter geht es erst mit einem neuen Auftrag"
        case "motor_power_lost":
            return "die Motoren waren ohne Strom, zum Beispiel durch den Not-Halt; weiter geht es erst mit einem neuen Auftrag"
        case "motor_fault":
            return "ein Fahrmotor dreht nicht mit, vielleicht klemmt ein Rad; Not-Halt drücken und wieder lösen, "
                + "weiter geht es erst mit einem neuen Auftrag"
        case "drive_lost":
            return "der Antrieb hat zu lange nicht geantwortet"
        case "localization_lost":
            return "der Roboter wusste nicht mehr sicher, wo er ist"
        case "protection_lost":
            return "dem Kollisionsschutz fehlten zu lange Daten vom L2"
        case "arms_lost":
            return "ein Arm stand zu lange draußen oder hat sich nicht gemeldet"
        case "wheels_spin":
            return "die Räder drehen durch, zum Beispiel an einer Teppichkante"
        case "too_close":
            return "steht zu dicht an etwas und weiß nicht, wie er dorthin kam; bitte mit „Von Hand fahren“ ein Stück davon wegfahren"
        case "too_tight":
            return "kommt an einer engen Stelle nicht hindurch, auch nach vielen Versuchen; bitte dort etwas zur Seite räumen"
        case "table_leave_failed":
            return "kam nicht vom Tisch weg; steht etwas hinter dem Roboter?"
        case "table_no_edge":
            return "keine Tischkante gefunden, an der er arbeiten kann"
        case "table_blocked":
            return "vor dem Tisch steht etwas im Weg, zum Beispiel ein Stuhl; rück es bitte weg"
        case "table_out_of_reach":
            return "der Gegenstand liegt zu weit von der Kante weg für den Arm; leg ihn näher heran oder versuch es von einer anderen Seite"
        case "table_not_reached", "table_invalid":
            return "kam nicht bis an den Tisch"
        case let .some(other) where other.hasPrefix("navigation_failed"):
            return "kein Weg gefunden oder Weg blockiert"
        case "goal_rejected":
            return "die Navigation hat das Ziel nicht angenommen"
        case let .some(other) where other.hasPrefix("lifecycle_"):
            return "der Roboter meldet einen Fehler oder wird ausgeschaltet"
        case let .some(other):
            return other
        }
    }

    static func blockReason(_ reason: String?) -> String? {
        switch reason {
        case .none:
            return nil
        case "busy":
            return "Es läuft schon ein Auftrag."
        case "mapping_active":
            return "HomeMY wird gerade von Hand gefahren. Das erst beenden."
        case "emergency_stop":
            return "Der Not-Halt ist gedrückt. Erst lösen, dann einen neuen Auftrag geben."
        case "drive_not_ready":
            return "Der Antrieb antwortet nicht. Ist der Not-Halt-Schalter gedrückt?"
        case "not_ready":
            return "Der Roboter ist noch nicht bereit."
        case "no_map":
            return "Es gibt noch keine gespeicherte Karte."
        case "rooms_not_bound":
            return "Die Räume gehören nicht zur geladenen Karte."
        case "not_localized":
            return "Der Roboter weiß noch nicht sicher, wo er ist. Er sucht seine Position in der Karte; das dauert einige Sekunden. "
                + "Findet er sie nicht, fahre ihn mit „Von Hand fahren“ einen Meter weiter."
        case "navigation_unavailable":
            return "Die Wegplanung ist nicht bereit."
        case "room_invalid":
            return "Der Raum hat kein gültiges Fahrziel."
        case "table_unavailable":
            return "Der Roboter kann gerade nicht an Tische fahren."
        case "arm_unavailable":
            return "Das Programm des Arms läuft nicht."
        case "hand_full":
            return "Die Hand hält noch etwas. Erst abstellen."
        case let .some(other):
            return "Fahrt derzeit nicht möglich (\(other))."
        }
    }
}
