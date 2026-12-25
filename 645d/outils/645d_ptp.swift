// USB probe of the Pentax 645D, read only: everything the camera announces, each setting with its range and its value.
// Run: swift 645d/outils/645d_ptp.swift [output folder] [--balayage]   (camera on, USB in PTP mode, Photos and Image Capture closed).
// --balayage: GetDevicePropDesc also on the unannounced codes 0x5000-0x50FF and 0xD000-0xD2FF (hidden settings), still read only.
// --constructeur: opens Pentax manufacturer mode (0x9001 SetPentaxVendorMode 0x0D, 0x12E08, 1: changes the connection mode,
// no setting), reads DeviceInfo again, the announced properties and the 52 expected codes, GetAllConditions (0x900F), then closes
// this mode (0x9001 … 0) at the end of the probe. With --balayage as well, the sweep is done in manufacturer mode.
// Outputs: resume.txt, proprietes.tsv (decoded descriptors), prop_*.bin / c_prop_*.bin (raw), getallconditions_900f.bin.
// Analysis of firmware 1.33 that justifies this handshake: 645d/recherche/645d-firmware-usb.md; results: 645d/recherche/645d-usb-et-reglages.md.
// Sends only read commands: GetDeviceInfo (0x1001), GetStorageIDs (0x1004), GetStorageInfo (0x1005),
// GetDevicePropDesc (0x1014), GetDevicePropValue (0x1015), GetAllConditions (0x900F). Nothing is written to the camera. Thomas: never any modification of the 645D's firmware.
// Taken from d200_ptp.swift (same ImageCaptureCore mechanics). D750 and D200 may be connected at the same time: filter "645D".
import Foundation
import ImageCaptureCore

let horodatage: String = { let f = DateFormatter(); f.dateFormat = "yyyyMMdd-HHmmss"; return f.string(from: Date()) }()
let arguments = CommandLine.arguments.dropFirst().filter { !$0.hasPrefix("--") }
let balayage = CommandLine.arguments.contains("--balayage")
let constructeur = CommandLine.arguments.contains("--constructeur")
let sortie = URL(fileURLWithPath: !arguments.isEmpty ? arguments.first!
    : "645d/sondes/usb/\(horodatage)")
// allowed codes: reads only (safeguard against a typing mistake in the queue)
// 0x9001: connection mode only, with --constructeur; 0x900F GetAllConditions: reads the state again (block [00 08]), no effect
let lectures: Set<UInt16> = [0x1001, 0x1004, 0x1005, 0x1014, 0x1015, 0x9001, 0x900F]
// 1.33 still announces 5 settings in manufacturer mode (October 2026 probe): so the 52 codes of the firmware's list
// (0xa82c, 645d/recherche/645d-firmware-usb.md §4) are also requested, one by one
let attendus: [UInt16] = [0x5004, 0x5005, 0x5007, 0x5008] + Array(0x500A...0x5015) + [0x501C, 0x501E, 0x501F]
    + Array(0xD001...0xD006) + Array(0xD011...0xD017) + [0xD01A, 0xD01B, 0xD01F] + Array(0xD020...0xD032)
let nomsTypes: [UInt16: String] = [1: "INT8", 2: "UINT8", 3: "INT16", 4: "UINT16", 5: "INT32", 6: "UINT32", 7: "INT64", 8: "UINT64", 0xFFFF: "STR"]
func tailleType(_ t: UInt16) -> Int { [1: 1, 2: 1, 3: 2, 4: 2, 5: 4, 6: 4, 7: 8, 8: 8][Int(t & 0x0FFF)] ?? 0 }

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
    mutating func valeur(_ t: UInt16) -> String {
        if t == 0xFFFF { return "\"\(chaine())\"" }
        if t & 0x4000 != 0 { let n = Int(u32()); return "[" + (0..<min(n, 200)).map { _ in valeur(t & 0x0FFF) }.joined(separator: " ") + "]" }
        switch t {
        case 1: return "\(Int8(bitPattern: u8()))"
        case 3: return "\(Int16(bitPattern: u16()))"
        case 5: return "\(Int32(bitPattern: u32()))"
        case 7, 8: let a = u32(), b = u32(); return String(format: "0x%08X%08X", b, a)
        default: let n = tailleType(t); return n == 1 ? "\(u8())" : n == 2 ? "\(u16())" : n == 4 ? "\(u32())" : "?"
        }
    }
}
// PTP descriptor: code(2) type(2) access(1) default current form(1) [range min max step | enumeration n(2) values]
func decrireDescripteur(_ v: Data) -> String {
    var l = Lecteur(v); _ = l.u16(); let t = l.u16(); let acces = l.u8()
    guard t == 0xFFFF || t & 0x4000 != 0 || tailleType(t) > 0 else { return "type 0x\(String(t, radix: 16)) unknown\t\t\t\t" }
    let defaut = l.valeur(t), courant = l.valeur(t), forme = l.u8()
    let f = forme == 1 ? "range \(l.valeur(t)) to \(l.valeur(t)) step \(l.valeur(t))"
        : forme == 2 ? { () -> String in let n = Int(l.u16()); return "list " + (0..<min(n, 300)).map { _ in l.valeur(t) }.joined(separator: " ") }()
        : forme == 0 ? "" : "form \(forme)"
    return "\(nomsTypes[t] ?? (t & 0x4000 != 0 ? "A" + (nomsTypes[t & 0x0FFF] ?? "?") : "?"))\t\(acces == 1 ? "RW" : "R")\t\(defaut)\t\(courant)\t\(f)"
}

func commande(_ code: UInt16, transaction: UInt32, parametres: [UInt32] = []) -> Data {
    var d = Data()
    func ajoute<T: FixedWidthInteger>(_ v: T) { withUnsafeBytes(of: v.littleEndian) { d.append(contentsOf: $0) } }
    ajoute(UInt32(12 + 4 * parametres.count)); ajoute(UInt16(1)); ajoute(code); ajoute(transaction)
    parametres.forEach { ajoute($0) }
    return d
}
// depending on the macOS version, the data phase may keep the 12-byte PTP header
func sansEntete(_ p: Data) -> Data {
    if p.count >= 12, p[p.startIndex + 4] == 2, Int(p[p.startIndex]) | Int(p[p.startIndex + 1]) << 8 | Int(p[p.startIndex + 2]) << 16 == p.count {
        return p.subdata(in: (p.startIndex + 12)..<p.endIndex)
    }
    return p
}
func codeReponse(_ r: Data) -> UInt16 { r.count >= 8 ? UInt16(r[r.startIndex + 6]) | UInt16(r[r.startIndex + 7]) << 8 : 0 }
func hexa(_ d: Data, _ n: Int = 48) -> String { d.prefix(n).map { String(format: "%02x", $0) }.joined(separator: " ") + (d.count > n ? " …" : "") }
func h4(_ c: UInt16) -> String { String(format: "0x%04X", c) }

final class Sonde: NSObject, ICDeviceBrowserDelegate, ICCameraDeviceDelegate {
    let navigateur = ICDeviceBrowser()
    var boitier: ICCameraDevice?
    var fini = false
    var transaction: UInt32 = 1
    var file: [() -> Void] = []
    var resume: [String] = []
    var ops: Set<UInt16> = []
    var table: [String] = ["mode\tcode\tresponse\ttype\taccess\tdefault\tcurrent\tform\tvalue (0x1015)"]
    var types: [UInt16: UInt16] = [:]

    func note(_ s: String) { print(s); resume.append(s) }
    func suivant() { DispatchQueue.main.async { if self.file.isEmpty { self.terminer() } else { self.file.removeFirst()() } } }
    func envoyer(_ code: UInt16, _ params: [UInt32] = [], _ fin: @escaping (Data, UInt16) -> Void) {
        guard let b = boitier else { return }
        guard lectures.contains(code) else { note("  \(h4(code)) refused by the probe (not a read)"); suivant(); return }
        transaction += 1
        b.requestSendPTPCommand(commande(code, transaction: transaction, parametres: params), outData: nil) { donnees, reponse, erreur in
            if let erreur { self.note("  \(h4(code)) \(params): error \(erreur.localizedDescription)"); fin(Data(), 0) }
            else { fin(sansEntete(donnees), codeReponse(reponse)) }
            self.suivant()
        }
    }

    func demarrer() {
        navigateur.delegate = self
        navigateur.browsedDeviceTypeMask = ICDeviceTypeMask(rawValue: ICDeviceTypeMask.camera.rawValue | ICDeviceLocationTypeMask.local.rawValue)!
        navigateur.start()
    }
    func deviceBrowser(_ browser: ICDeviceBrowser, didAdd device: ICDevice, moreComing: Bool) {
        print("Seen: \(device.name ?? "?")")
        guard boitier == nil, let b = device as? ICCameraDevice, (b.name ?? "").uppercased().contains("645D"), !(b.transportType ?? "").contains("MassStorage") else { return }   // D750 and D200 may be connected at the same time
        print("Camera selected: \(b.name ?? "?")")
        boitier = b; b.delegate = self; b.requestOpenSession()
    }
    func deviceBrowser(_ browser: ICDeviceBrowser, didRemove device: ICDevice, moreGoing: Bool) {}

    // silent: writes to the summary only the codes that answer (sweep of 1,000 codes)
    func lireReglages(_ codes: [UInt16], _ origine: String, silencieux: Bool = false) {
        guard ops.contains(0x1014) else { note("  GetDevicePropDesc not announced: settings not read"); return }
        let prefixe = origine.hasPrefix("manufacturer") ? "c_" : ""
        for code in codes {
            file.append { self.envoyer(0x1014, [UInt32(code)]) { v, rc in
                if rc == 0x2001, !v.isEmpty { try? v.write(to: sortie.appendingPathComponent("\(prefixe)prop_\(String(format: "%04x", code)).bin")) }
                if rc == 0x2001, v.count > 4 {
                    self.types[code] = UInt16(v[v.startIndex + 2]) | UInt16(v[v.startIndex + 3]) << 8
                    let d = decrireDescripteur(v)
                    self.table.append("\(origine)\t\(h4(code))\t0x2001\t\(d)")
                    self.note("  \(origine) \(h4(code)): \(d.replacingOccurrences(of: "\t", with: " | "))")
                } else if !silencieux {
                    self.table.append("\(origine)\t\(h4(code))\t\(String(format: "0x%04x", rc))\t\t\t\t\t")
                    self.note("  \(origine) \(h4(code)): \(String(format: "response 0x%04x", rc))\(v.isEmpty ? "" : " | \(hexa(v, 24))")")
                }
            } }
            // current value: the read-only settings (white balance, aperture…) have a descriptor without a value
            file.append {
                guard let t = self.types[code] else { self.suivant(); return }
                self.envoyer(0x1015, [UInt32(code)]) { v, rc in
                    if rc == 0x2001, !v.isEmpty { try? v.write(to: sortie.appendingPathComponent("\(prefixe)val_\(String(format: "%04x", code)).bin")) }
                    var l = Lecteur(v)
                    let s = rc != 0x2001 ? String(format: "response 0x%04x", rc) : (t == 0 || (tailleType(t) == 0 && t != 0xFFFF && t & 0x4000 == 0)) ? "raw \(hexa(v, 64))" : l.valeur(t)
                    self.table[self.table.count - 1] += "\t\(s)"
                    self.note("    value \(h4(code)): \(s)")
                }
            }
        }
    }

    func device(_ device: ICDevice, didOpenSessionWithError error: Error?) {
        if let error { print("Session refused: \(error.localizedDescription)"); fini = true; return }
        try? FileManager.default.createDirectory(at: sortie, withIntermediateDirectories: true)
        envoyer(0x1001) { p, rc in
            try? p.write(to: sortie.appendingPathComponent("deviceinfo.bin"))
            var l = Lecteur(p)
            _ = l.u16(); let vendeur = l.u32(); let vversion = l.u16(); let vdesc = l.chaine(); _ = l.u16()
            self.ops = Set(l.tableau16()); let evenements = l.tableau16(); let props = l.tableau16(); let capture = l.tableau16(); let formats = l.tableau16()
            let fabricant = l.chaine(), modele = l.chaine(), version = l.chaine()
            self.note("Manufacturer: \(fabricant) | model: \(modele) | firmware: \(version) | extension: 0x\(String(vendeur, radix: 16)) v\(vversion) \"\(vdesc)\" | response \(String(format: "0x%04x", rc))")
            guard modele.uppercased().contains("645D") else { self.note("This is not a 645D: stopping."); return }
            self.note("Commands announced: \(self.ops.count), events: \(evenements.count), settings: \(props.count)")
            self.note("  commands: " + self.ops.sorted().map(h4).joined(separator: " "))
            self.note("  events: " + evenements.map(h4).joined(separator: " "))
            self.note("  settings: " + props.map(h4).joined(separator: " "))
            self.note("  capture formats: " + capture.map(h4).joined(separator: " ") + " | image formats: " + formats.map(h4).joined(separator: " "))
            self.lireReglages(props, "announced")
            if balayage && !constructeur {
                let connus = Set(props)
                self.lireReglages(Array(0x5000...0x50FF).map(UInt16.init).filter { !connus.contains($0) }
                                  + Array(0xD000...0xD2FF).map(UInt16.init).filter { !connus.contains($0) }, "hidden?", silencieux: true)
            }
            if constructeur && self.ops.contains(0x9001) {
                self.file.append { self.envoyer(0x9001, [0x0D, 0x12E08, 1]) { _, rc in
                    self.note("SetPentaxVendorMode 0x9001 (0x0D, 0x12E08, 1): \(String(format: "response 0x%04x", rc))")
                    guard rc == 0x2001 else { return }
                    let avant = self.file; self.file = []
                    self.file.append { self.envoyer(0x1001) { p2, _ in
                        try? p2.write(to: sortie.appendingPathComponent("deviceinfo-constructeur.bin"))
                        var l2 = Lecteur(p2)
                        _ = l2.u16(); _ = l2.u32(); _ = l2.u16(); _ = l2.chaine(); _ = l2.u16()
                        let ops2 = l2.tableau16(); _ = l2.tableau16(); let props2 = l2.tableau16()
                        self.ops.formUnion(ops2)
                        self.note("Manufacturer mode: \(ops2.count) commands, \(props2.count) settings")
                        self.note("  commands: " + ops2.sorted().map(h4).joined(separator: " "))
                        self.note("  settings: " + props2.map(h4).joined(separator: " "))
                        let reste = self.file; self.file = []
                        self.lireReglages(props2, "manufacturer")
                        let annonces = Set(props2)
                        self.lireReglages(attendus.filter { !annonces.contains($0) }, "manufacturer expected")
                        if balayage {
                            let connus = annonces.union(attendus)
                            self.lireReglages(Array(0x5000...0x50FF).map(UInt16.init).filter { !connus.contains($0) }
                                              + Array(0xD000...0xD2FF).map(UInt16.init).filter { !connus.contains($0) }, "manufacturer hidden?", silencieux: true)
                        }
                        if ops2.contains(0x900F) {
                            self.file.append { self.envoyer(0x900F) { v, rc in
                                if !v.isEmpty { try? v.write(to: sortie.appendingPathComponent("getallconditions_900f.bin")) }
                                self.note("GetAllConditions 0x900F: \(String(format: "response 0x%04x", rc)), \(v.count) bytes | \(hexa(v, 32))")
                            } }
                        }
                        self.file += reste
                        self.file.append { self.envoyer(0x9001, [0x0D, 0x12E08, 0]) { _, rc0 in
                            self.note("End: manufacturer mode closed (0x9001 … 0): \(String(format: "response 0x%04x", rc0))") } }
                    } }
                    self.file += avant
                } }
            }
            if self.ops.contains(0x1004) {
                self.file.append { self.envoyer(0x1004) { v, rc in self.note("Storages (0x1004): \(rc == 0x2001 ? hexa(v) : String(format: "response 0x%04x", rc))") } }
            }
        }
    }
    func terminer() {
        guard !fini else { return }
        try? resume.joined(separator: "\n").write(to: sortie.appendingPathComponent("resume.txt"), atomically: true, encoding: .utf8)
        try? table.joined(separator: "\n").write(to: sortie.appendingPathComponent("proprietes.tsv"), atomically: true, encoding: .utf8)
        print("Results in \(sortie.path)")
        boitier?.requestCloseSession(); fini = true
    }
    func device(_ device: ICDevice, didCloseSessionWithError error: Error?) {}
    func didRemove(_ device: ICDevice) {}

    // the rest of the protocol: nothing to do here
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

let sonde = Sonde()
sonde.demarrer()
let limite = Date().addingTimeInterval(300)
let limiteRecherche = Date().addingTimeInterval(20)
while !sonde.fini && Date() < limite && (sonde.boitier != nil || Date() < limiteRecherche) { RunLoop.main.run(until: Date().addingTimeInterval(0.2)) }
if sonde.boitier == nil { print("No 645D found: switched on (half-press if it is in standby), USB cable connected, PTP mode? Close Photos and Image Capture.") }
else if !sonde.fini { print("No complete answer from the camera within 300 s."); sonde.terminer() }
