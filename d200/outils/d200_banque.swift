// Reads the content of another bank of the D200 over USB, then puts the original bank back.
// Run: swift d200/outils/d200_banque.swift reglages-perso|prise-de-vue A|B|C|D [output folder]
// Name: swift d200/outils/d200_banque.swift nommer reglages-perso|prise-de-vue A|B|C|D "<name>"   ("" = no name, as
// from the factory); writes the name (0xD011 to 0xD014 or 0xD041 to 0xD044: 20 characters padded with spaces), reads it back, and
// keeps the old name in the log. The content of the bank is not touched.
// Only write: the choice of bank (SetDevicePropValue 0x1016 on 0xD040 "custom settings bank" or
// 0xD010 "Shooting menu bank"), there and back, verified by read-back. Everything else is read
// (GetDevicePropDesc on each setting announced), before going, in the bank aimed at and after coming back (avant/, apres/),
// and the log reports any setting changed by the round trip. Decoding: python3 d200/outils/d200_ptp.py <folder>.
import Foundation
import ImageCaptureCore

let tous = Array(CommandLine.arguments.dropFirst())
let nommer = tous.first == "nommer"
let args = nommer ? Array(tous.dropFirst()) : tous
let codes: [String: UInt16] = ["reglages-perso": 0xD040, "prise-de-vue": 0xD010]
let nouveauNom = nommer ? (args.count > 2 ? args[2] : "") : ""
if nommer && (nouveauNom.count > 20 || !nouveauNom.allSatisfy({ $0.isASCII && !$0.isNewline })) { print("name: 20 ASCII characters at most"); exit(2) }
if args.count < 2 || codes[args[0]] == nil || !["A", "B", "C", "D"].contains(args[1].uppercased()) {
    print("usage: swift d200/outils/d200_banque.swift reglages-perso|prise-de-vue A|B|C|D [folder]"); exit(2)
}
let codeBanque: UInt16 = codes[args[0]]!
let cible = ["A", "B", "C", "D"].firstIndex(of: args[1].uppercased())!
let horodatage: String = { let f = DateFormatter(); f.dateFormat = "yyyyMMdd-HHmmss"; return f.string(from: Date()) }()
let sortie = URL(fileURLWithPath: args.count > (nommer ? 3 : 2) ? args[nommer ? 3 : 2]
    : "d200/sondes/usb/banque-\(nommer ? "nom-" : "")\(args[0])-\(args[1].uppercased())-\(horodatage)")
// bank name: PTP string of 21 characters (20 + end), UTF-16, padded with spaces like the factory names
let codeNom = codeBanque + 1 + UInt16(cible)
func chainePTP(_ s: String) -> Data {
    var d = Data([21])
    for u in (s + String(repeating: " ", count: 20 - s.count)).utf16 { d.append(UInt8(u & 0xFF)); d.append(UInt8(u >> 8)) }
    d.append(contentsOf: [0, 0]); return d
}
// current value of a STR descriptor: code(2) type(2) access(1) default(1 + 2n) current(1 + 2n)
func chaineCourante(_ d: Data) -> String? {
    let b = [UInt8](d); guard b.count > 5 else { return nil }
    let i = 6 + 2 * Int(b[5]); guard b.count > i else { return nil }
    let n = Int(b[i]); guard b.count >= i + 1 + 2 * n else { return nil }
    let u = (0..<n).map { UInt16(b[i + 1 + 2 * $0]) | UInt16(b[i + 2 + 2 * $0]) << 8 }.filter { $0 != 0 }
    return String(decoding: u, as: UTF16.self)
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
func tableau16(_ d: Data, _ i: Int) -> [UInt16] {
    guard d.count >= i + 4 else { return [] }
    let b = [UInt8](d)
    let n = Int(b[i]) | Int(b[i + 1]) << 8 | Int(b[i + 2]) << 16 | Int(b[i + 3]) << 24
    return n > 2000 ? [] : (0..<n).map { UInt16(b[i + 4 + 2 * $0]) | UInt16(b[i + 5 + 2 * $0]) << 8 }
}
// current value of a UINT8 descriptor: code(2) type(2) access(1) default(1) current(1)
func courantU8(_ d: Data) -> Int? { d.count >= 7 ? Int(d[d.startIndex + 6]) : nil }

final class Banque: NSObject, ICDeviceBrowserDelegate, ICCameraDeviceDelegate {
    let navigateur = ICDeviceBrowser()
    var boitier: ICCameraDevice?
    var fini = false
    var transaction: UInt32 = 1
    var journal: [String] = []
    var origine: Int?

    func note(_ s: String) { print(s); journal.append(s) }
    func envoyer(_ code: UInt16, _ params: [UInt32] = [], donnees: Data? = nil, _ fin: @escaping (Data, UInt16) -> Void) {
        guard let b = boitier else { return }
        transaction += 1
        b.requestSendPTPCommand(commande(code, transaction: transaction, parametres: params), outData: donnees) { d, r, e in
            if let e { self.note("  error 0x\(String(code, radix: 16)): \(e.localizedDescription)"); fin(Data(), 0) }
            else { fin(sansEntete(d), codeReponse(r)) }
        }
    }
    func demarrer() {
        navigateur.delegate = self
        navigateur.browsedDeviceTypeMask = ICDeviceTypeMask(rawValue: ICDeviceTypeMask.camera.rawValue | ICDeviceLocationTypeMask.local.rawValue)!
        navigateur.start()
    }
    func deviceBrowser(_ browser: ICDeviceBrowser, didAdd device: ICDevice, moreComing: Bool) {
        guard boitier == nil, let b = device as? ICCameraDevice, (b.name ?? "").contains("D200") else { return }   // the D40 may be connected at the same time
        boitier = b; b.delegate = self; b.requestOpenSession()
    }
    func deviceBrowser(_ browser: ICDeviceBrowser, didRemove device: ICDevice, moreGoing: Bool) {}

    func device(_ device: ICDevice, didOpenSessionWithError error: Error?) {
        if let error { note("Session refused: \(error.localizedDescription)"); terminer(); return }
        try? FileManager.default.createDirectory(at: sortie, withIntermediateDirectories: true)
        envoyer(0x1001) { info, _ in
            guard info.range(of: Data([0x44, 0, 0x32, 0, 0x30, 0, 0x30, 0])) != nil else {   // "D200" in UTF-16
                self.note("This is not a D200: stopping."); self.terminer(); return
            }
            if nommer { self.renommer(); return }
            self.envoyer(0x1014, [UInt32(codeBanque)]) { v, rc in
                guard rc == 0x2001, let o = courantU8(v) else { self.note("Cannot read the bank (0x\(String(rc, radix: 16)))"); self.terminer(); return }
                self.origine = o
                self.lireTout(sortie.appendingPathComponent("avant")) {
                    self.note("Original bank: \("ABCD".map(String.init)[o]); switching to \(args[1].uppercased())")
                    self.choisir(cible) { ok in
                        guard ok else { self.choisir(o) { _ in self.terminer() }; return }   // back to the original whatever happens
                        self.lireTout(sortie) { self.choisir(o) { _ in self.lireTout(sortie.appendingPathComponent("apres")) { self.comparer(); self.terminer() } } }
                    }
                }
            }
        }
    }
    func renommer() {
        envoyer(0x1014, [UInt32(codeNom)]) { avant, _ in
            try? avant.write(to: sortie.appendingPathComponent(String(format: "avant_%04x.bin", codeNom)))
            self.note("Bank \(args[0]) \(args[1].uppercased()): current name \"\((chaineCourante(avant) ?? "?").trimmingCharacters(in: .whitespaces))\"")
            self.envoyer(0x1016, [UInt32(codeNom)], donnees: chainePTP(nouveauNom)) { _, rc in
                self.envoyer(0x1014, [UInt32(codeNom)]) { apres, _ in
                    let lu = chaineCourante(apres)?.trimmingCharacters(in: .whitespaces)
                    self.note("  new name \"\(nouveauNom)\": response 0x\(String(rc, radix: 16)), read back \"\(lu ?? "?")\": " + (rc == 0x2001 && lu == nouveauNom ? "verified" : "FAILED"))
                    self.terminer()
                }
            }
        }
    }
    func choisir(_ banque: Int, _ fin: @escaping (Bool) -> Void) {
        envoyer(0x1016, [UInt32(codeBanque)], donnees: Data([UInt8(banque)])) { _, rc in
            self.envoyer(0x1014, [UInt32(codeBanque)]) { v, _ in
                let ok = rc == 0x2001 && courantU8(v) == banque
                self.note("  bank \("ABCD".map(String.init)[banque]): \(ok ? "active, verified" : "FAILED (response 0x\(String(rc, radix: 16)), read back \(courantU8(v).map(String.init) ?? "?"))")")
                fin(ok)
            }
        }
    }
    // a setting that changed between before going and after coming back (apart from time, meter, measured speed) is reported
    func comparer() {
        let ignores: Set<String> = ["prop_5011.bin", "prop_d10a.bin", "prop_500d.bin", "prop_d100.bin"]
        let fm = FileManager.default
        let avant = sortie.appendingPathComponent("avant"), apres = sortie.appendingPathComponent("apres")
        let noms = ((try? fm.contentsOfDirectory(atPath: avant.path)) ?? []).filter { !ignores.contains($0) }.sorted()
        let changes = noms.filter { (try? Data(contentsOf: avant.appendingPathComponent($0))) != (try? Data(contentsOf: apres.appendingPathComponent($0))) }
        note(changes.isEmpty ? "Return verified: all the settings are as before." : "WARNING, settings changed by the round trip: \(changes.joined(separator: " "))")
    }
    func lireTout(_ dossier: URL, _ fin: @escaping () -> Void) {
        try? FileManager.default.createDirectory(at: dossier, withIntermediateDirectories: true)
        envoyer(0x1001) { info, _ in
            // DeviceInfo: version(2) vendor(4) ext version(2) ext string, mode(2), then operations, events, settings
            let b = [UInt8](info); var i = 8; i += 1 + 2 * Int(b[i]); i += 2
            let ops = tableau16(info, i); i += 4 + 2 * ops.count
            let ev = tableau16(info, i); i += 4 + 2 * ev.count
            let props = tableau16(info, i)
            self.envoyer(0x90CA) { v, _ in
                var file = props + tableau16(v, 0).filter { !props.contains($0) }
                self.note("  reading \(file.count) settings")
                func suivant() {
                    guard !file.isEmpty else { fin(); return }
                    let c = file.removeFirst()
                    self.envoyer(0x1014, [UInt32(c)]) { d, rc in
                        if rc == 0x2001 { try? d.write(to: dossier.appendingPathComponent(String(format: "prop_%04x.bin", c))) }
                        suivant()
                    }
                }
                suivant()
            }
        }
    }
    func terminer() {
        guard !fini else { return }
        try? journal.joined(separator: "\n").write(to: sortie.appendingPathComponent("journal.txt"), atomically: true, encoding: .utf8)
        print("Results in \(sortie.path)")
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

let banque = Banque()
banque.demarrer()
let limite = Date().addingTimeInterval(300), limiteRecherche = Date().addingTimeInterval(20)
while !banque.fini && Date() < limite && (banque.boitier != nil || Date() < limiteRecherche) { RunLoop.main.run(until: Date().addingTimeInterval(0.2)) }
if banque.boitier == nil { print("No D200 found: switched on (half-press the shutter button if it is asleep), USB cable, PTP mode?") }
else if !banque.fini { print("Timeout: check the active bank in the menu."); banque.terminer() }
