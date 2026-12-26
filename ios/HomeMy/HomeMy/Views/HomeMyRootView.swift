import SwiftUI

struct HomeMyRootView: View {
    @EnvironmentObject private var controller: RobotController

    var body: some View {
        VStack(spacing: 0) {
            if let notice = controller.graspNotice {
                GraspNoticeBanner(report: notice) {
                    controller.confirmGraspNotice()
                }
            }

            TabView {
                DashboardView()
                    .tabItem {
                        Label("Roboter", systemImage: "gamecontroller.fill")
                    }

                RobotMapView()
                    .tabItem {
                        Label("Karte", systemImage: "map.fill")
                    }
            }
        }
        .background(RobotPalette.surfaceRaised.ignoresSafeArea(edges: .top))
        .animation(.default, value: controller.graspNotice)
        .tint(RobotPalette.accent)
        .preferredColorScheme(.dark)
    }
}

#Preview {
    HomeMyRootView()
        .environmentObject(RobotController())
}
