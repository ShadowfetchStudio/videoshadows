// Accessibility audit and driver for a running VideoShadows (needs Accessibility permission for the caller).
//
//   swift scripts/ax_audit.swift <pid> audit                 list controls without an accessible name; exit 1 if any
//   swift scripts/ax_audit.swift <pid> select-row <n>        select row n of the first table in the front window
//   swift scripts/ax_audit.swift <pid> press <name>          press the first control whose title/description matches
//   swift scripts/ax_audit.swift <pid> set-text <text>       put text into the first multi-line text area
//   swift scripts/ax_audit.swift <pid> set-field <name> <text> set a text/search field found by name or placeholder
//   swift scripts/ax_audit.swift <pid> tree                  dump the front window's tree (roles and names)
import ApplicationServices
import Foundation

let args = CommandLine.arguments
guard args.count >= 3, let pid = pid_t(args[1]) else {
    print("usage: ax_audit <pid> audit|select-row n|press name|tree"); exit(2)
}
let app = AXUIElementCreateApplication(pid)
AXUIElementSetMessagingTimeout(app, 5)

func attr(_ e: AXUIElement, _ name: String) -> AnyObject? {
    var value: AnyObject?
    return AXUIElementCopyAttributeValue(e, name as CFString, &value) == .success ? value : nil
}
func string(_ e: AXUIElement, _ name: String) -> String { (attr(e, name) as? String) ?? "" }
func children(_ e: AXUIElement) -> [AXUIElement] { (attr(e, kAXChildrenAttribute) as? [AXUIElement]) ?? [] }
func name(_ e: AXUIElement) -> String {
    for key in [kAXTitleAttribute, kAXDescriptionAttribute, "AXLabel", kAXHelpAttribute] {
        let s = string(e, key); if !s.isEmpty { return s }
    }
    // A control whose name comes from a child static text (e.g. table cell checkboxes with labels).
    for child in children(e) where string(child, kAXRoleAttribute) == kAXStaticTextRole {
        let s = string(child, kAXValueAttribute); if !s.isEmpty { return s }
    }
    return ""
}
func walk(_ e: AXUIElement, depth: Int = 0, visit: (AXUIElement, Int) -> Bool) {
    guard depth < 60, visit(e, depth) else { return }
    for c in children(e) { walk(c, depth: depth + 1, visit: visit) }
}
// AX_WINDOW=<title substring> picks a window; otherwise the frontmost one is used.
let allWindows = (attr(app, kAXWindowsAttribute) as? [AXUIElement]) ?? []
let windows = ProcessInfo.processInfo.environment["AX_WINDOW"].map { want in allWindows.filter { string($0, kAXTitleAttribute).contains(want) } } ?? allWindows
guard let window = windows.first else { print("no windows"); exit(3) }

switch args[2] {
case "tree":
    walk(window) { e, d in print(String(repeating: "  ", count: d) + string(e, kAXRoleAttribute) + " “" + name(e) + "”"); return true }
case "audit":
    let interactive: Set<String> = [kAXButtonRole, kAXCheckBoxRole, kAXPopUpButtonRole, kAXMenuButtonRole, kAXRadioButtonRole,
                                    kAXTextFieldRole, kAXSliderRole, kAXTextAreaRole, "AXSearchField"]
    var total = 0, unnamed: [String] = []
    for w in windows {
        walk(w) { e, _ in
            let role = string(e, kAXRoleAttribute)
            // Window buttons and scroll-bar parts are system chrome with their own names in VoiceOver.
            let subrole = string(e, kAXSubroleAttribute)
            let parentRole = (attr(e, kAXParentAttribute)).map { string($0 as! AXUIElement, kAXRoleAttribute) } ?? ""
            let chrome = ["AXCloseButton", "AXMinimizeButton", "AXZoomButton", "AXFullScreenButton"].contains(subrole) || parentRole == kAXScrollBarRole
            if interactive.contains(role) && !chrome {
                total += 1
                let placeholder = string(e, kAXPlaceholderValueAttribute)
                if name(e).isEmpty && placeholder.isEmpty { unnamed.append(role + " " + string(e, kAXRoleDescriptionAttribute)) }
            }
            return true
        }
    }
    print("controls: \(total), without a name: \(unnamed.count)")
    unnamed.forEach { print("  - \($0)") }
    exit(unnamed.isEmpty && total > 0 ? 0 : 1)
case "select-row":
    // The detail table is the last table/outline in the window (the sidebar comes first).
    let index = Int(args[3]) ?? 0
    var tables: [AXUIElement] = []
    walk(window) { e, _ in
        let role = string(e, kAXRoleAttribute)
        if role == kAXTableRole || role == kAXOutlineRole { tables.append(e) }
        return true
    }
    guard let table = tables.last else { print("no table"); exit(1) }
    let rows = (attr(table, kAXRowsAttribute) as? [AXUIElement]) ?? []
    guard index < rows.count else { print("only \(rows.count) rows"); exit(1) }
    AXUIElementSetAttributeValue(table, kAXSelectedRowsAttribute as CFString, [rows[index]] as CFArray)
    print("selected")
case "press":
    let target = args[3]
    var done = false
    for w in windows where !done {
        walk(w) { e, _ in
            guard !done else { return false }
            if [kAXButtonRole, kAXMenuButtonRole, kAXCheckBoxRole, kAXRadioButtonRole].contains(string(e, kAXRoleAttribute)), name(e) == target {
                AXUIElementPerformAction(e, kAXPressAction as CFString)
                done = true
            }
            return !done
        }
    }
    print(done ? "pressed" : "not found"); exit(done ? 0 : 1)
case "set-field":
    var done = false
    for w in windows where !done {
        walk(w) { e, _ in
            guard !done else { return false }
            let role = string(e, kAXRoleAttribute)
            if [kAXTextFieldRole, "AXSearchField", kAXComboBoxRole].contains(role),
               name(e) == args[3] || string(e, kAXPlaceholderValueAttribute) == args[3] {
                AXUIElementSetAttributeValue(e, kAXFocusedAttribute as CFString, kCFBooleanTrue)
                AXUIElementSetAttributeValue(e, kAXValueAttribute as CFString, args[4] as CFString)
                AXUIElementPerformAction(e, kAXConfirmAction as CFString)
                done = true
            }
            return !done
        }
    }
    print(done ? "set" : "no field"); exit(done ? 0 : 1)
case "set-text":
    var done = false
    walk(window) { e, _ in
        guard !done else { return false }
        if string(e, kAXRoleAttribute) == kAXTextAreaRole {
            AXUIElementSetAttributeValue(e, kAXValueAttribute as CFString, args[3] as CFString)
            done = true
        }
        return !done
    }
    print(done ? "set" : "no text area"); exit(done ? 0 : 1)
default:
    print("unknown command"); exit(2)
}
