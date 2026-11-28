import Foundation

/// Synchronous file operations preserve RPG Maker MV's synchronous save contract.
final class SaveStore {
    let directory: URL
    private let fm = FileManager.default
    static let maximumBytes = 32 * 1024 * 1024

    init(directory: URL) throws {
        self.directory = directory
        try fm.createDirectory(at: directory, withIntermediateDirectories: true)
    }

    private func file(_ name: String) throws -> URL {
        let pattern = #"^(file[1-9][0-9]*|global|config|common)\.rpgsave(\.bak)?$"#
        guard name.range(of: pattern, options: .regularExpression) != nil else {
            throw CocoaError(.fileWriteInvalidFileName)
        }
        let result = directory.appendingPathComponent(name)
        // Files imported using the Files app must not redirect writes elsewhere.
        guard result.resolvingSymlinksInPath().deletingLastPathComponent().standardizedFileURL
                == directory.resolvingSymlinksInPath().standardizedFileURL else {
            throw CocoaError(.fileWriteInvalidFileName)
        }
        return result
    }

    func call(_ operation: String, arguments: [String]) throws -> Any {
        if operation == "getSaveDir" { return directory.path }
        if operation == "listFiles" {
            return try fm.contentsOfDirectory(atPath: directory.path)
                .filter { (try? file($0)) != nil }.sorted().joined(separator: "\n")
        }
        // Upstream debug logging is optional; do not persist private save contents.
        if operation == "log" { return true }
        guard let name = arguments.first else { throw CocoaError(.fileReadInvalidFileName) }
        let url = try file(name)
        switch operation {
        case "writeFile":
            guard arguments.count == 2, let data = arguments[1].data(using: .utf8),
                  data.count <= Self.maximumBytes else { throw CocoaError(.fileWriteOutOfSpace) }
            try data.write(to: url, options: .atomic)
            return true
        case "readFile":
            guard fm.fileExists(atPath: url.path) else { return NSNull() }
            let attrs = try fm.attributesOfItem(atPath: url.path)
            guard ((attrs[.size] as? NSNumber)?.intValue ?? 0) <= Self.maximumBytes else {
                throw CocoaError(.fileReadTooLarge)
            }
            return try String(contentsOf: url, encoding: .utf8)
        case "exists": return fm.fileExists(atPath: url.path)
        case "delete":
            if fm.fileExists(atPath: url.path) { try fm.removeItem(at: url) }
            return true
        case "getFileMeta":
            guard let attrs = try? fm.attributesOfItem(atPath: url.path) else { return "" }
            let time = (attrs[.modificationDate] as? Date)?.timeIntervalSince1970 ?? 0
            return "\(Int64(time * 1000))|\((attrs[.size] as? NSNumber)?.intValue ?? 0)"
        default: throw CocoaError(.featureUnsupported)
        }
    }
}
