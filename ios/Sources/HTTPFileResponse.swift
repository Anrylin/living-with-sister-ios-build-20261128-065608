import Foundation

/// Small, read-only HTTP subset for WebKit fetch, workers and media range requests.
struct HTTPFileResponse {
    let header: Data
    let body: Data

    init(request: Data, root: URL) {
        var status = "400 Bad Request"
        var headers: [String: String] = [:]
        var content = Data()
        var length = 0
        let text = String(data: request, encoding: .utf8) ?? ""
        let lines = text.components(separatedBy: "\r\n")
        let parts = (lines.first ?? "").split(separator: " ")
        let isHead = parts.first == "HEAD"
        if parts.count == 3, ["HTTP/1.1", "HTTP/1.0"].contains(String(parts[2])) {
            if parts[0] != "GET" && !isHead {
                status = "405 Method Not Allowed"
                headers["Allow"] = "GET, HEAD"
            } else if let components = URLComponents(string: String(parts[1])),
                      components.scheme == nil, components.host == nil,
                      let path = components.percentEncodedPath.removingPercentEncoding,
                      path.hasPrefix("/"), !path.contains("\0"), !path.contains("\\") {
                let base = root.resolvingSymlinksInPath().standardizedFileURL
                let relative = path == "/" ? "index.html" : String(path.dropFirst())
                let file = base.appendingPathComponent(relative).resolvingSymlinksInPath().standardizedFileURL
                let permitted = file.path.hasPrefix(base.path + "/")
                var directory: ObjCBool = false
                if !permitted {
                    status = "403 Forbidden"
                } else if FileManager.default.fileExists(atPath: file.path, isDirectory: &directory),
                          !directory.boolValue, let data = try? Data(contentsOf: file, options: .mappedIfSafe) {
                    status = "200 OK"
                    content = data
                    length = data.count
                    headers["Content-Type"] = Self.mime(file.pathExtension)
                    headers["Accept-Ranges"] = "bytes"
                    let rangeHeader = lines.dropFirst().first { $0.lowercased().hasPrefix("range:") }
                    if let rangeHeader {
                        let value = rangeHeader.dropFirst(6).trimmingCharacters(in: .whitespaces)
                        if let range = Self.byteRange(value, size: data.count) {
                            status = "206 Partial Content"
                            content = data.subdata(in: range)
                            length = content.count
                            headers["Content-Range"] = "bytes \(range.lowerBound)-\(range.upperBound - 1)/\(data.count)"
                        } else {
                            status = "416 Range Not Satisfiable"
                            headers["Content-Range"] = "bytes */\(data.count)"
                            content = Data()
                            length = 0
                        }
                    }
                } else { status = "404 Not Found" }
            }
        }
        headers["Content-Length"] = String(length)
        headers["Connection"] = "close"
        headers["Cache-Control"] = "no-store"
        headers["X-Content-Type-Options"] = "nosniff"
        headers["Content-Security-Policy"] = "default-src 'self' data: blob:; script-src 'self' 'unsafe-inline' 'unsafe-eval' blob:; style-src 'self' 'unsafe-inline'; connect-src 'self' blob:; worker-src 'self' blob:"
        self.header = Data(("HTTP/1.1 \(status)\r\n" + headers.sorted { $0.key < $1.key }
            .map { "\($0.key): \($0.value)\r\n" }.joined() + "\r\n").utf8)
        self.body = isHead ? Data() : content
    }

    static func byteRange(_ value: String, size: Int) -> Range<Int>? {
        guard size > 0, value.hasPrefix("bytes="), !value.contains(",") else { return nil }
        let parts = value.dropFirst(6).split(separator: "-", omittingEmptySubsequences: false)
        guard parts.count == 2 else { return nil }
        if parts[0].isEmpty {
            guard let suffix = Int(parts[1]), suffix > 0 else { return nil }
            return max(0, size - suffix)..<size
        }
        guard let first = Int(parts[0]), first >= 0, first < size else { return nil }
        if parts[1].isEmpty { return first..<size }
        guard let last = Int(parts[1]), last >= first else { return nil }
        return first..<(min(last, size - 1) + 1)
    }

    private static func mime(_ ext: String) -> String {
        switch ext.lowercased() {
        case "html": return "text/html; charset=utf-8"
        case "js": return "application/javascript; charset=utf-8"
        case "json": return "application/json; charset=utf-8"
        case "css": return "text/css; charset=utf-8"
        case "png": return "image/png"
        case "jpg", "jpeg": return "image/jpeg"
        case "webp": return "image/webp"
        case "ogg": return "audio/ogg"
        case "m4a": return "audio/mp4"
        case "mp4": return "video/mp4"
        case "webm": return "video/webm"
        case "woff": return "font/woff"
        case "woff2": return "font/woff2"
        case "ttf": return "font/ttf"
        case "otf": return "font/otf"
        case "wasm": return "application/wasm"
        default: return "application/octet-stream"
        }
    }
}
