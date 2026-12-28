import SwiftUI
import UIKit

/// Das Steuerkreuz am unteren Rand, solange jemand von Hand fahren darf. Es gehört nicht zur
/// scrollenden Fläche: Dort nähme das Scrollen dem Finger die Geste weg.
struct DrivePadPanel: View {
    @EnvironmentObject private var controller: RobotController
    @Environment(\.scenePhase) private var scenePhase

    var body: some View {
        if controller.drivePadIsOffered {
            HStack(spacing: 16) {
                VStack(alignment: .leading, spacing: 10) {
                    if let hint = controller.mappingSnapshot?.hint {
                        Label(hint, systemImage: "hand.raised.fill")
                            .font(.subheadline.weight(.semibold))
                            .foregroundStyle(RobotPalette.highlight)
                    }
                    Text("HomeMY fährt, solange dein Finger auf dem Steuerkreuz liegt. "
                        + "Reagiert er nicht, lass kurz los und drücke neu.")
                        .foregroundStyle(RobotPalette.muted)
                    Label(
                        "Fahre nur mit Blick auf HomeMY. Er weicht nicht aus.",
                        systemImage: "eye.fill"
                    )
                    .foregroundStyle(RobotPalette.highlight)
                }
                .font(.caption)
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)

                DrivePad { direction in
                    controller.pressDrivePad(direction)
                }
                .frame(width: 176, height: 176)
            }
            .dynamicTypeSize(...DynamicTypeSize.xxLarge)
            .frame(maxWidth: 560)
            .padding(.horizontal, 14)
            .padding(.vertical, 10)
            .frame(maxWidth: .infinity)
            .background(RobotPalette.surfaceRaised)
            .overlay(alignment: .top) {
                Rectangle()
                    .fill(RobotPalette.line)
                    .frame(height: 1)
            }
            .onChange(of: scenePhase) { phase in
                if phase != .active {
                    controller.pressDrivePad(.released)
                }
            }
            .onDisappear {
                controller.pressDrivePad(.released)
            }
        }
    }
}

struct DrivePad: View {
    let press: (DrivePadDirection) -> Void

    /// Springt von selbst zurück, auch wenn das System die Geste abbricht, etwa bei einem Anruf.
    /// `onEnded` käme dann nie.
    @GestureState private var finger = DrivePadDirection.released

    var body: some View {
        GeometryReader { geometry in
            let radius = min(geometry.size.width, geometry.size.height) / 2
            ZStack {
                Circle()
                    .fill(RobotPalette.surface)
                Circle()
                    .stroke(
                        finger == .released ? RobotPalette.line : RobotPalette.accent,
                        lineWidth: 2
                    )
                arrow("chevron.up", isLit: finger.drive == 1)
                    .offset(y: -0.62 * radius)
                arrow("chevron.down", isLit: finger.drive == -1)
                    .offset(y: 0.62 * radius)
                arrow("arrow.counterclockwise", isLit: finger.turn == 1)
                    .offset(x: -0.62 * radius)
                arrow("arrow.clockwise", isLit: finger.turn == -1)
                    .offset(x: 0.62 * radius)
            }
            .frame(width: 2 * radius, height: 2 * radius)
            .contentShape(Circle())
            .gesture(
                DragGesture(minimumDistance: 0)
                    .updating($finger) { value, finger, _ in
                        finger = .under(
                            right: Double((value.location.x - radius) / radius),
                            up: Double((radius - value.location.y) / radius)
                        )
                    }
            )
        }
        .aspectRatio(1, contentMode: .fit)
        .onChange(of: finger) { direction in
            press(direction)
            // Wer fährt, schaut auf den Roboter: Den Wechsel der Richtung spürt man.
            UISelectionFeedbackGenerator().selectionChanged()
        }
        .accessibilityElement()
        .accessibilityLabel("Steuerkreuz")
        .accessibilityValue(finger.text)
        .accessibilityHint("Gedrückt halten. HomeMY fährt, solange der Finger darauf liegt.")
        .accessibilityAddTraits(.allowsDirectInteraction)
    }

    private func arrow(_ systemImage: String, isLit: Bool) -> some View {
        Image(systemName: systemImage)
            .font(.title2.weight(.bold))
            .foregroundStyle(isLit ? RobotPalette.accent : RobotPalette.muted)
    }
}

#Preview {
    DrivePad { _ in }
        .frame(width: 176, height: 176)
        .padding()
        .background(RobotPalette.background)
}
