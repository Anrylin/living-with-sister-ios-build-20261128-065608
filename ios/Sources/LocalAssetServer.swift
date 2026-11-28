import Foundation
import Network

final class LocalAssetServer {
    private let root: URL
    private let queue = DispatchQueue(label: "ios.game.assets", qos: .userInitiated)
    private var listener: NWListener?
    private var connections: [UUID: NWConnection] = [:]

    init(root: URL) { self.root = root }

    func start(completion: @escaping (Result<URL, Error>) -> Void) throws {
        let parameters = NWParameters.tcp
        parameters.requiredLocalEndpoint = .hostPort(host: "127.0.0.1", port: .any)
        let listener = try NWListener(using: parameters)
        self.listener = listener
        var completed = false
        listener.stateUpdateHandler = { [weak listener] state in
            switch state {
            case .ready:
                guard !completed, let port = listener?.port,
                      let url = URL(string: "http://127.0.0.1:\(port.rawValue)/") else { return }
                completed = true
                DispatchQueue.main.async { completion(.success(url)) }
            case .failed(let error):
                guard !completed else { return }
                completed = true
                DispatchQueue.main.async { completion(.failure(error)) }
            default: break
            }
        }
        listener.newConnectionHandler = { [weak self] connection in self?.accept(connection) }
        listener.start(queue: queue)
    }

    private func accept(_ connection: NWConnection) {
        let id = UUID()
        connections[id] = connection
        connection.stateUpdateHandler = { [weak self] state in
            switch state {
            case .failed, .cancelled: self?.connections.removeValue(forKey: id)
            default: break
            }
        }
        connection.start(queue: queue)
        queue.asyncAfter(deadline: .now() + 30) { [weak connection] in connection?.cancel() }
        receive(connection, bytes: Data())
    }

    private func receive(_ connection: NWConnection, bytes: Data) {
        connection.receive(minimumIncompleteLength: 1, maximumLength: 16 * 1024) { [weak self] data, _, done, error in
            guard let self else { connection.cancel(); return }
            var request = bytes
            if let data { request.append(data) }
            guard request.count <= 16 * 1024, error == nil else { connection.cancel(); return }
            if request.range(of: Data("\r\n\r\n".utf8)) != nil {
                let response = HTTPFileResponse(request: request, root: self.root)
                connection.send(content: response.header, completion: .contentProcessed { error in
                    guard error == nil else { connection.cancel(); return }
                    connection.send(content: response.body, completion: .contentProcessed { _ in connection.cancel() })
                })
            } else if done { connection.cancel() }
            else { self.receive(connection, bytes: request) }
        }
    }

    func stop() {
        queue.async { [self] in
            listener?.cancel()
            listener = nil
            for connection in connections.values { connection.cancel() }
            connections.removeAll()
        }
    }
}
