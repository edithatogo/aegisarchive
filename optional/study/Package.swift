// swift-tools-version: 6.0

import PackageDescription

let package = Package(
    name: "AegisStudy",
    platforms: [.macOS(.v15)],
    products: [
        .library(name: "StudyCore", targets: ["StudyCore"]),
        .executable(name: "AegisStudy", targets: ["AegisStudy"]),
        .executable(name: "StudyChecks", targets: ["StudyChecks"]),
    ],
    targets: [
        .target(name: "StudyCore"),
        .executableTarget(name: "AegisStudy", dependencies: ["StudyCore"]),
        .executableTarget(name: "StudyChecks", dependencies: ["StudyCore"], path: "Tests/StudyChecks"),
    ]
)
