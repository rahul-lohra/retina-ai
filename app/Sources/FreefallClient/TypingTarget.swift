import AppKit
import ApplicationServices
import FreefallCore

/// A short-lived binding between the safety check and one type command.
/// Only the element description leaves the Mac, never the field's value.
struct TypingTarget {
    let process: ProcessIdentity
    let field: AXNode
    let role: String
    let title: String
    let context: String

    static func accepts(role: String, secure: Bool, enabled: Bool) -> Bool {
        !secure && enabled && ["AXTextArea", "AXTextField", "AXSearchField"].contains(role)
    }
}

extension Executor {
    func typingPID() -> pid_t? {
        if let pinned = keyTarget() {
            guard targetAlive(pinned), mode != .drive || frontmostPID() == pinned.pid else { return nil }
            return pinned.pid
        }
        guard targetApp == nil else { return nil }
        return mode == .drive ? frontmostPID() : targetPID(at: nil)
    }

    func typingTarget(cancelled: () -> Bool) -> TypingTarget? {
        // Workspace launch completion can precede the first focused window.
        let deadline = ProcessInfo.processInfo.systemUptime + 1.4
        while !cancelled() {
            if let pid = typingPID(), pid != ownPID,
               openedForTyping.map({ runningPID($0) == pid }) ?? true,
               let identity = ProcessIdentity.of(pid) {
                let app = AXNode.application(pid: pid)
                AXUIElementSetMessagingTimeout(app.element, 0.1)
                if let field = app.focused, field.pid == pid {
                    if field.isSecure { return nil }
                    let description = AXSearch.focusDetails(field)
                    if TypingTarget.accepts(role: description.role, secure: field.isSecure, enabled: field.enabled) {
                        let target = TypingTarget(process: identity, field: field, role: description.role,
                                                  title: description.title, context: description.context)
                        if !cancelled(), matches(target) { return target }
                    }
                }
            }
            if ProcessInfo.processInfo.systemUptime >= deadline { break }
            usleep(50_000)
        }
        return nil
    }

    func matches(_ target: TypingTarget) -> Bool {
        let pid = target.process.pid
        guard pid != ownPID, typingPID() == pid, targetAlive(target.process) else { return false }
        let app = AXNode.application(pid: pid)
        AXUIElementSetMessagingTimeout(app.element, 0.1)
        guard let field = app.focused, field.pid == pid, CFEqual(field.element, target.field.element),
              !field.isSecure, field.enabled else { return false }
        let current = AXSearch.focusDetails(field)
        return current.role == target.role && current.title == target.title && current.context == target.context
    }
}
