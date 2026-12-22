import CryptoKit
import Foundation

/// The model server on a rented GPU. Even a loopback address forwards
/// screenshots off this Mac, so it always counts as a remote recipient.
public struct JarvisLabs: Equatable, Sendable {
    public static let name = "JarvisLabs"
    public static let vendor = "jarvislabs"
    public static let defaultModel = "Qwen/Qwen3-VL-8B-Instruct"
    public static let tunnel = JarvisLabs("http://127.0.0.1:18000/v1")!
    public static let keyEnv = "JARVISLABS_MODEL_API_KEY"
    public static let urlEnv = "FREEFALL_JARVISLABS_BASE_URL"
    public let baseURL: String
    public let loopback: Bool

    /// Only persist plain API addresses. Reject credentials, signed URLs,
    /// redirects to login pages, and insecure remote HTTP.
    public init?(_ value: String) {
        let raw = value.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let parts = URLComponents(string: raw, encodingInvalidCharacters: false),
              var scheme = parts.scheme, let host = parts.host?.lowercased(), !host.isEmpty,
              parts.user == nil, parts.password == nil, parts.query == nil, parts.fragment == nil,
              !raw.contains("%"), !raw.contains("\\"), !raw.contains("@"),
              parts.port.map({ (1...65535).contains($0) }) ?? true else { return nil }
        scheme = scheme.lowercased()
        loopback = ["localhost", "127.0.0.1", "[::1]", "::1"].contains(host)
        guard scheme == "https" || (scheme == "http" && loopback) else { return nil }
        var c = parts
        c.scheme = scheme
        c.host = host
        if c.path.hasSuffix("/") { c.path.removeLast() }
        if c.path.isEmpty { c.path = "/v1" }
        guard c.path.hasSuffix("/v1"), !c.path.split(separator: "/").contains(".."),
              let url = c.url else { return nil }
        baseURL = url.absoluteString
    }

    public var recipient: String { "JarvisLabs via \(baseURL)" }

    /// Scope saved tokens to one base URL. Editing the host or path can
    /// never forward the previous endpoint's credential.
    public var account: String {
        let id = SHA256.hash(data: Data(baseURL.utf8)).map { String(format: "%02x", $0) }.joined()
        return Self.keyEnv + "." + id
    }

    public func environment(base: [String: String], token: String?, ownerToken: String? = nil) -> [String: String] {
        var env = BrainLaunch.childEnvironment(base: base, keys: token.map { [Self.keyEnv: $0] } ?? [:],
                                               ownerToken: ownerToken)
        env[Self.urlEnv] = baseURL
        return env
    }
}
