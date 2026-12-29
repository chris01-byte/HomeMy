import XCTest

/// Drückt das Steuerkreuz auf einem simulierten iPhone. Die Gegenstelle ist der Mock
/// (`Tools/mock_rosbridge.py`); was bei ihm ankam, prüft danach `Tools/check_drive_pad.py`.
@MainActor
final class DrivePadUITests: XCTestCase {
    private let app = XCUIApplication()

    private var pad: XCUIElement {
        app.descendants(matching: .any)["Steuerkreuz"].firstMatch
    }

    func testHoldingDraggingAndLifting() {
        continueAfterFailure = false
        app.launchArguments = ["-homemy_bridge_url", "ws://127.0.0.1:9090/"]
        app.launch()

        let driveByHand = app.buttons["Von Hand fahren"]
        XCTAssertTrue(driveByHand.waitForExistence(timeout: 60))
        let ready = expectation(for: NSPredicate(format: "isEnabled == true"), evaluatedWith: driveByHand)
        wait(for: [ready], timeout: 30)
        XCTAssertFalse(pad.exists, "Ohne „Von Hand fahren“ gibt es kein Steuerkreuz.")

        driveByHand.tap()
        XCTAssertTrue(pad.waitForExistence(timeout: 10))
        keepPicture("steuerkreuz_roboter")
        spot(0.5, 0.15).press(forDuration: 1.5)
        spot(0.5, 0.15).press(
            forDuration: 0.5, thenDragTo: spot(0.12, 0.5), withVelocity: .slow, thenHoldForDuration: 0.5
        )

        app.tabBars.buttons["Karte"].tap()
        XCTAssertTrue(pad.waitForExistence(timeout: 10), "Beim Kartieren will man die Karte wachsen sehen.")
        keepPicture("steuerkreuz_karte")
        spot(0.88, 0.5).press(forDuration: 0.5)

        app.tabBars.buttons["Roboter"].tap()
        app.buttons["Fahren von Hand beenden"].tap()
        let gone = expectation(for: NSPredicate(format: "exists == false"), evaluatedWith: pad)
        wait(for: [gone], timeout: 30)      // ein einziger Blick darauf dauerte auf GitHub schon 9 s (29.12.2026)
    }

    /// Von links oben, als Anteil des Steuerkreuzes.
    private func spot(_ x: Double, _ y: Double) -> XCUICoordinate {
        pad.coordinate(withNormalizedOffset: CGVector(dx: x, dy: y))
    }

    /// Auf GitHub landen die Bilder auf dem Mac, der den Simulator betreibt.
    private func keepPicture(_ name: String) {
        let picture = app.screenshot()
        let attachment = XCTAttachment(screenshot: picture)
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
        if let folder = ProcessInfo.processInfo.environment["PICTURES"] {
            try? picture.pngRepresentation.write(to: URL(fileURLWithPath: folder).appendingPathComponent("\(name).png"))
        }
    }
}
