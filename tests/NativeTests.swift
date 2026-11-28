import Foundation

@main
struct NativeTests {
    static var checks = 0

    static func check(_ condition: @autoclosure () throws -> Bool, _ message: String) throws {
        checks += 1
        if try !condition() { throw NSError(domain: message, code: checks) }
    }

    static func rejects(_ operation: () throws -> Void, _ message: String) throws {
        var failed = false
        do { try operation() } catch { failed = true }
        try check(failed, message)
    }

    static func main() throws {
        let fm = FileManager.default
        let temporary = fm.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try fm.createDirectory(at: temporary, withIntermediateDirectories: true)
        defer { try? fm.removeItem(at: temporary) }
        let savesURL = temporary.appendingPathComponent("Saves", isDirectory: true)
        let store = try SaveStore(directory: savesURL)
        try check(try store.call("readFile", arguments: ["file1.rpgsave"]) is NSNull, "Missing save must return null")
        let contents = "Compressed-format-is-opaque/中文/+/=="
        try check(try store.call("writeFile", arguments: ["file1.rpgsave", contents]) as? Bool == true, "Write succeeds")
        let rebooted = try SaveStore(directory: savesURL)
        try check(try rebooted.call("readFile", arguments: ["file1.rpgsave"]) as? String == contents, "Cold-launch persistence")
        try check(try store.call("exists", arguments: ["file1.rpgsave"]) as? Bool == true, "Exists returns boolean")
        try check((try store.call("getFileMeta", arguments: ["file1.rpgsave"]) as? String)?.contains("|") == true, "Android metadata compatibility")
        _ = try store.call("writeFile", arguments: ["file1.rpgsave.bak", contents])
        _ = try store.call("writeFile", arguments: ["common.rpgsave", "CommonSave"])
        try check((try store.call("listFiles", arguments: []) as? String)?.split(separator: "\n").count == 3, "Newline listing compatibility")
        _ = try store.call("delete", arguments: ["file1.rpgsave"])
        try check(try store.call("exists", arguments: ["file1.rpgsave"]) as? Bool == false, "Delete")
        try check(try store.call("readFile", arguments: ["file1.rpgsave.bak"]) as? String == contents, "Backup survives delete")
        for path in ["../global.rpgsave", "/tmp/file1.rpgsave", "nested/file1.rpgsave", "config.json", "file0.rpgsave"] {
            try rejects({ _ = try store.call("writeFile", arguments: [path, "bad"]) }, "Reject path: \(path)")
        }
        let outside = temporary.appendingPathComponent("outside")
        try Data("safe".utf8).write(to: outside)
        try fm.createSymbolicLink(at: savesURL.appendingPathComponent("global.rpgsave"), withDestinationURL: outside)
        try rejects({ _ = try store.call("writeFile", arguments: ["global.rpgsave", "bad"]) }, "Reject symlink escape")
        try check(try String(contentsOf: outside) == "safe", "Outside content preserved")
        try rejects({ _ = try store.call("unknown", arguments: ["config.rpgsave"]) }, "Reject unknown operation")
        try rejects({ _ = try store.call("writeFile", arguments: ["config.rpgsave", String(repeating: "x", count: SaveStore.maximumBytes + 1)]) }, "Reject oversized save")

        let root = temporary.appendingPathComponent("Game", isDirectory: true)
        try fm.createDirectory(at: root, withIntermediateDirectories: true)
        try Data("0123456789".utf8).write(to: root.appendingPathComponent("sound.ogg"))
        try Data("首页".utf8).write(to: root.appendingPathComponent("index.html"))
        try fm.createSymbolicLink(at: root.appendingPathComponent("escape"), withDestinationURL: outside)
        func response(_ target: String, method: String = "GET", range: String = "") -> HTTPFileResponse {
            let request = "\(method) \(target) HTTP/1.1\r\nHost: localhost\r\n\(range.isEmpty ? "" : "Range: \(range)\r\n")\r\n"
            return HTTPFileResponse(request: Data(request.utf8), root: root)
        }
        func header(_ response: HTTPFileResponse) -> String { String(decoding: response.header, as: UTF8.self) }
        try check(header(response("/")).contains("200 OK"), "Default index")
        try check(String(decoding: response("/").body, as: UTF8.self) == "首页", "UTF-8 index")
        try check(header(response("/sound.ogg")).contains("audio/ogg"), "Ogg MIME")
        try check(response("/sound.ogg", method: "HEAD").body.isEmpty, "HEAD has no body")
        try check(header(response("/sound.ogg", method: "HEAD")).contains("Content-Length: 10"), "HEAD resource length")
        try check(String(decoding: response("/sound.ogg", range: "bytes=2-4").body, as: UTF8.self) == "234", "Audio byte range")
        try check(header(response("/sound.ogg", range: "bytes=2-4")).contains("Content-Range: bytes 2-4/10"), "Range metadata")
        try check(String(decoding: response("/sound.ogg", range: "bytes=-3").body, as: UTF8.self) == "789", "Suffix range")
        try check(String(decoding: response("/sound.ogg", range: "bytes=8-").body, as: UTF8.self) == "89", "Open-ended range")
        try check(header(response("/sound.ogg", range: "bytes=20-30")).contains("416"), "Invalid range")
        try check(header(response("/sound.ogg", range: "bytes=0-1,3-4")).contains("416"), "Unsupported multi-range")
        try check(header(response("/missing")).contains("404"), "Missing resource")
        try check(header(response("/../outside")).contains("403"), "Traversal rejected")
        try check(header(response("/%2e%2e/outside")).contains("403"), "Encoded traversal rejected")
        try check(header(response("/escape")).contains("403"), "Asset symlink rejected")
        try check(header(response("/sound.ogg", method: "POST")).contains("405"), "Writes disallowed")
        try check(header(response("/sound.ogg?v=1")).contains("200"), "Query stripped")
        try check(header(response("http://example.org/sound.ogg")).contains("400"), "Absolute URL rejected")
        print("Native save/HTTP checks passed: \(checks)")
    }
}
