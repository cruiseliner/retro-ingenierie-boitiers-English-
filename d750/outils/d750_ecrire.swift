// Write a custom Picture Control to the D750 over USB (SetPictCtrlData 0x90CD), or erase one (DelCstPicCtrl 0x90CE).
// By default this is a SIMULATION: the tool reads the slot, checks the block, says what it would send, and writes nothing.
// Add --ecrire to really write.
//   swift outils/d750_ecrire.swift ecrire <block.bin> <C-1 … C-9> [--ecrire] [--remplacer] [--activer]
//   swift outils/d750_ecrire.swift effacer <C-1 … C-9> [--ecrire]
// block.bin: python3 outils/picture_control.py bloc <recipe.json> <block.bin>   (32 bytes, or 610 with the custom curve)
// Format, commands and evidence: recherche/d750-picture-control-usb.md (§4 and §6).
// Safeguards: custom slots C-1 to C-9 only, never the factory Picture Controls; an occupied slot is refused
// without --remplacer (0x90CD with ModifiedFlag 0 would overwrite it without warning); refused if the camera is not a D750;
// the old content is saved before writing; afterwards, read-back (current setting and default) compared with what was sent.
// --activer: then selects this Picture Control (SetDevicePropValue 0xD200), one more write.
// Nothing else is written: neither firmware nor any other setting. Log: sondes/d750/usb/ecriture-<date>/.
// Outgoing data phase: the payload alone, without the 12-byte PTP header (as ImageCaptureCore is used in
// public projects, for example Obscura); if macOS framed it differently, byte 0 read by the camera would no longer be a
// valid base and it would refuse the block (0x201D), without writing anything.
import Foundation
import ImageCaptureCore

let racine = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
    .appendingPathComponent("sondes/d750/usb").path   // d750/sondes/d750/usb, outside git (.gitignore)
let horodatage: String = { let f = DateFormatter(); f.dateFormat = "yyyyMMdd-HHmmss"; return f.string(from: Date()) }()
let sortie = URL(fileURLWithPath: "\(racine)/ecriture-\(horodatage)")
let arguments = Array(CommandLine.arguments.dropFirst().filter { !$0.hasPrefix("--") })
let options = Set(CommandLine.arguments.filter { $0.hasPrefix("--") })
let pourDeVrai = options.contains("--ecrire")
let reponses: [UInt16: String] = [0x2001: "OK", 0x2002: "general error", 0x2006: "parameters not supported",
                                  0x2007: "incomplete transfer", 0x200F: "access denied (U1/U2 or locked setting?)",
                                  0x2019: "camera busy (shooting in progress?)", 0x201D: "parameter or block refused"]

func usage() -> Never {
    print("""
    swift outils/d750_ecrire.swift ecrire <block.bin> <C-1 … C-9> [--ecrire] [--remplacer] [--activer]
    swift outils/d750_ecrire.swift effacer <C-1 … C-9> [--ecrire]
    Without --ecrire: simulation, nothing is written.
    """)
    exit(2)
}
func numero(_ s: String) -> UInt32 {
    let n = Int(s.uppercased().replacingOccurrences(of: "C-", with: "").replacingOccurrences(of: "C", with: "")) ?? 0
    guard (1...9).contains(n) else { print("Slot \"\(s)\": C-1 to C-9 only."); exit(2) }
    return UInt32(200 + n)
}
// check of the block's form; the value ranges are verified by picture_control.py then by the camera
func controle(_ b: Data) -> String? {
    let o = { (i: Int) in b[b.startIndex + i] }
    guard b.count == 32 || b.count == 610 else { return "\(b.count) bytes: 32 or 610 expected" }
    guard (1...7).contains(o(0)) else { return "byte 0 (base) = \(o(0)): 1 to 7 expected" }
    guard o(1) == (o(0) == 4 ? 1 : 0) else { return "byte 1 (monochrome) inconsistent with the base" }
    guard o(2) == 1 else { return "byte 2 = \(o(2)): 1 (custom) mandatory for C-1 to C-9" }
    guard (3..<23).allSatisfy({ o($0) == 0 || (0x20..<0x7F).contains(o($0)) }), o(22) == 0, o(3) != 0 else { return "name (bytes 3 to 22) invalid" }
    guard o(0) == 4 || o(23) == 0 else { return "byte 23: quick adjust not allowed on a custom Picture Control" }
    guard o(31) == (b.count == 610 ? 1 : 0) else { return "byte 31 (curve) inconsistent with the length" }
    guard b.count == 32 || (o(32) == 0x49 && o(33) == 0x30) else { return "curve: \"I0\" header expected (bytes 32 and 33)" }
    return nil
}
func nomDe(_ v: Data) -> String { v.count >= 23 ? String(decoding: v.subdata(in: (v.startIndex + 3)..<(v.startIndex + 23)).prefix { $0 != 0 }, as: UTF8.self) : "" }
func genre(_ v: Data) -> Int { v.count >= 3 ? Int(v[v.startIndex + 2]) : -1 }   // 0 factory, 1 custom, 2 empty
func ecarts(_ a: Data, _ b: Data) -> [Int] {
    guard a.count == b.count else { return [-1] }
    let courbe = a.count == 610
    return (0..<a.count).filter { a[a.startIndex + $0] != b[b.startIndex + $0] && !(courbe && ($0 == 28 || $0 == 29)) }
}

struct Lecteur {
    let d: Data; var i = 0
    init(_ d: Data) { self.d = d }
    mutating func u8() -> UInt8 { defer { i += 1 }; return i < d.count ? d[d.startIndex + i] : 0 }
    mutating func u16() -> UInt16 { UInt16(u8()) | UInt16(u8()) << 8 }
    mutating func u32() -> UInt32 { UInt32(u16()) | UInt32(u16()) << 16 }
    mutating func tableau16() -> [UInt16] { let n = Int(u32()); return n > 2000 ? [] : (0..<n).map { _ in u16() } }
    mutating func chaine() -> String {
        let n = Int(u8()); var c: [UInt16] = []
        for _ in 0..<n { c.append(u16()) }
        return String(decoding: c.filter { $0 != 0 }, as: UTF16.self)
    }
}
func commande(_ code: UInt16, transaction: UInt32, parametres: [UInt32] = []) -> Data {
    var d = Data()
    func ajoute<T: FixedWidthInteger>(_ v: T) { withUnsafeBytes(of: v.littleEndian) { d.append(contentsOf: $0) } }
    ajoute(UInt32(12 + 4 * parametres.count)); ajoute(UInt16(1)); ajoute(code); ajoute(transaction)
    parametres.forEach { ajoute($0) }
    return d
}
func sansEntete(_ p: Data) -> Data {
    if p.count >= 12, p[p.startIndex + 4] == 2, Int(p[p.startIndex]) | Int(p[p.startIndex + 1]) << 8 | Int(p[p.startIndex + 2]) << 16 == p.count {
        return p.subdata(in: (p.startIndex + 12)..<p.endIndex)
    }
    return p
}
func codeReponse(_ r: Data) -> UInt16 { r.count >= 8 ? UInt16(r[r.startIndex + 6]) | UInt16(r[r.startIndex + 7]) << 8 : 0 }
func texte(_ rc: UInt16) -> String { String(format: "0x%04x", rc) + " " + (reponses[rc] ?? "?") }

// reading the arguments and checking the block, before looking for the camera
func preparer() -> (String, UInt32, Data) {
    guard let action = arguments.first, ["ecrire", "effacer"].contains(action) else { usage() }
    guard arguments.count == (action == "ecrire" ? 3 : 2) else { usage() }
    let item = numero(arguments[arguments.count - 1])
    guard action == "ecrire" else { return (action, item, Data()) }
    guard let b = try? Data(contentsOf: URL(fileURLWithPath: arguments[1])) else { print("Unreadable block."); exit(2) }
    if let probleme = controle(b) { print("Block refused before anything was sent: \(probleme)"); exit(2) }
    return (action, item, b)
}
let (action, item, bloc) = preparer()

final class Ecriture: NSObject, ICDeviceBrowserDelegate, ICCameraDeviceDelegate {
    let navigateur = ICDeviceBrowser()
    var boitier: ICCameraDevice?
    var fini = false
    var transaction: UInt32 = 1
    var journal: [String] = []

    func note(_ s: String) { print(s); journal.append(s) }
    func garde(_ v: Data, _ nom: String) { try? v.write(to: sortie.appendingPathComponent(nom)) }
    func envoyer(_ code: UInt16, _ params: [UInt32], donnees: Data? = nil, _ fin: @escaping (Data, UInt16) -> Void) {
        guard let b = boitier else { return }
        transaction += 1
        b.requestSendPTPCommand(commande(code, transaction: transaction, parametres: params), outData: donnees) { d, r, e in
            DispatchQueue.main.async {
                if let e { self.note("  0x\(String(code, radix: 16)): error \(e.localizedDescription)"); fin(Data(), 0) }
                else { fin(sansEntete(d), codeReponse(r)) }
            }
        }
    }

    func demarrer() {
        navigateur.delegate = self
        navigateur.browsedDeviceTypeMask = ICDeviceTypeMask(rawValue: ICDeviceTypeMask.camera.rawValue | ICDeviceLocationTypeMask.local.rawValue)!
        navigateur.start()
    }
    func deviceBrowser(_ browser: ICDeviceBrowser, didAdd device: ICDevice, moreComing: Bool) {
        guard boitier == nil, let b = device as? ICCameraDevice, (b.name ?? "").contains("D750") else { return }   // the D40 may be connected at the same time
        print("Camera found: \(b.name ?? "?")")
        boitier = b; b.delegate = self; b.requestOpenSession()
    }
    func deviceBrowser(_ browser: ICDeviceBrowser, didRemove device: ICDevice, moreGoing: Bool) {}

    func device(_ device: ICDevice, didOpenSessionWithError error: Error?) {
        if let error { print("Session refused: \(error.localizedDescription)"); fini = true; return }
        try? FileManager.default.createDirectory(at: sortie, withIntermediateDirectories: true)
        note(pourDeVrai ? "WRITE MODE" : "SIMULATION: nothing will be written (add --ecrire to write)")
        envoyer(0x1001, []) { p, _ in
            var l = Lecteur(p)
            _ = l.u16(); _ = l.u32(); _ = l.u16(); _ = l.chaine(); _ = l.u16()
            let ops = Set(l.tableau16()); _ = l.tableau16(); _ = l.tableau16(); _ = l.tableau16(); _ = l.tableau16()
            _ = l.chaine(); let modele = l.chaine(), version = l.chaine()
            self.note("Model: \(modele) | firmware: \(version)")
            guard modele.contains("D750") else { self.arreter("This is not a D750: stopping."); return }
            guard ops.contains(0x90CC), ops.contains(action == "ecrire" ? 0x90CD : 0x90CE) else { self.arreter("Picture Control commands not announced: stopping."); return }
            if !version.contains("1.15") { self.note("Warning: firmware \(version), the analysis covers C 1.15 (and 1.10).") }
            self.lireAvant()
        }
    }

    func lireAvant() {
        let c = "C-\(item - 200)"
        envoyer(0x90CC, [item, 0]) { avant, rc in
            guard rc == 0x2001 else { self.arreter("Cannot read \(c) (\(texte(rc))): stopping."); return }
            self.garde(avant, "avant_\(item)_0.bin")
            self.envoyer(0x90CC, [item, 1]) { defaut, _ in
                self.garde(defaut, "avant_\(item)_1.bin")
                let g = genre(avant)
                self.note("\(c) before: " + (g == 2 ? "empty" : g == 1 ? "\"\(nomDe(avant))\", \(avant.count) bytes (saved in avant_\(item)_0.bin)" : "unexpected (byte 2 = \(g))"))
                if action == "effacer" {
                    guard g == 1 else { self.arreter("\(c) is not a custom Picture Control: nothing to erase."); return }
                    guard pourDeVrai else { self.arreter("Simulation: would send DelCstPicCtrl 0x90CE (\(item))."); return }
                    self.effacer()
                    return
                }
                guard g == 2 || (g == 1 && options.contains("--remplacer")) else {
                    self.arreter(g == 1 ? "\(c) is occupied: refused (add --remplacer to overwrite it, the old content is saved)." : "Unexpected state of \(c): stopping.")
                    return
                }
                self.garde(bloc, "bloc_\(item).bin")
                self.note("Block to send: \"\(nomDe(bloc))\", base \(bloc[bloc.startIndex]), \(bloc.count) bytes, \(bloc.count == 610 ? "with" : "without") custom curve")
                guard pourDeVrai else { self.arreter("Simulation: would send SetPictCtrlData 0x90CD (\(item), 0) with these \(bloc.count) bytes."); return }
                self.ecrire()
            }
        }
    }

    func ecrire() {
        envoyer(0x90CD, [item, 0], donnees: bloc) { _, rc in
            self.note("SetPictCtrlData 0x90CD (\(item), 0): \(texte(rc))")
            guard rc == 0x2001 else { self.arreter("Write refused by the camera: nothing has changed (or contents to be checked with a read-back)."); return }
            self.envoyer(0x90CC, [item, 0]) { courant, _ in
                self.envoyer(0x90CC, [item, 1]) { defaut, _ in
                    self.garde(courant, "apres_\(item)_0.bin"); self.garde(defaut, "apres_\(item)_1.bin")
                    for (nom, v) in [("courant", courant), ("default", defaut)] {
                        let e = ecarts(bloc, v)
                        self.note("Read-back (\(nom)): " + (e.isEmpty ? "identical to what was sent" : e == [-1] ? "\(v.count) bytes instead of \(bloc.count)" : "differences at bytes \(e)"))
                    }
                    if options.contains("--activer") { self.activer() } else { self.arreter("Done. To be selected in the Set Picture Control menu (or run again with --activer).") }
                }
            }
        }
    }

    func activer() {
        var v = Data(); withUnsafeBytes(of: UInt16(item).littleEndian) { v.append(contentsOf: $0) }
        envoyer(0x1016, [0xD200], donnees: v) { _, rc in self.arreter("Active Picture Control (0xD200) = \(item): \(texte(rc))") }
    }

    func effacer() {
        envoyer(0x90CE, [item]) { _, rc in
            self.note("DelCstPicCtrl 0x90CE (\(item)): \(texte(rc))")
            self.envoyer(0x90CC, [item, 0]) { v, _ in
                self.garde(v, "apres_\(item)_0.bin")
                self.arreter(genre(v) == 2 ? "C-\(item - 200) is empty." : "C-\(item - 200) is not empty after erasing: to be checked in the menu.")
            }
        }
    }

    func arreter(_ message: String) {
        note(message)
        try? journal.joined(separator: "\n").write(to: sortie.appendingPathComponent("journal.txt"), atomically: true, encoding: .utf8)
        print("Log and copies in \(sortie.path)")
        boitier?.requestCloseSession(); fini = true
    }
    func device(_ device: ICDevice, didCloseSessionWithError error: Error?) {}
    func didRemove(_ device: ICDevice) {}
    func cameraDevice(_ camera: ICCameraDevice, didAdd items: [ICCameraItem]) {}
    func cameraDevice(_ camera: ICCameraDevice, didRemove items: [ICCameraItem]) {}
    func cameraDevice(_ camera: ICCameraDevice, didReceiveThumbnail thumbnail: CGImage?, for item: ICCameraItem, error: Error?) {}
    func cameraDevice(_ camera: ICCameraDevice, didReceiveMetadata metadata: [AnyHashable: Any]?, for item: ICCameraItem, error: Error?) {}
    func cameraDevice(_ camera: ICCameraDevice, didRenameItems items: [ICCameraItem]) {}
    func cameraDeviceDidChangeCapability(_ camera: ICCameraDevice) {}
    func cameraDevice(_ camera: ICCameraDevice, didReceivePTPEvent eventData: Data) {}
    func deviceDidBecomeReady(withCompleteContentCatalog device: ICCameraDevice) {}
    func cameraDeviceDidRemoveAccessRestriction(_ device: ICDevice) {}
    func cameraDeviceDidEnableAccessRestriction(_ device: ICDevice) {}
}

let travail = Ecriture()
travail.demarrer()
let limite = Date().addingTimeInterval(60)
let limiteRecherche = Date().addingTimeInterval(20)
while !travail.fini && Date() < limite && (travail.boitier != nil || Date() < limiteRecherche) { RunLoop.main.run(until: Date().addingTimeInterval(0.2)) }
if travail.boitier == nil { print("No camera found: switched on, USB cable connected? Close Photos and Image Capture if they open.") }
else if !travail.fini { travail.arreter("No complete answer from the camera within 60 s: first run again without --ecrire to see the state of the slot.") }
