import Foundation
import FreefallCore
import Testing
@testable import FreefallApp

struct JarvisLabsTests {
    @Test func approvalIsBoundToHostAndKey() throws {
        let challenge = try JSONDecoder().decode(JarvisConnector.Event.self, from: Data(
            #"{"kind":"verify","message":"Check","address":"ubuntu@gpu","fingerprint":"SHA256:abc"}"#.utf8))
        #expect(challenge.approval == ["ubuntu@gpu", "SHA256:abc"])
        let invalid = JarvisConnector.Event(kind: .verify, message: "Missing address", fingerprint: "SHA256:abc")
        #expect(invalid.approval == nil)
        let request = JarvisConnector.Request(command: "ssh ubuntu@gpu", approval: challenge.approval)
        let data = try JSONEncoder().encode(request)
        let json = try #require(JSONSerialization.jsonObject(with: data) as? [String: Any])
        #expect(json["approval"] as? [String] == challenge.approval)
        #expect(json["action"] as? String == "connect")
    }

    @MainActor @Test func connectingBlocksTasksAndUsesVerifiedTunnel() throws {
        let suite = "ai.freefall.test.gpu.\(UUID())"
        let store = try #require(UserDefaults(suiteName: suite))
        defer { store.removePersistentDomain(forName: suite) }
        let state = AppState(store: store, preferJarvis: true)
        var changes = 0
        state.applyBrainSettings = { changes += 1 }
        var shown = 0
        state.showGPU = { shown += 1 }
        state.gpuBusy = true
        state.ask("test")
        state.startListening()
        #expect(shown == 2 && !state.listening && state.pendingText.isEmpty)
        state.gpuBusy = false
        state.useConnectedGPU()
        #expect(state.jarvisConfigured && state.jarvis == .tunnel && state.model == JarvisLabs.defaultModel)
        state.useConnectedGPU()
        #expect(changes == 1)
        state.chooseModel("OpenAI")
        let revision = state.gpuRevision
        state.useConnectedGPU()
        #expect(state.provider == "OpenAI" && state.gpuRevision == revision)
    }

    @Test func endpointRules() {
        #expect(JarvisLabs(" http://127.0.0.1:18000/ ") == .tunnel)
        #expect(JarvisLabs("http://localhost:8888/v1/")?.loopback == true)
        #expect(JarvisLabs("https://GPU.example/proxy/v1/")?.baseURL == "https://gpu.example/proxy/v1")
        for bad in ["http://gpu.example/v1", "https://user:key@gpu.example/v1", "https://gpu.example/v1?q=token",
                    "https://gpu.example/v1#bad", "ws://localhost:8765/v1", "https://gpu.example:99999/v1",
                    "http://127.0.0.1.example/v1", "https://gpu.example/v1/chat/completions", "https://gpu.example/../v1"] {
            #expect(JarvisLabs(bad) == nil, "\(bad) must be rejected")
        }
    }

    @Test func isolatedSecrets() throws {
        let gpu = try #require(JarvisLabs("https://gpu.example/v1"))
        #expect(gpu.account != JarvisLabs.tunnel.account)
        #expect(gpu.account != JarvisLabs("https://gpu.example/other/v1")?.account)
        let base = ["OPENAI_API_KEY": "a", "GEMINI_API_KEY": "b", "JL_API_KEY": "c",
                    JarvisLabs.keyEnv: "old", JarvisLabs.urlEnv: "https://old.example/v1"]
        let env = gpu.environment(base: base, token: "new", ownerToken: "owner")
        #expect(env[JarvisLabs.keyEnv] == "new")
        #expect(env[JarvisLabs.urlEnv] == gpu.baseURL)
        #expect(env[BrainLaunch.ownerTokenEnv] == "owner")
        #expect(env["FREEFALL_APP_KEYS"] == JarvisLabs.keyEnv)
        #expect(env["OPENAI_API_KEY"] == nil && env["GEMINI_API_KEY"] == nil && env["JL_API_KEY"] == nil)
        #expect(gpu.environment(base: base, token: nil)[JarvisLabs.keyEnv] == nil)
    }

    @MainActor @Test func setupAndProviderSwitching() throws {
        let suite = "ai.freefall.test.jarvis.\(UUID())"
        let store = try #require(UserDefaults(suiteName: suite))
        defer { store.removePersistentDomain(forName: suite) }
        let state = AppState(store: store, preferJarvis: true)
        state.applyBrainSettings = {}
        #expect(state.usesJarvis && !state.jarvisConfigured && !state.providerPickedForMe)
        #expect(state.brainProviderSpec == "jarvislabs:Qwen/Qwen3-VL-8B-Instruct")
        #expect(state.brainAccounts == [JarvisLabs.tunnel.account])
        #expect(state.brainArguments == ["--decider", "local", "--stt", "off"])
        #expect(state.voiceKeptLocal && state.voiceStaysLocal)
        #expect(!OnboardingView(state: state).primaryEnabled)
        state.configureJarvis(.tunnel, modelID: "vision:4b")
        #expect(OnboardingView(state: state).primaryEnabled)
        #expect(state.shownRecipients == [JarvisLabs.tunnel.recipient])
        state.consent.accept(state.shownRecipients)
        state.brainReportsSpecs = [state.providerSpec, "local", "off"]
        #expect(state.disclosureAccepted)
        let other = try #require(JarvisLabs("https://gpu.example/v1"))
        state.configureJarvis(other, modelID: "fine-tune")
        #expect(!state.disclosureAccepted)
        #expect(state.shownRecipients == [other.recipient])
        state.firstLook = true
        #expect(state.brainAccounts.isEmpty && state.jarvisForLaunch == nil)
        #expect(state.brainProviderSpec == "fake:demo")
        state.firstLook = false
        state.speechModel = "whisper:small"
        #expect(state.brainArguments == ["--stt", "whisper:small", "--decider", "local"])
        for vendor in ["OpenAI", "Anthropic", "Gemini"] {
            state.chooseModel(vendor)
            #expect(!state.usesJarvis && state.jarvisForLaunch == nil)
            #expect(!state.brainAccounts.contains(other.account))
            #expect(!state.brainArguments.contains("--decider"))
        }
        let reopened = AppState(store: store, preferJarvis: true)
        #expect(reopened.provider == "Gemini")
        reopened.chooseModel(JarvisLabs.name)
        #expect(reopened.providerSpec == "jarvislabs:fine-tune")
        #expect(reopened.jarvis == other && reopened.jarvisConfigured)
    }
}
