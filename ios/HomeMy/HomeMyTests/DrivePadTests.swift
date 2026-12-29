import Foundation
import Testing

@testable import HomeMy

struct DrivePadTests {
    // MARK: Was unter dem Finger liegt

    @Test(arguments: [
        (0.0, 0.8, 1, 0), (0.0, -0.8, -1, 0), (-0.8, 0.0, 0, 1), (0.8, 0.0, 0, -1),
        // Knapp neben der Achse zählt noch nur sie, dazwischen fährt er einen Bogen.
        (0.35, 0.8, 1, 0), (-0.8, -0.35, 0, 1),
        (0.6, 0.6, 1, -1), (-0.6, 0.6, 1, 1), (-0.6, -0.6, -1, 1), (0.6, -0.6, -1, -1)
    ])
    func directionUnderTheFinger(right: Double, up: Double, drive: Int, turn: Int) {
        #expect(DrivePadDirection.under(right: right, up: up) == DrivePadDirection(drive: drive, turn: turn))
    }

    @Test(arguments: [(0.0, 0.0), (0.1, 0.15), (0.0, 1.4), (-1.2, 1.2), (.nan, 0.5), (0.5, .infinity)])
    func inTheMiddleAndOutsideNothingIsPressed(right: Double, up: Double) {
        #expect(DrivePadDirection.under(right: right, up: up) == .released)
    }

    @Test
    func aThumbThatSlipsALittleBeyondTheEdgeStillDrives() {
        #expect(DrivePadDirection.under(right: 0, up: 1.2) == DrivePadDirection(drive: 1, turn: 0))
    }

    // MARK: Was die App sagt

    @Test
    func theFirstWordOfAConnectionIsReleased() {
        var talk = DrivePadTalk()
        talk.press(ahead)
        #expect(talk.next(now: 0, isOffered: true) == .released)
        #expect(talk.next(now: 0.02, isOffered: true) == nil)
        #expect(talk.next(now: 0.05, isOffered: true) == ahead)
    }

    @Test
    func whoPressesIsHeardTwentyTimesASecondAndWhoDoesNotNowAndThen() {
        var talk = DrivePadTalk()
        #expect(words(&talk, from: 0, to: 2) == 4)
        talk.press(ahead)
        #expect((20...30).contains(words(&talk, from: 2, to: 3)))
    }

    @Test
    func liftingTheFingerIsSaidAtOnce() {
        var talk = pressedTalk()
        talk.press(.released)
        #expect(talk.next(now: 1.01, isOffered: true) == .released)
        #expect(talk.next(now: 1.03, isOffered: true) == nil)
    }

    @Test
    func aShortLiftDuringAGapOfTheNetworkIsNotLost() {
        var talk = pressedTalk()
        talk.press(.released)
        talk.press(ahead)
        #expect(talk.next(now: 3, isOffered: true) == .released)
        #expect(talk.next(now: 3.05, isOffered: true) == ahead)
    }

    @Test
    func changingTheDirectionIsNoLift() {
        var talk = pressedTalk()
        let left = DrivePadDirection(drive: 0, turn: 1)
        talk.press(left)
        #expect(talk.next(now: 1.05, isOffered: true) == left)
    }

    @Test
    func whenThePadDisappearsTheAppLetsGoOnceAndIsSilentThen() {
        var talk = pressedTalk()
        #expect(talk.next(now: 1.02, isOffered: false) == .released)
        #expect(talk.next(now: 9, isOffered: false) == nil)
        #expect(talk.next(now: 9.02, isOffered: true) == .released)
    }

    @Test
    func theClockOfAConnectionRuns() async throws {
        let clock = ConnectionClock()
        let first = clock.seconds
        try await Task.sleep(nanoseconds: 30_000_000)
        #expect(first >= 0 && clock.seconds - first >= 0.03)
    }

    // MARK: Nachricht an den Roboter

    /// Genau diesen Text liest auch der Test des Roboters (`test_app_pad.py`).
    @Test
    func theRobotLearnsOnlyTheDirection() throws {
        let frame = try object(RosbridgeProtocol.drivePadFrame(
            DrivePadDirection(drive: 1, turn: -1), session: "ios-pad-1", at: 12.50049
        ))
        #expect(frame["op"] as? String == "publish")
        #expect(frame["topic"] as? String == "/homemy/app_pad/pressed_json")
        let message = try #require(frame["msg"] as? [String: Any])
        #expect(message["data"] as? String == #"{"at":12.5,"drive":1,"session":"ios-pad-1","turn":-1}"#)
    }

    @Test
    func aMessageThatTheRobotWouldRefuseIsNeverSent() {
        for (direction, session, at) in [
            (DrivePadDirection(drive: 2, turn: 0), "ios-pad-1", 1.0),
            (DrivePadDirection(drive: 0, turn: -2), "ios-pad-1", 1.0),
            (ahead, "", 1.0), (ahead, "ä", 1.0), (ahead, "ios-pad-1", -1.0), (ahead, "ios-pad-1", .nan)
        ] {
            #expect(throws: RosbridgeProtocolError.invalidCommand) {
                try RosbridgeProtocol.drivePadFrame(direction, session: session, at: at)
            }
        }
    }

    // MARK: Wann es erscheint

    @Test
    func thePadIsThereOnlyWhileTheRobotSaysThatSomebodyMayDrive() {
        #expect(offered(.driving) && offered(.active))
        #expect(!offered(.off) && !offered(nil))
        #expect(!offered(.driving, connected: false) && !offered(.driving, fresh: false))
        #expect(!offered(.driving, commandPending: true) && !offered(.driving, stopPending: true))
    }

    // MARK: Hilfen

    private let ahead = DrivePadDirection(drive: 1, turn: 0)

    private func pressedTalk() -> DrivePadTalk {
        var talk = DrivePadTalk()
        _ = talk.next(now: 0, isOffered: true)
        talk.press(ahead)
        _ = talk.next(now: 1, isOffered: true)
        return talk
    }

    private func words(_ talk: inout DrivePadTalk, from: Double, to: Double) -> Int {
        stride(from: from, to: to, by: 0.01).filter { talk.next(now: $0, isOffered: true) != nil }.count
    }

    private func offered(
        _ state: MappingModeState?,
        connected: Bool = true,
        fresh: Bool = true,
        commandPending: Bool = false,
        stopPending: Bool = false
    ) -> Bool {
        DrivePadPolicy.isOffered(
            connected: connected,
            statusIsFresh: fresh,
            snapshot: state.map {
                MappingModeSnapshot(
                    state: $0,
                    controllerConnected: false,
                    autoEndTimeoutSeconds: 300,
                    autoEndRemainingSeconds: nil,
                    lastEndReason: nil,
                    enableBlockReason: nil
                )
            },
            commandPending: commandPending,
            stopPending: stopPending
        )
    }

    private func object(_ text: String) throws -> [String: Any] {
        try #require(try JSONSerialization.jsonObject(with: Data(text.utf8)) as? [String: Any])
    }
}
