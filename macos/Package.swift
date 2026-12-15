// swift-tools-version: 6.0
// VideoShadows native app. Build: `swift build -c release --scratch-path <scratch>`; the .app bundle
// (with the embedded Python engine) is assembled by scripts/build_native.sh.
import PackageDescription

let strict: [SwiftSetting] = [
    .unsafeFlags(["-warnings-as-errors"]),
]

let package = Package(
    name: "VideoShadows",
    platforms: [.macOS(.v15)],
    products: [
        .executable(name: "VideoShadows", targets: ["VideoShadows"]),
    ],
    targets: [
        .target(name: "VideoShadowsCore", swiftSettings: strict),
        .target(name: "VideoShadowsUI", dependencies: ["VideoShadowsCore"], swiftSettings: strict),
        .executableTarget(name: "VideoShadows", dependencies: ["VideoShadowsUI"], swiftSettings: strict),
        .testTarget(name: "VideoShadowsCoreTests", dependencies: ["VideoShadowsCore"], exclude: ["Fixtures"], swiftSettings: strict),
        .testTarget(name: "VideoShadowsUITests", dependencies: ["VideoShadowsUI"], swiftSettings: strict),
    ],
    swiftLanguageModes: [.v6]
)
