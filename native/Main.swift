import AppKit
import WebKit

private let bundledPythonPath: String? = {
    guard let resource = Bundle.main.resourceURL else { return nil }
    let path = resource.appendingPathComponent("runtime/bin/python3.14").path
    return FileManager.default.isExecutableFile(atPath: path) ? path : nil
}()
private let pythonPath = bundledPythonPath ?? [
    "/opt/homebrew/bin/python3", "/opt/homebrew/bin/python3.15", "/opt/homebrew/bin/python3.14",
    "/usr/local/bin/python3.15", "/usr/local/bin/python3.14", "/usr/local/bin/python3"
].first(where: FileManager.default.isExecutableFile(atPath:)) ?? "/opt/homebrew/bin/python3"
private let appearancePreferenceKey = "BranchView.appearance"
private let languagePreferenceKey = "BranchView.language"

// An explicit thread target with a draft only. No send or turn/start action.
private func quotedThreadURL(id: String, text: String) -> URL? {
    guard let target = UUID(uuidString: id), !text.isEmpty, text.unicodeScalars.count <= 2000 else { return nil }
    let quote = text.components(separatedBy: "\n").map { "> " + $0 }.joined(separator: "\n") + "\n\n"
    var parts = URLComponents()
    parts.scheme = "codex"
    parts.host = "threads"
    parts.path = "/" + target.uuidString.lowercased()
    parts.queryItems = [URLQueryItem(name: "prompt", value: quote)]
    // URLSearchParams decodes a literal '+' as a space.
    parts.percentEncodedQuery = parts.percentEncodedQuery?.replacingOccurrences(of: "+", with: "%2B")
    return parts.url
}

private func localized(_ zh: String, _ en: String) -> String {
    let preference = UserDefaults.standard.string(forKey: languagePreferenceKey)
    if preference == "zh" { return zh }
    if preference == "en" { return en }
    return (Locale.preferredLanguages.first ?? "en").hasPrefix("zh") ? zh : en
}

private enum AppearanceMode: String, CaseIterable {
    case system
    case light
    case dark

    var title: String {
        switch self {
        case .system: return localized("跟随系统", "System")
        case .light: return localized("浅色", "Light")
        case .dark: return localized("深色", "Dark")
        }
    }

    var nsAppearance: NSAppearance? {
        switch self {
        case .system: return nil
        case .light: return NSAppearance(named: .aqua)
        case .dark: return NSAppearance(named: .darkAqua)
        }
    }
}

private enum LanguageMode: String, CaseIterable {
    case system
    case zh
    case en

    var title: String {
        switch self {
        case .system: return localized("跟随系统", "System")
        case .zh: return "简体中文"
        case .en: return "English"
        }
    }
}

final class BridgeProcess {
    private let process = Process()
    private let input = Pipe()
    private let output = Pipe()
    private let queue = DispatchQueue(label: "local.zhitu.BranchView.bridge")
    private weak var webView: WKWebView?
    private var buffer = Data()
    private var stopped = false
    private var lastError: String?

    init(webView: WKWebView) {
        self.webView = webView
        process.executableURL = URL(fileURLWithPath: pythonPath)
        process.arguments = ["-I", "-B", "-u", Bundle.main.resourceURL!.appendingPathComponent("server.py").path]
        process.currentDirectoryURL = Bundle.main.resourceURL
        process.standardInput = input
        process.standardOutput = output
        process.standardError = FileHandle.nullDevice

        output.fileHandleForReading.readabilityHandler = { [weak self] handle in
            self?.read(handle.availableData)
        }
        process.terminationHandler = { [weak self] _ in
            self?.finish(error: localized("本地服务已退出", "Local reader stopped."))
        }
    }

    func start() {
        do {
            try process.run()
        } catch {
            finish(error: bundledPythonPath == nil
                ? localized("请安装支持 compression.zstd 的 Python 3.14 或更高版本，或下载内置 Python 的枝图。", "Install Python 3.14+ with compression.zstd or use the bundled release.")
                : localized("内置服务启动失败，请重新下载枝图。", "Cannot launch the bundled reader. Please download BranchView again."))
        }
    }

    func send(_ request: [String: Any]) {
        queue.async { [weak self] in
            guard let self, !self.stopped, self.process.isRunning else {
                self?.replyError(id: request["id"] as? Int, message: localized("本地服务未运行", "Local reader is not running."))
                return
            }
            do {
                let data = try JSONSerialization.data(withJSONObject: request, options: [])
                self.input.fileHandleForWriting.write(data)
                self.input.fileHandleForWriting.write(Data([10]))
            } catch {
                self.replyError(id: request["id"] as? Int, message: localized("请求编码失败", "Cannot encode the request."))
            }
        }
    }

    func stop() {
        queue.sync {
            guard !stopped else { return }
            stopped = true
            output.fileHandleForReading.readabilityHandler = nil
            try? input.fileHandleForWriting.close()
            if process.isRunning {
                process.terminate()
                process.waitUntilExit()
            }
            try? output.fileHandleForReading.close()
        }
    }

    func replayLatestError() {
        queue.async { [weak self] in
            guard let self, let message = self.lastError else { return }
            self.deliver(["error": message])
        }
    }

    func deliverResult(id: Int, result: String) {
        deliver(["id": id, "result": result])
    }

    private func read(_ data: Data) {
        guard !data.isEmpty else { return }
        queue.async { [weak self] in
            guard let self else { return }
            self.buffer.append(data)
            while let newline = self.buffer.firstIndex(of: 10) {
                let line = self.buffer.prefix(upTo: newline)
                self.buffer.removeSubrange(...newline)
                guard !line.isEmpty,
                      let object = try? JSONSerialization.jsonObject(with: line),
                      let response = object as? [String: Any] else { continue }
                self.deliver(response)
            }
        }
    }

    private func deliver(_ response: [String: Any]) {
        if var result = response["result"] as? [String: Any],
           let text = result.removeValue(forKey: "draft") as? String, let id = result["id"] as? String {
            DispatchQueue.main.async { [weak self] in
                var packet = response
                let opened = quotedThreadURL(id: id, text: text).map { NSWorkspace.shared.open($0) } ?? false
                result["opened"] = opened
                packet["result"] = result
                self?.deliver(packet)
            }
            return
        }
        guard let data = try? JSONSerialization.data(withJSONObject: response, options: []),
              let json = String(data: data, encoding: .utf8) else { return }
        DispatchQueue.main.async { [weak self] in
            guard let self, let webView = self.webView else { return }
            let script = "window.receiveNative && window.receiveNative(\(json));"
            webView.evaluateJavaScript(script, completionHandler: nil)
        }
    }

    private func replyError(id: Int?, message: String) {
        lastError = message
        var response: [String: Any] = ["error": message]
        if let id { response["id"] = id }
        deliver(response)
    }

    private func finish(error: String) {
        queue.async { [weak self] in
            guard let self, !self.stopped else { return }
            self.stopped = true
            self.lastError = error
            self.deliver(["error": error])
        }
    }
}

final class BranchWindow: NSWindow {
    var findHandler: (() -> Void)?

    override func sendEvent(_ event: NSEvent) {
        if event.type == .keyDown,
           event.modifierFlags.contains(.command),
           event.charactersIgnoringModifiers?.lowercased() == "f" {
            findHandler?()
            return
        }
        super.sendEvent(event)
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate, WKNavigationDelegate, WKScriptMessageHandler {
    private var window: BranchWindow!
    private var webView: WKWebView!
    private var bridge: BridgeProcess!
    private var appearanceItems: [AppearanceMode: NSMenuItem] = [:]
    private var languageItems: [LanguageMode: NSMenuItem] = [:]

    private var appearanceMode: AppearanceMode {
        AppearanceMode(rawValue: UserDefaults.standard.string(forKey: appearancePreferenceKey) ?? "system") ?? .system
    }

    private var languageMode: LanguageMode {
        LanguageMode(rawValue: UserDefaults.standard.string(forKey: languagePreferenceKey) ?? "system") ?? .system
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        applyAppearance(appearanceMode, notifyWebView: false)
        installMenu()
        let config = WKWebViewConfiguration()
        let controller = WKUserContentController()
        controller.add(self, name: "bridge")
        let theme = appearanceMode.rawValue
        let language = languageMode.rawValue
        let themeScript = """
        (() => {
          window.branchTheme = "\(theme)";
          window.branchLanguage = "\(language)";
          if (document.documentElement) document.documentElement.dataset.theme = window.branchTheme;
        })();
        """
        controller.addUserScript(WKUserScript(source: themeScript, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        config.userContentController = controller
        config.preferences.javaScriptCanOpenWindowsAutomatically = false

        webView = WKWebView(frame: .zero, configuration: config)
        webView.navigationDelegate = self
        webView.allowsBackForwardNavigationGestures = false
        webView.setValue(false, forKey: "drawsBackground")

        let frame = NSRect(x: 0, y: 0, width: 1280, height: 800)
        window = BranchWindow(contentRect: frame,
                              styleMask: [.titled, .closable, .miniaturizable, .resizable],
                              backing: .buffered,
                              defer: false)
        window.title = localized("枝图", "BranchView")
        window.minSize = NSSize(width: 940, height: 620)
        window.center()
        window.setFrameAutosaveName("BranchViewWindow")
        window.isReleasedWhenClosed = false
        window.delegate = self
        window.contentView = webView
        window.findHandler = { [weak self] in
            self?.webView.evaluateJavaScript("window.focusSearch && window.focusSearch();", completionHandler: nil)
        }
        window.makeKeyAndOrderFront(nil)

        bridge = BridgeProcess(webView: webView)
        bridge.start()
        loadEntry()
    }

    private func installMenu() {
        let menu = NSMenu()
        let appMenuItem = NSMenuItem()
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: localized("关于枝图", "About BranchView"), action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        appMenu.addItem(.separator())
        appMenu.addItem(withTitle: localized("退出枝图", "Quit BranchView"), action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appMenuItem.submenu = appMenu
        menu.addItem(appMenuItem)

        let displayMenuItem = NSMenuItem()
        let displayMenu = NSMenu(title: localized("显示", "Appearance"))
        for mode in AppearanceMode.allCases {
            let item = NSMenuItem(title: mode.title,
                                  action: #selector(changeAppearance(_:)),
                                  keyEquivalent: "")
            item.target = self
            item.representedObject = mode.rawValue
            appearanceItems[mode] = item
            displayMenu.addItem(item)
        }
        displayMenuItem.title = localized("显示", "Appearance")
        displayMenuItem.submenu = displayMenu
        menu.addItem(displayMenuItem)

        let languageMenuItem = NSMenuItem()
        let languageMenu = NSMenu(title: localized("语言", "Language"))
        for mode in LanguageMode.allCases {
            let item = NSMenuItem(title: mode.title, action: #selector(changeLanguage(_:)), keyEquivalent: "")
            item.target = self
            item.representedObject = mode.rawValue
            languageItems[mode] = item
            languageMenu.addItem(item)
        }
        languageMenuItem.title = localized("语言", "Language")
        languageMenuItem.submenu = languageMenu
        menu.addItem(languageMenuItem)

        let editMenuItem = NSMenuItem()
        let editMenu = NSMenu(title: localized("编辑", "Edit"))
        editMenu.addItem(withTitle: localized("撤销", "Undo"), action: #selector(UndoManager.undo), keyEquivalent: "z")
        editMenu.addItem(withTitle: localized("重做", "Redo"), action: #selector(UndoManager.redo), keyEquivalent: "Z")
        editMenu.addItem(.separator())
        editMenu.addItem(withTitle: localized("剪切", "Cut"), action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        editMenu.addItem(withTitle: localized("复制", "Copy"), action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        editMenu.addItem(withTitle: localized("粘贴", "Paste"), action: #selector(NSText.paste(_:)), keyEquivalent: "v")
        editMenu.addItem(withTitle: localized("全选", "Select All"), action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        editMenuItem.submenu = editMenu
        menu.addItem(editMenuItem)
        NSApp.mainMenu = menu
        updateAppearanceMenu()
        updateLanguageMenu()
    }

    @objc private func changeAppearance(_ sender: NSMenuItem) {
        guard let raw = sender.representedObject as? String,
              let mode = AppearanceMode(rawValue: raw) else { return }
        applyAppearance(mode)
    }

    private func updateAppearanceMenu() {
        let current = appearanceMode
        for mode in AppearanceMode.allCases {
            appearanceItems[mode]?.state = mode == current ? .on : .off
        }
    }

    private func updateLanguageMenu() {
        let current = languageMode
        for mode in LanguageMode.allCases { languageItems[mode]?.state = mode == current ? .on : .off }
    }

    @objc private func changeLanguage(_ sender: NSMenuItem) {
        guard let raw = sender.representedObject as? String, let mode = LanguageMode(rawValue: raw) else { return }
        UserDefaults.standard.set(mode.rawValue, forKey: languagePreferenceKey)
        installMenu()
        window?.title = localized("枝图", "BranchView")
        webView?.evaluateJavaScript("window.setLanguageFromNative && window.setLanguageFromNative(\(try! String(data: JSONEncoder().encode(mode.rawValue), encoding: .utf8)!));", completionHandler: nil)
    }

    private func applyAppearance(_ mode: AppearanceMode, notifyWebView: Bool = true) {
        UserDefaults.standard.set(mode.rawValue, forKey: appearancePreferenceKey)
        NSApp.appearance = mode.nsAppearance
        window?.appearance = mode.nsAppearance
        updateAppearanceMenu()
        guard notifyWebView else { return }
        let encoded = (try? JSONEncoder().encode(mode.rawValue))
            .flatMap { String(data: $0, encoding: .utf8) } ?? "\"system\""
        webView?.evaluateJavaScript("window.setAppearanceFromNative && window.setAppearanceFromNative(\(encoded));", completionHandler: nil)
    }

    private func loadEntry() {
        let resourceRoot = Bundle.main.resourceURL!
        let entry = resourceRoot.appendingPathComponent("web/index.html")
        webView.loadFileURL(entry, allowingReadAccessTo: resourceRoot.appendingPathComponent("web"))
    }

    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.name == "bridge", message.frameInfo.isMainFrame,
              let body = message.body as? [String: Any],
              let id = body["id"] as? NSNumber,
              let method = body["method"] as? String,
              !method.isEmpty else { return }
        let params = body["params"] as? [String: Any] ?? [:]
        if method == "copyQuote" {
            guard let text = params["text"] as? String, !text.isEmpty, text.unicodeScalars.count <= 2000 else {
                bridge.deliverResult(id: id.intValue, result: "failed")
                return
            }
            let quote = text.components(separatedBy: "\n").map { "> " + $0 }.joined(separator: "\n") + "\n\n"
            NSPasteboard.general.clearContents()
            let ok = NSPasteboard.general.setString(quote, forType: .string)
            bridge.deliverResult(id: id.intValue, result: ok ? "copied" : "failed")
            return
        }
        if method == "theme" {
            guard let raw = params["mode"] as? String,
                  let mode = AppearanceMode(rawValue: raw) else {
                bridge.deliverResult(id: id.intValue, result: appearanceMode.rawValue)
                return
            }
            applyAppearance(mode)
            bridge.deliverResult(id: id.intValue, result: mode.rawValue)
            return
        }
        if method == "language" {
            guard let raw = params["mode"] as? String, let mode = LanguageMode(rawValue: raw) else {
                bridge.deliverResult(id: id.intValue, result: languageMode.rawValue)
                return
            }
            UserDefaults.standard.set(mode.rawValue, forKey: languagePreferenceKey)
            installMenu()
            window?.title = localized("枝图", "BranchView")
            bridge.deliverResult(id: id.intValue, result: mode.rawValue)
            return
        }
        bridge.send(["id": id.intValue, "method": method, "params": params])
    }

    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = navigationAction.request.url,
              url.isFileURL,
              let allowed = Bundle.main.resourceURL?.appendingPathComponent("web").standardizedFileURL,
              url.standardizedFileURL.path == allowed.appendingPathComponent("index.html").path else {
            decisionHandler(.cancel)
            return
        }
        decisionHandler(.allow)
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        applyAppearance(appearanceMode)
        let encoded = (try? JSONEncoder().encode(languageMode.rawValue)).flatMap { String(data: $0, encoding: .utf8) } ?? "\"system\""
        webView.evaluateJavaScript("window.setLanguageFromNative && window.setLanguageFromNative(\(encoded));", completionHandler: nil)
        bridge?.replayLatestError()
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        loadEntry()
    }

    func windowShouldClose(_ sender: NSWindow) -> Bool {
        sender.orderOut(nil)
        return false
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        if !flag { window.makeKeyAndOrderFront(nil) }
        return true
    }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        bridge?.stop()
        return .terminateNow
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let delegate = AppDelegate()
app.delegate = delegate
app.run()
