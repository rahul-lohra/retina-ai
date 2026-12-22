import Foundation
import FreefallClient
import FreefallCore
import SwiftUI

/// The helper receives a JSON request on stdin, never a shell command line.
/// Only fixed, structured progress messages are shown to the user.
enum JarvisConnector {
    struct Request: Encodable, Sendable {
        var command: String
        var action = "connect"
        var approval: [String]?
    }

    struct Event: Decodable, Sendable {
        enum Kind: String, Decodable { case progress, verify, ready, stopped, error }
        var kind: Kind
        var message: String
        var address: String?
        var fingerprint: String?

        var approval: [String]? {
            guard kind == .verify, let address, let fingerprint else { return nil }
            return [address, fingerprint]
        }
    }

    static var root: URL {
        let nearby = BrainLaunch.rootNextTo(bundlePath: Bundle.main.bundlePath)
        let path = BrainProcess.readInstall()?.root ?? nearby
        return URL(fileURLWithPath: path, isDirectory: true)
    }

    static var saved: String {
        guard let raw = try? String(contentsOf: root.appendingPathComponent(".env.jarvis"), encoding: .utf8)
        else { return "" }
        let value = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        return value.range(of: #"^(-p [0-9]{1,5} )?ubuntu@[A-Za-z0-9.-]{1,253}$"#, options: .regularExpression) == nil ? "" : value
    }

    static func run(_ request: Request, progress: @MainActor @Sendable (Event) -> Void) async -> Event {
        let failure = Event(kind: .error, message: "Could not run the GPU connector. Check the Freefall checkout and its Python environment.")
        let process = Process(), input = Pipe(), output = Pipe()
        let directory = root
        process.currentDirectoryURL = directory
        process.executableURL = directory.appendingPathComponent(".venv/bin/python")
        process.arguments = ["-I", "-m", "freefall.jarvis_ssh", "app"]
        process.environment = BrainLaunch.childEnvironment(base: ProcessInfo.processInfo.environment, keys: [:])
        process.standardInput = input
        process.standardOutput = output
        process.standardError = FileHandle.nullDevice
        do {
            let data = try JSONEncoder().encode(request)
            try process.run()
            try input.fileHandleForWriting.write(contentsOf: data)
            try input.fileHandleForWriting.close()
            var last: Event?
            for try await line in output.fileHandleForReading.bytes.lines {
                let event = try JSONDecoder().decode(Event.self, from: Data(line.utf8))
                if event.kind == .progress { await progress(event) } else { last = event }
            }
            process.waitUntilExit()
            guard let last, process.terminationStatus == 0 || last.kind == .error else { return failure }
            return last
        } catch {
            try? input.fileHandleForWriting.close()
            if process.isRunning { process.terminate() }
            return failure
        }
    }
}

struct JarvisGPUWindow: View {
    @ObservedObject var state: AppState
    @ViewState private var command = ""
    @ViewState private var saved = JarvisConnector.saved
    @ViewState private var event: JarvisConnector.Event?
    @FocusState private var focused: Bool

    private var input: String { command.trimmingCharacters(in: .whitespacesAndNewlines) }
    private var editedCommand: Binding<String> {
        Binding(get: { command }, set: { command = $0; event = nil })
    }
    private var verifying: Bool { event?.approval != nil }
    private var blocked: Bool { state.gpuBusy || state.gpuInUse || !state.usesJarvis }

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack(spacing: 12) {
                Image(systemName: "cpu").font(.system(size: 24)).foregroundStyle(P.canopy)
                    .frame(width: 44, height: 44)
                    .background(P.canopy.opacity(0.12), in: RoundedRectangle(cornerRadius: 12))
                VStack(alignment: .leading, spacing: 3) {
                    Text("JarvisLabs GPU").font(.title2.bold())
                    Text("Qwen3-VL-8B-Instruct  ·  Private SSH tunnel").font(.callout).foregroundStyle(.secondary)
                }
            }
            VStack(alignment: .leading, spacing: 6) {
                Text("SSH command").font(.headline)
                TextField("ssh -o StrictHostKeyChecking=no ubuntu@…", text: editedCommand)
                    .textFieldStyle(.roundedBorder).font(.system(.body, design: .monospaced))
                    .controlSize(.large).focused($focused).disabled(state.gpuBusy)
                    .accessibilityLabel("JarvisLabs SSH command")
                if saved.isEmpty {
                    Text("Paste the command from your running instance. This Mac uses ~/.ssh/jarvis.")
                        .font(.callout).foregroundStyle(.secondary)
                } else {
                    Text("Leave blank to reuse \(saved)").font(.callout).foregroundStyle(.secondary)
                        .lineLimit(1).truncationMode(.middle)
                }
            }
            status
            Spacer(minLength: 0)
            Divider()
            HStack {
                Button("Disconnect") { start(stop: true) }
                    .disabled(blocked || saved.isEmpty || verifying)
                    .help("Stop Freefall’s Qwen service and close the saved SSH tunnel. The VM stays running.")
                Spacer()
                if verifying {
                    Button("Cancel") { event = nil }.disabled(state.gpuBusy)
                }
                Button(verifying ? "Trust & Connect" : "Connect GPU") { start() }
                    .buttonStyle(.borderedProminent).controlSize(.large)
                    .keyboardShortcut(verifying ? nil : .defaultAction)
                    .disabled(blocked || (input.isEmpty && saved.isEmpty))
            }
        }
        .padding(22)
        .frame(width: 500, height: 394)
        .onAppear { saved = JarvisConnector.saved; focused = true }
    }

    @ViewBuilder var status: some View {
        VStack(alignment: .leading, spacing: 8) {
            if !state.usesJarvis {
                Text("Select JarvisLabs in Settings → Models to connect.").foregroundStyle(.secondary)
            } else if state.gpuInUse && !state.gpuBusy {
                Text("Finish the active task or stop recording before changing GPU connections.")
            } else if let event {
                HStack(alignment: .top, spacing: 9) {
                    switch event.kind {
                    case .progress: ProgressView().controlSize(.small)
                    case .error: Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(.red)
                    case .verify: Image(systemName: "lock.shield").foregroundStyle(.orange)
                    case .ready: Image(systemName: "checkmark.circle.fill").foregroundStyle(.green)
                    case .stopped: Image(systemName: "power")
                    }
                    Text(event.message).fixedSize(horizontal: false, vertical: true)
                }
                if verifying, let key = event.fingerprint, let address = event.address {
                    Text(address).lineLimit(1).truncationMode(.middle)
                    Text(key).font(.system(.caption, design: .monospaced)).textSelection(.enabled)
                    Text("ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub")
                        .font(.system(.caption, design: .monospaced)).textSelection(.enabled)
                } else if event.kind == .ready {
                    Text("Disconnecting leaves the VM running. Pause it in JarvisLabs to stop billing.")
                        .foregroundStyle(.secondary)
                }
            } else {
                Text("Freefall starts the cached model and checks it with a generated image. Your current screen stays out of the test.")
                Text("When you run a task, this GPU receives the screen content you share with Freefall.")
                    .foregroundStyle(.secondary)
            }
        }
        .font(.callout)
        .fixedSize(horizontal: false, vertical: true)
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.secondary.opacity(0.08), in: RoundedRectangle(cornerRadius: 10))
    }

    private func start(stop: Bool = false) {
        guard !blocked else { return }
        guard input.utf8.count <= 1024 || stop else {
            event = .init(kind: .error, message: "Paste only the SSH command.")
            return
        }
        if !stop && KeychainStore.has(account: JarvisLabs.tunnel.account) {
            event = .init(kind: .error, message: "This tunnel has a saved model token. Remove it in Settings → Models before connecting a different GPU.")
            return
        }
        let request = JarvisConnector.Request(command: stop ? "" : input, action: stop ? "stop" : "connect",
                                              approval: stop ? nil : event?.approval)
        state.gpuBusy = true
        event = .init(kind: .progress, message: stop ? "Disconnecting…" : "Checking the SSH command…")
        Task { @MainActor in
            let result = await JarvisConnector.run(request) { update in event = update }
            if result.kind == .ready {
                saved = result.address ?? JarvisConnector.saved
                state.useConnectedGPU()
                command = ""
            }
            event = result
            state.gpuBusy = false
        }
    }
}
