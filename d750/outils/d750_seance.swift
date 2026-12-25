// D750 calibration session over USB: for each shot of the plan, write the Picture Control to C-9, activate it,
// release the shutter to the card, fetch the NEF and the JPEG. The camera stays on a tripod, nothing else moves.
//   python3 outils/d750_seance.py plan <folder>        (builds plan.json and the blocks)
//   swift outils/d750_seance.swift <folder> [--simulation] [--depuis N]
// Preconditions (stated by the tool at startup): tripod, still scene, M mode, manual focus, fixed white
// balance (not Auto), Active D-Lighting off, NEF + JPEG fine, not in U1/U2, Photos and Image Capture closed.
// What the tool writes to the camera: slot C-9 (SetPictCtrlData 0x90CD, replaced for each shot) and the active Picture
// Control (0xD200). At the end: C-9 put back as before (erased if it was empty) and 0xD200 put back to its starting value.
// Nothing else: neither firmware nor any other setting. Format and evidence: recherche/d750-picture-control-usb.md.
// Shutter release: InitiateCaptureRecInMedia 0x9207 (0xFFFFFFFF = without autofocus, 0 = to the card), then DeviceReady 0x90C8
// and the Nikon events 0x90C7 (ObjectAdded 0x4002), like libgphoto2 (camlibs/ptp2/library.c, Nikon capture).
// --simulation: reads everything (DeviceInfo, C-9, 0xD200) and checks the blocks, writes nothing and does not release the shutter.
// --depuis N: resumes at shot N (after an interruption).
// --kelvin N: sets the color temperature (white balance already in K mode) for the session, put back at the end.
// --rapatrier K: read-only, fetches among the last K files on the card those missing from images/.
import Foundation
import ImageCaptureCore

let arguments: [String] = {   // without the options or their values (--depuis N, --rapatrier K, --kelvin N)
    let a = Array(CommandLine.arguments.dropFirst())
    return a.indices.filter { !a[$0].hasPrefix("--") && !($0 > 0 && ["--depuis", "--rapatrier", "--kelvin"].contains(a[$0 - 1])) }.map { a[$0] }
}()
let options = CommandLine.arguments
let simulation = options.contains("--simulation")
let depuis: Int = { if let i = options.firstIndex(of: "--depuis"), i + 1 < options.count { return Int(options[i + 1]) ?? 1 }; return 1 }()
guard arguments.count == 1 else { print("swift outils/d750_seance.swift <plan folder> [--simulation] [--depuis N] [--rapatrier K]"); exit(2) }
let dossier = URL(fileURLWithPath: arguments[0])
let images = dossier.appendingPathComponent("images")
let item: UInt32 = 209   // C-9
let reponses: [UInt16: String] = [0x2001: "OK", 0x2002: "general error", 0x2006: "parameters not supported",
                                  0x2007: "incomplete transfer", 0x200F: "access denied (U1/U2?)", 0x2019: "camera busy",
                                  0x201D: "parameter or block refused", 0xA001: "Nikon : HardwareError", 0xA002: "Nikon : OutOfFocus",
                                  0xA003: "Nikon : ChangeCameraModeFailed", 0xA004: "Nikon : InvalidStatus", 0xA00A: "Nikon : NoCardInSlot ?"]

struct Vue: Decodable { let numero: Int; let nom: String; let bloc: String; let octets: Int }
struct Plan: Decodable { let emplacement: String; let vues: [Vue] }
let plan: Plan = {
    guard let p = try? JSONDecoder().decode(Plan.self, from: Data(contentsOf: dossier.appendingPathComponent("plan.json"))) else {
        print("plan.json unreadable in \(dossier.path): first run python3 outils/d750_seance.py plan <folder>"); exit(2)
    }
    return p
}()

func controle(_ b: Data) -> String? {
    let o = { (i: Int) in b[b.startIndex + i] }
    guard b.count == 32 || b.count == 610 else { return "\(b.count) bytes: 32 or 610 expected" }
    guard (1...7).contains(o(0)), o(1) == (o(0) == 4 ? 1 : 0), o(2) == 1 else { return "base or flags invalid" }
    guard (3..<23).allSatisfy({ o($0) == 0 || (0x20..<0x7F).contains(o($0)) }), o(22) == 0, o(3) != 0 else { return "invalid name" }
    guard o(0) == 4 || o(23) == 0 else { return "quick adjust not allowed in a custom one" }
    guard o(31) == (b.count == 610 ? 1 : 0), b.count == 32 || (o(32) == 0x49 && o(33) == 0x30) else { return "inconsistent curve" }
    return nil
}
func nomDe(_ v: Data) -> String { v.count >= 23 ? String(decoding: v.subdata(in: (v.startIndex + 3)..<(v.startIndex + 23)).prefix { $0 != 0 }, as: UTF8.self) : "" }
func genre(_ v: Data) -> Int { v.count >= 3 ? Int(v[v.startIndex + 2]) : -1 }
func ecarts(_ a: Data, _ b: Data) -> [Int] {
    guard a.count == b.count else { return [-1] }
    return (0..<a.count).filter { a[a.startIndex + $0] != b[b.startIndex + $0] && !(a.count == 610 && ($0 == 28 || $0 == 29)) }
}
struct Lecteur {
    let d: Data; var i = 0
    init(_ d: Data) { self.d = d }
    mutating func u8() -> UInt8 { defer { i += 1 }; return i < d.count ? d[d.startIndex + i] : 0 }
    mutating func u16() -> UInt16 { UInt16(u8()) | UInt16(u8()) << 8 }
    mutating func u32() -> UInt32 { UInt32(u16()) | UInt32(u16()) << 16 }
    mutating func tableau16() -> [UInt16] { let n = Int(u32()); return n > 2000 ? [] : (0..<n).map { _ in u16() } }
    mutating func tableau32() -> [UInt32] { let n = Int(u32()); return n > 100000 ? [] : (0..<n).map { _ in u32() } }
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
    if p.count >= 12, p[p.startIndex + 4] == 2, Int(p[p.startIndex]) | Int(p[p.startIndex + 1]) << 8 | Int(p[p.startIndex + 2]) << 16 | Int(p[p.startIndex + 3]) << 24 == p.count {
        return p.subdata(in: (p.startIndex + 12)..<p.endIndex)
    }
    return p
}
func codeReponse(_ r: Data) -> UInt16 { r.count >= 8 ? UInt16(r[r.startIndex + 6]) | UInt16(r[r.startIndex + 7]) << 8 : 0 }
func texte(_ rc: UInt16) -> String { String(format: "0x%04x", rc) + " " + (reponses[rc] ?? "?") }
func petit<T: FixedWidthInteger>(_ v: T) -> Data { withUnsafeBytes(of: v.littleEndian) { Data($0) } }

final class Seance: NSObject, ICDeviceBrowserDelegate, ICCameraDeviceDelegate {
    let navigateur = ICDeviceBrowser()
    var boitier: ICCameraDevice?
    var pret = false, fini = false
    var transaction: UInt32 = 1
    var journal: [String] = []
    var vus = Set<UInt32>()          // files already fetched
    var fichiersParVue = 2           // NEF + JPEG

    // fetching has its own log: it must not overwrite the session's
    let nomJournal = options.contains("--rapatrier") ? "journal-rapatriement.txt" : "journal.txt"
    func note(_ s: String) { print(s); journal.append(s); try? journal.joined(separator: "\n").write(to: dossier.appendingPathComponent(nomJournal), atomically: true, encoding: .utf8) }

    // synchronous command, called from the worker thread (never from the main thread, which runs the loop)
    func envoyer(_ code: UInt16, _ params: [UInt32] = [], donnees: Data? = nil, delai: Double = 60) -> (Data, UInt16) {
        guard let b = boitier else { return (Data(), 0) }
        transaction += 1
        let s = DispatchSemaphore(value: 0); var res = (Data(), UInt16(0))
        b.requestSendPTPCommand(commande(code, transaction: transaction, parametres: params), outData: donnees) { d, r, e in
            if let e { self.note("  0x\(String(code, radix: 16)): error \(e.localizedDescription)") } else { res = (sansEntete(d), codeReponse(r)) }
            s.signal()
        }
        if s.wait(timeout: .now() + delai) == .timedOut { note("  0x\(String(code, radix: 16)): no answer in \(Int(delai)) s") }
        return res
    }

    func demarrer() {
        navigateur.delegate = self
        navigateur.browsedDeviceTypeMask = ICDeviceTypeMask(rawValue: ICDeviceTypeMask.camera.rawValue | ICDeviceLocationTypeMask.local.rawValue)!
        navigateur.start()
    }
    func deviceBrowser(_ browser: ICDeviceBrowser, didAdd device: ICDevice, moreComing: Bool) {
        guard boitier == nil, let b = device as? ICCameraDevice else { return }
        // another camera may be connected at the same time (the D40, October 2026): only the D750 is spoken to
        guard (b.name ?? "").uppercased().contains("D750") else { print("Ignored: \(b.name ?? "?") (not a D750)"); return }
        print("Camera found: \(b.name ?? "?")")
        boitier = b; b.delegate = self; b.requestOpenSession()
    }
    func deviceBrowser(_ browser: ICDeviceBrowser, didRemove device: ICDevice, moreGoing: Bool) {}
    func device(_ device: ICDevice, didOpenSessionWithError error: Error?) {
        if let error { print("Session refused: \(error.localizedDescription)"); fini = true; return }
        pret = true
        DispatchQueue.global().async { self.travail(); self.boitier?.requestCloseSession(); self.fini = true }
    }

    // pending Nikon events (0x90C7): list of (code, parameter)
    func evenements() -> [(UInt16, UInt32)] {
        let (d, rc) = envoyer(0x90C7, [], delai: 10)
        guard rc == 0x2001 else { return [] }
        var l = Lecteur(d); let n = Int(l.u16())
        return (0..<min(n, 500)).map { _ in (l.u16(), l.u32()) }
    }

    func travail() {
        try? FileManager.default.createDirectory(at: images, withIntermediateDirectories: true)
        note("Session \(Date()): \(plan.vues.count) shots, slot C-9" + (simulation ? " (SIMULATION: nothing is written, no shutter release)" : ""))
        var l = Lecteur(envoyer(0x1001).0)
        _ = l.u16(); _ = l.u32(); _ = l.u16(); _ = l.chaine(); _ = l.u16()
        let ops = Set(l.tableau16()); _ = l.tableau16(); _ = l.tableau16(); _ = l.tableau16(); _ = l.tableau16()
        _ = l.chaine(); let modele = l.chaine(), version = l.chaine()
        note("Model: \(modele) | firmware: \(version)")
        guard modele.contains("D750") else { note("This is not a D750: stopping."); return }
        let manquantes = [0x90CC, 0x90CD, 0x90CE, 0x9207, 0x90C7, 0x90C8, 0x1008, 0x1009, 0x1014, 0x1015, 0x1016].filter { !ops.contains(UInt16($0)) }
        guard manquantes.isEmpty else { note("Commands not announced: \(manquantes.map { String(format: "0x%04X", $0) }): stopping."); return }

        if let i = options.firstIndex(of: "--rapatrier"), i + 1 < options.count, let k = Int(options[i + 1]) {
            // read-only: the last k files on the card that are missing from images/ (end of an interrupted session, last shot)
            var lh = Lecteur(envoyer(0x1007, [0xFFFFFFFF, 0, 0]).0)
            let tous = lh.tableau32()
            let deja = Set(((try? FileManager.default.contentsOfDirectory(atPath: images.path)) ?? []).compactMap { $0.split(separator: "-").last.map(String.init) })
            for h in tous.suffix(k) {
                var l = Lecteur(envoyer(0x1008, [h]).0)
                _ = l.u32(); let format = l.u16()
                for _ in 0..<23 { _ = l.u16() }
                let nom = l.chaine()
                guard format != 0x3001, !nom.isEmpty, !deja.contains(nom) else { continue }
                let (data, rc) = envoyer(0x1009, [h], delai: 120)
                if rc == 0x2001, !data.isEmpty { try? data.write(to: images.appendingPathComponent("rapatrie-" + nom)) }
                note("Fetched \(nom): " + (rc == 0x2001 ? "\(data.count / 1024) KB" : texte(rc)))
            }
            return
        }
        // starting state: active Picture Control and C-9
        let desc = envoyer(0x1014, [0xD200]).0
        let type = desc.count >= 4 ? UInt16(desc[desc.startIndex + 2]) | UInt16(desc[desc.startIndex + 3]) << 8 : 4
        let (v, rcv) = envoyer(0x1015, [0xD200])
        guard rcv == 0x2001, !v.isEmpty else { note("Cannot read the active Picture Control (\(texte(rcv))): stopping."); return }
        let actif = type == 2 ? UInt32(v[v.startIndex]) : UInt32(v[v.startIndex]) | UInt32(v.count > 1 ? v[v.startIndex + 1] : 0) << 8
        let encode = { (n: UInt32) -> Data in type == 2 ? Data([UInt8(n & 0xFF)]) : petit(UInt16(n)) }
        let lu = envoyer(0x90CC, [item, 0]).0
        // resuming after an interruption: C-9 may contain a session shot; the original content is put back at the end,
        // saved at the first run in this folder, never overwritten afterwards
        let fichierAvant = dossier.appendingPathComponent("avant_c9.bin")
        let avant: Data
        if let d = try? Data(contentsOf: fichierAvant), !d.isEmpty { avant = d; note("Resuming: original content of C-9 read back from avant_c9.bin (\"\(nomDe(d))\")") }
        else { avant = lu; try? lu.write(to: fichierAvant) }
        note("Start: active Picture Control = \(actif); C-9 = " + (genre(lu) == 2 ? "empty" : "\"\(nomDe(lu))\""))
        let nomsDuPlan = Set(plan.vues.map { $0.nom })
        guard genre(lu) == 2 || nomsDuPlan.contains(nomDe(lu)) || options.contains("--remplacer") else {
            note("C-9 contains \"\(nomDe(lu))\", which is not a session shot: stopping (add --remplacer to use it anyway; its content is saved in avant_c9.bin)."); return
        }
        var blocs: [Int: Data] = [:]
        for vue in plan.vues {
            guard let b = try? Data(contentsOf: dossier.appendingPathComponent(vue.bloc)) else { note("Block \(vue.bloc) unreadable: stopping."); return }
            if let p = controle(b) { note("Shot \(vue.numero) (\(vue.nom)): block refused before anything was sent: \(p). Stopping."); return }
            blocs[vue.numero] = b
        }
        note("Blocks checked: \(blocs.count)")
        // --kelvin N: color temperature (0xD01E, UINT16) set for the session, put back to its starting value at the end;
        // only if the white balance is already in K mode (0x5005 = 0x8012)
        var kelvinDepart: UInt16? = nil
        if let i = options.firstIndex(of: "--kelvin"), i + 1 < options.count, let k = UInt16(options[i + 1]) {
            let wb = envoyer(0x1015, [0x5005]).0, t = envoyer(0x1015, [0xD01E]).0
            guard wb.count >= 2, UInt16(wb[wb.startIndex]) | UInt16(wb[wb.startIndex + 1]) << 8 == 0x8012, t.count >= 2 else {
                note("White balance not in K mode (choose K on the camera): stopping."); return }
            kelvinDepart = UInt16(t[t.startIndex]) | UInt16(t[t.startIndex + 1]) << 8
            note("Temperature: \(kelvinDepart!) K at the start, \(k) K for the session" + (simulation ? " (simulation: not set)" : ""))
            if !simulation {
                let rc = envoyer(0x1016, [0xD01E], donnees: petit(k)).1
                guard rc == 0x2001 else { note("Temperature setting refused (\(texte(rc))): stopping."); return }
            }
        }
        if simulation { note("Simulation finished: everything is ready, nothing has been written."); return }

        defer {
            // restoring the state, even after an error
            if genre(avant) == 2 { note("End: erasing C-9: \(texte(envoyer(0x90CE, [item]).1))") }
            else if genre(avant) == 1, controle(avant) == nil { note("End: C-9 put back as before: \(texte(envoyer(0x90CD, [item, 0], donnees: avant).1))") }
            note("End: active Picture Control put back to \(actif): \(texte(envoyer(0x1016, [0xD200], donnees: encode(actif)).1))")
            if let k = kelvinDepart { note("End: temperature put back to \(k) K: \(texte(envoyer(0x1016, [0xD01E], donnees: petit(k)).1))") }
        }
        _ = evenements()   // empties the queue
        for vue in plan.vues where vue.numero >= depuis {
            let b = blocs[vue.numero]!
            let rc = envoyer(0x90CD, [item, 0], donnees: b).1
            guard rc == 0x2001 else { note("Shot \(vue.numero) \(vue.nom): write refused (\(texte(rc))): stopping."); return }
            let e = ecarts(b, envoyer(0x90CC, [item, 0]).0)
            guard e.isEmpty else { note("Shot \(vue.numero) \(vue.nom): read-back different (bytes \(e)): stopping."); return }
            let rca = envoyer(0x1016, [0xD200], donnees: encode(item)).1
            guard rca == 0x2001 else { note("Shot \(vue.numero): activation of C-9 refused (\(texte(rca))): stopping."); return }
            guard let fichiers = declencher(), !fichiers.isEmpty else { note("Shot \(vue.numero) \(vue.nom): no image received: stopping."); return }
            for (handle, nomFichier) in fichiers {
                let (data, rco) = envoyer(0x1009, [handle], delai: 120)
                let cible = images.appendingPathComponent(String(format: "%02d-", vue.numero) + vue.nom.replacingOccurrences(of: " ", with: "_") + "-" + nomFichier)
                if rco == 0x2001, !data.isEmpty { try? data.write(to: cible) }
                note("Shot \(vue.numero) \(vue.nom): \(nomFichier) " + (rco == 0x2001 ? "\(data.count / 1024) KB" : "not fetched (\(texte(rco))), it stays on the card"))
            }
        }
        note("Session finished.")
    }

    // releases the shutter to the card and returns the files created (handle, name)
    func declencher() -> [(UInt32, String)]? {
        var rc: UInt16 = 0
        for _ in 0..<50 {
            rc = envoyer(0x9207, [0xFFFFFFFF, 0]).1
            if rc == 0x2006 { rc = envoyer(0x9207, [0xFFFFFFFF]).1 }
            if rc != 0x2019 { break }
            Thread.sleep(forTimeInterval: 0.2)
        }
        guard rc == 0x2001 else { note("  shutter release: \(texte(rc))"); return nil }
        // a shot's JPEG and NEF do not arrive together (the NEF may follow several seconds later, October 2026 session):
        // both files of the shot are waited for, and a file already fetched is never taken again
        let debut = Date(); var out: [(UInt32, String)] = []; var pretDepuis: Date?
        while Date().timeIntervalSince(debut) < 60 {
            for (code, h) in evenements() where code == 0x4002 && !vus.contains(h) {
                vus.insert(h)
                var l = Lecteur(envoyer(0x1008, [h]).0)
                _ = l.u32(); let format = l.u16()
                for _ in 0..<23 { _ = l.u16() }   // up to the name: 2+4+2+4+4+4+4+4+4+4+2+4+4 = 46 bytes after the format (ObjectInfo, PTP 1.0)
                let nom = l.chaine()
                if format != 0x3001 { out.append((h, nom.isEmpty ? String(format: "objet-%08x", h) : nom)) }
            }
            if pretDepuis == nil, envoyer(0x90C8, [], delai: 10).1 == 0x2001 { pretDepuis = Date() }
            if let t = pretDepuis, out.count >= fichiersParVue || Date().timeIntervalSince(t) > 20 { break }
            Thread.sleep(forTimeInterval: 0.3)
        }
        if !out.isEmpty { fichiersParVue = max(fichiersParVue, out.count) }
        return out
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

print("""
Before starting: tripod, still and varied scene (neutrals, sky, skin, red, yellow, green), M mode, manual focus,
fixed white balance (not Auto), Active D-Lighting off, NEF + JPEG fine, not in U1/U2.
""")
let seance = Seance()
seance.demarrer()
let limiteRecherche = Date().addingTimeInterval(20)
while !seance.fini && (seance.boitier != nil || Date() < limiteRecherche) { RunLoop.main.run(until: Date().addingTimeInterval(0.2)) }
if seance.boitier == nil { print("No camera found: switched on, USB cable connected? Close Photos and Image Capture if they open.") }
else { print("Log and images in \(dossier.path)") }
