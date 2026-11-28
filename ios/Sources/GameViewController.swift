import UIKit
import WebKit

final class GameViewController: UIViewController, WKUIDelegate, WKNavigationDelegate {
    private var webView: WKWebView!
    private var server: LocalAssetServer?
    private var saves: SaveStore?
    private var origin: URL?
    private let spinner = UIActivityIndicatorView(style: .large)

    override var prefersStatusBarHidden: Bool { true }
    override var prefersHomeIndicatorAutoHidden: Bool { true }
    override var supportedInterfaceOrientations: UIInterfaceOrientationMask { .landscape }
    override var preferredScreenEdgesDeferringSystemGestures: UIRectEdge { .all }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .black
        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        config.mediaTypesRequiringUserActionForPlayback = []
        config.websiteDataStore = .default()
        if let url = Bundle.main.url(forResource: "native-bridge", withExtension: "js"),
           let source = try? String(contentsOf: url, encoding: .utf8) {
            config.userContentController.addUserScript(WKUserScript(source: source,
                injectionTime: .atDocumentStart, forMainFrameOnly: true))
        }
        webView = WKWebView(frame: .zero, configuration: config)
        webView.uiDelegate = self
        webView.navigationDelegate = self
        webView.isOpaque = false
        webView.backgroundColor = .black
        webView.scrollView.isScrollEnabled = false
        webView.scrollView.bounces = false
        webView.scrollView.contentInsetAdjustmentBehavior = .never
        webView.scrollView.pinchGestureRecognizer?.isEnabled = false
        webView.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(webView)
        NSLayoutConstraint.activate([
            webView.leadingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.leadingAnchor),
            webView.trailingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.trailingAnchor),
            webView.topAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor),
            webView.bottomAnchor.constraint(equalTo: view.safeAreaLayoutGuide.bottomAnchor)
        ])
        spinner.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(spinner)
        NSLayoutConstraint.activate([spinner.centerXAnchor.constraint(equalTo: view.centerXAnchor),
                                     spinner.centerYAnchor.constraint(equalTo: view.centerYAnchor)])
        NotificationCenter.default.addObserver(self, selector: #selector(pauseGame),
            name: UIApplication.willResignActiveNotification, object: nil)
        NotificationCenter.default.addObserver(self, selector: #selector(resumeGame),
            name: UIApplication.didBecomeActiveNotification, object: nil)
        startGame()
    }

    private func startGame() {
        spinner.startAnimating()
        do {
            let documents = try FileManager.default.url(for: .documentDirectory, in: .userDomainMask,
                                                        appropriateFor: nil, create: true)
            saves = try SaveStore(directory: documents.appendingPathComponent("Saves", isDirectory: true))
            guard let root = Bundle.main.resourceURL?.appendingPathComponent("Game", isDirectory: true),
                  FileManager.default.fileExists(atPath: root.appendingPathComponent("index.html").path),
                  Bundle.main.url(forResource: "native-bridge", withExtension: "js") != nil else {
                throw NSError(domain: "IOSPort", code: 1,
                    userInfo: [NSLocalizedDescriptionKey: "游戏资源不完整，请先运行 scripts/prepare_game.py，再重新构建。"])
            }
            let server = LocalAssetServer(root: root)
            self.server = server
            try server.start { [weak self] result in
                guard let self else { return }
                switch result {
                case .success(let url):
                    self.origin = url
                    self.webView.load(URLRequest(url: url))
                case .failure(let error): self.showError(error)
                }
            }
        } catch { showError(error) }
    }

    @objc private func pauseGame() { webView.evaluateJavaScript("window.IOSGame && IOSGame.pause()", completionHandler: nil) }
    @objc private func resumeGame() { webView.evaluateJavaScript("window.IOSGame && IOSGame.resume()", completionHandler: nil) }

    private func showError(_ error: Error) {
        spinner.stopAnimating()
        let alert = UIAlertController(title: "无法启动游戏", message: error.localizedDescription, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "重试", style: .default) { [weak self] _ in
            self?.server?.stop()
            self?.startGame()
        })
        DispatchQueue.main.async { [weak self] in self?.present(alert, animated: true) }
    }

    private func isGameOrigin(_ url: URL?) -> Bool {
        guard let url, let origin else { return false }
        return url.scheme == origin.scheme && url.host == origin.host && url.port == origin.port
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if isGameOrigin(action.request.url) { decisionHandler(.allow); return }
        if action.navigationType == .linkActivated, let url = action.request.url,
           ["https", "http"].contains(url.scheme ?? "") { UIApplication.shared.open(url) }
        decisionHandler(.cancel)
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        spinner.stopAnimating()
        if UIApplication.shared.applicationState != .active { pauseGame() }
    }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) { showError(error) }
    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) { showError(error) }
    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        // Files are already committed synchronously; only the current unsaved progress is lost.
        webView.reload()
    }

    func webView(_ webView: WKWebView, runJavaScriptTextInputPanelWithPrompt prompt: String,
                 defaultText: String?, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping (String?) -> Void) {
        guard prompt.hasPrefix("__IOS_SAVE__"), frame.isMainFrame,
              isGameOrigin(frame.request.url), let saves else { completionHandler(nil); return }
        let answer: [String: Any]
        do {
            let data = Data(prompt.dropFirst("__IOS_SAVE__".count).utf8)
            guard let request = try JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let op = request["operation"] as? String,
                  let args = request["arguments"] as? [String] else { throw CocoaError(.coderInvalidValue) }
            answer = ["ok": true, "value": try saves.call(op, arguments: args)]
        } catch { answer = ["ok": false, "error": error.localizedDescription] }
        let encoded = try? JSONSerialization.data(withJSONObject: answer)
        completionHandler(encoded.flatMap { String(data: $0, encoding: .utf8) })
    }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let alert = UIAlertController(title: nil, message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "确定", style: .default) { _ in completionHandler() })
        present(alert, animated: true)
    }
    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let alert = UIAlertController(title: nil, message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "取消", style: .cancel) { _ in completionHandler(false) })
        alert.addAction(UIAlertAction(title: "确定", style: .default) { _ in completionHandler(true) })
        present(alert, animated: true)
    }

    deinit {
        NotificationCenter.default.removeObserver(self)
        server?.stop()
    }
}
