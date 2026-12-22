import Foundation
import FreefallClient
import FreefallCore
import SwiftUI

/// Run the exact Python streaming adapter that plans actions. The probe has
/// no session, screen access or command executor. Its token goes via env only.
struct JarvisProbe: Decodable, Sendable {
    var models: [String]?
    var ok: Bool?
    var error: String?

    static func run(endpoint: JarvisLabs, model: String?, token: String?) -> Self {
        let failure = Self(error: "Could not run the GPU check. Verify the Freefall Python installation.")
        do {
            let command = try BrainProcess.tool(["jarvislabs"] + (model.map { ["--model", $0] } ?? []))
            let process = Process(), pipe = Pipe()
            process.executableURL = URL(fileURLWithPath: command.executable)
            process.arguments = command.arguments
            process.environment = endpoint.environment(base: ProcessInfo.processInfo.environment, token: token)
            process.standardInput = FileHandle.nullDevice
            process.standardOutput = pipe
            process.standardError = FileHandle.nullDevice
            try process.run()
            let data = pipe.fileHandleForReading.readDataToEndOfFile()
            process.waitUntilExit()
            let result = try JSONDecoder().decode(Self.self, from: data)
            return process.terminationStatus == 0 || result.error != nil ? result : failure
        } catch { return failure }
    }
}

struct JarvisSetup: View {
    @ObservedObject var state: AppState
    @Binding var editing: Bool
    @Environment(\.onboardingStatic) private var isStatic
    @ViewState private var address: String
    @ViewState private var model: String
    @ViewState private var token = ""
    @ViewState private var models: [String] = []
    @ViewState private var savedToken = false
    @ViewState private var message = ""
    @ViewState private var failed = false
    @ViewState private var request: Task<Void, Never>?

    init(state: AppState, editing: Binding<Bool> = .constant(false)) {
        self.state = state
        _editing = editing
        _address = State(initialValue: state.jarvis.baseURL)
        _model = State(initialValue: state.model)
    }

    var endpoint: JarvisLabs? { JarvisLabs(address) }
    var modelID: String { model.trimmingCharacters(in: .whitespacesAndNewlines) }
    var enteredToken: String { token.trimmingCharacters(in: .whitespacesAndNewlines) }
    var validModel: Bool {
        modelID.range(of: #"^[\w./:@+][\w./:@+-]{0,239}$"#, options: .regularExpression) != nil
    }
    var dirty: Bool { endpoint != state.jarvis || modelID != state.model || !enteredToken.isEmpty }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 10) {
                Button("Connect GPU", action: state.showGPU).buttonStyle(.borderedProminent)
                Text("Paste your JarvisLabs SSH command, or configure a model API below.")
                    .font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
            Grid(alignment: .leading, horizontalSpacing: 12, verticalSpacing: 8) {
                GridRow {
                    Text("API base")
                    TextField("https://…/v1", text: $address)
                        .accessibilityLabel("GPU API base URL")
                }
                GridRow {
                    Text("Token")
                    HStack {
                        SecureField(savedToken ? "Saved in Keychain · type to replace" : "Optional model server token", text: $token)
                            .accessibilityLabel("Model server token")
                        if savedToken { Button("Forget", action: forget) }
                    }
                }
                GridRow {
                    Text("Model")
                    HStack {
                        TextField("Served model ID", text: $model).accessibilityLabel("GPU model ID")
                        if !models.isEmpty {
                            Menu("Choose") {
                                ForEach(models, id: \.self) { id in Button(id) { model = id } }
                            }.fixedSize()
                        }
                    }
                }
            }
            .font(.callout).textFieldStyle(.roundedBorder)
            HStack(spacing: 10) {
                Button("Find models") { check(list: true) }.disabled(endpoint == nil)
                Button("Test & save") { check(list: false) }
                    .buttonStyle(.borderedProminent).disabled(endpoint == nil || !validModel)
                if request != nil { ProgressView().controlSize(.small) }
                Spacer()
                Button("Save offline") { save(tested: false) }
                    .disabled(endpoint == nil || !validModel || (!dirty && state.jarvisConfigured))
            }
            .buttonStyle(.bordered)
            if endpoint == nil {
                note("Use HTTPS or a local SSH tunnel ending in /v1. Remove credentials, query strings and fragments.", true)
            } else if !validModel {
                note("Enter the model ID served on your GPU.", true)
            } else if !message.isEmpty {
                note(message, failed)
            } else {
                note("Test sends a colored square, never your screen. Use the model token only. Your JarvisLabs account key stays out of this app.", false)
            }
        }
        .disabled(request != nil || state.gpuBusy)
        .onChange(of: state.gpuRevision) { _, _ in
            request?.cancel()
            request = nil
            address = state.jarvis.baseURL
            model = state.model
            token = ""
            models = []
            message = ""
            refreshToken()
        }
        .onAppear { refreshToken() }
        .onChange(of: address) { _, _ in
            models = []
            token = ""
            message = ""
            refreshToken()
        }
        .onChange(of: token) { _, newValue in
            if !newValue.isEmpty { message = "" }
        }
        .onChange(of: model) { _, _ in message = "" }
        .onChange(of: dirty || request != nil || state.gpuBusy, initial: true) { _, value in editing = value }
        .onDisappear { request?.cancel(); request = nil; token = ""; editing = false }
    }

    func note(_ text: String, _ error: Bool) -> some View {
        Text(text).font(.callout).foregroundStyle(error ? Color.red : .secondary)
            .fixedSize(horizontal: false, vertical: true)
    }

    func refreshToken() {
        savedToken = !isStatic && endpoint.map { KeychainStore.has(account: $0.account) } == true
    }

    func fail(_ reason: String) { failed = true; message = reason }

    func forget() {
        guard let endpoint, KeychainStore.delete(account: endpoint.account) else {
            return fail("Could not remove the saved token.")
        }
        savedToken = false
        token = ""
        failed = false
        message = "Token removed from Keychain."
        if endpoint == state.jarvis { state.applyBrainSettings() }
    }

    func save(tested: Bool) {
        guard let endpoint, validModel, state.usesJarvis else { return }
        if !enteredToken.isEmpty {
            guard KeychainStore.save(enteredToken, account: endpoint.account) else {
                return fail("Could not save the token in Keychain.")
            }
            savedToken = true
            token = ""
        }
        state.configureJarvis(endpoint, modelID: modelID)
        failed = false
        message = tested ? "Saved. The model streamed the correct color." : "Saved without testing the connection."
    }

    func check(list: Bool) {
        guard let endpoint, request == nil else { return }
        let id = list ? nil : modelID
        let secret = enteredToken.isEmpty ? KeychainStore.read(account: endpoint.account) : enteredToken
        failed = false
        message = list ? "Looking for models…" : "Testing vision and streaming…"
        request = Task {
            let result = await Task.detached(priority: .userInitiated) {
                JarvisProbe.run(endpoint: endpoint, model: id, token: secret)
            }.value
            guard !Task.isCancelled, state.usesJarvis else { return }
            request = nil
            if let error = result.error { return fail(error) }
            if list, let found = result.models, !found.isEmpty {
                models = found
                if found.count == 1 { model = found[0] }
                message = found.count == 1 ? "One model found. Test it before use." : "Choose one of \(found.count) models."
            } else if !list, result.ok == true {
                save(tested: true)
            } else { fail("No usable response from the model API.") }
        }
    }
}
