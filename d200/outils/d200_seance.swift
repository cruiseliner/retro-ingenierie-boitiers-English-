// USB calibration session of the D200, one scene per batch, camera on a tripod: runs the plan of d200_seance.py
// (Optimize image choices, steps of Custom, custom curves), one shot per line, NEF and JPEG fetched.
// Goal: measure everything without flashing in order to build the firmware renderings afterwards (d200/recherche/d200-firmware-image.md).
//   python3 d200/outils/d200_seance.py plan <folder>
//   swift d200/outils/d200_seance.swift <folder> [--simulation] [--depuis N] [--rapatrier K]
// To be done by Thomas: tripod, fixed scene in daylight, USB cable, Photos and Image Capture closed. The rest is
// checked or set by the tool at the start: battery (at least 30%), space on the card, image size L, quality
// NEF + JPEG fine (the NEF embeds the camera's JPEG at full size), exposure compensation at 0. Exposure mode
// and focusing can stay as they are: each JPEG is compared with its own NEF.
// What the tool writes: Optimize image (0xD140), Tone compensation (0xD02B), Color mode (0xD02C), Saturation
// (0xD142), Hue (0xD02D) at each shot; White balance (0x5005) on Direct sunlight, Quality (0x5004) on 6 and
// Exposure compensation (0x5010) at 0 for the whole session. Starting
// values, with the Color space (0xD032), saved in avant.json (never overwritten: resuming puts back those of the first
// run), put back at the end, even after an error, then read back. Custom curve: CurveUpload 0x90C6 for the shots that
// have one, read back through CurveDownload 0x90C5 and compared byte by byte; the original one is saved in
// avant_courbe.bin (same rule) and sent back at the end. Nothing else: no firmware, no bank.
// Shutter release: InitiateCapture 0x100E to the card (the D200 does not have 0x9207), then Nikon events 0x90C7
// (ObjectAdded 0x4002) and DeviceReady 0x90C8, like d750_seance.swift.
// --simulation: reads everything and saves avant.json, writes nothing and does not release the shutter.
// --depuis N: resumes at shot N (after an interruption).
// --rapatrier K: read only, fetches from the last K files on the card those missing from images/.
// Analysis afterwards: python3 d200/outils/d200_nb.py comparer <folder> (B&W), python3 d200/outils/d200_simulateur.py valider <NEF>….
import Foundation
import ImageCaptureCore

let arguments: [String] = {
    let a = Array(CommandLine.arguments.dropFirst())
    return a.indices.filter { !a[$0].hasPrefix("--") && !($0 > 0 && ["--depuis", "--rapatrier"].contains(a[$0 - 1])) }.map { a[$0] }
}()
let options = CommandLine.arguments
let simulation = options.contains("--simulation")
let depuis: Int = { if let i = options.firstIndex(of: "--depuis"), i + 1 < options.count { return Int(options[i + 1]) ?? 1 }; return 1 }()
guard arguments.count == 1 else { print("swift d200/outils/d200_seance.swift <folder> [--simulation] [--depuis N] [--rapatrier K]"); exit(2) }
let dossier = URL(fileURLWithPath: arguments[0])
let images = dossier.appendingPathComponent("images")
let reponses: [UInt16: String] = [0x2001: "OK", 0x2002: "general error", 0x2006: "parameters not supported",
                                  0x2019: "camera busy", 0x201D: "value refused", 0xA002: "Nikon: OutOfFocus (switch to manual focus)",
                                  0xA004: "Nikon : InvalidStatus", 0xA00A: "Nikon : NoCardInSlot ?"]

// Optimize image: 0 Normal, 1 Softer, 2 Vivid, 3 More vivid, 4 Portrait, 5 Custom, 6 Black-and-white.
// Custom: tone 1 Normal, 2 Less contrast, 3 More contrast; color mode 0 I, 1 II, 2 III;
// saturation 1 Normal, 2 Moderate, 3 Enhanced; hue in degrees. Order of the menus, aligned with the factory values
// (d200/recherche/d200-ptp-usb.md §4). The Auto modes, which adapt to the scene, are left aside.
let OPTIMISER: UInt16 = 0xD140, TONS: UInt16 = 0xD02B, MODE: UInt16 = 0xD02C, SATURATION: UInt16 = 0xD142, TEINTE: UInt16 = 0xD02D
let BALANCE: UInt16 = 0x5005, ESPACE: UInt16 = 0xD032, ENSOLEILLE = 4
let QUALITE: UInt16 = 0x5004, NEF_FINE = 6, CORRECTION: UInt16 = 0x5010, BATTERIE: UInt16 = 0x5001, TAILLE: UInt16 = 0x5003
let PAR_VUE: UInt64 = 30_000_000   // NEF (≈ 16 MB) + JPEG fine (≈ 5 MB), with some margin
struct Vue: Decodable { let numero: Int; let nom: String; let reglages: [[Int]]; let courbe: String? }
struct Plan: Decodable { let vues: [Vue] }
let plan: [Vue] = {
    guard let p = try? JSONDecoder().decode(Plan.self, from: Data(contentsOf: dossier.appendingPathComponent("plan.json"))) else {
        print("plan.json unreadable in \(dossier.path): first run python3 d200/outils/d200_seance.py plan <folder>"); exit(2)
    }
    return p.vues
}()
let TAILLE_COURBE = 0x844
let touches: [UInt16] = [TONS, MODE, SATURATION, TEINTE, ESPACE, BALANCE, QUALITE, CORRECTION, OPTIMISER]   // order of restoration
let noms: [UInt16: String] = [OPTIMISER: "Optimize image", TONS: "Tone compensation", MODE: "Mode couleur",
                              SATURATION: "Saturation", TEINTE: "Teinte", BALANCE: "White balance", ESPACE: "Espace couleur",
                              QUALITE: "Image quality", CORRECTION: "Exposure compensation"]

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
// types PTP : 1 INT8, 2 UINT8, 3 INT16, 4 UINT16
func encoder(_ v: Int, type: UInt16) -> Data {
    switch type {
    case 1: return Data([UInt8(bitPattern: Int8(v))])
    case 3: return withUnsafeBytes(of: Int16(v).littleEndian) { Data($0) }
    case 4: return withUnsafeBytes(of: UInt16(v).littleEndian) { Data($0) }
    default: return Data([UInt8(v)])
    }
}

final class Seance: NSObject, ICDeviceBrowserDelegate, ICCameraDeviceDelegate {
    let navigateur = ICDeviceBrowser()
    var boitier: ICCameraDevice?
    var fini = false
    var transaction: UInt32 = 1
    var journal: [String] = []
    var vus = Set<UInt32>()
    var fichiersParVue = 2
    var types: [UInt16: UInt16] = [:]

    let nomJournal = options.contains("--rapatrier") ? "journal-rapatriement.txt" : "journal.txt"
    func note(_ s: String) { print(s); journal.append(s); try? journal.joined(separator: "\n").write(to: dossier.appendingPathComponent(nomJournal), atomically: true, encoding: .utf8) }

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
    // current value of a setting, read in its descriptor: code(2) type(2) access(1) default(n) current(n)
    func lire(_ code: UInt16) -> Int? {
        let (d, rc) = envoyer(0x1014, [UInt32(code)])
        guard rc == 0x2001, d.count >= 5 else { return nil }
        let t = UInt16(d[d.startIndex + 2]) | UInt16(d[d.startIndex + 3]) << 8
        types[code] = t
        let n = (t == 3 || t == 4) ? 2 : 1
        guard d.count >= 5 + 2 * n else { return nil }
        let o = d.startIndex + 5 + n
        switch t {
        case 1: return Int(Int8(bitPattern: d[o]))
        case 3: return Int(Int16(bitPattern: UInt16(d[o]) | UInt16(d[o + 1]) << 8))
        case 4: return Int(UInt16(d[o]) | UInt16(d[o + 1]) << 8)
        default: return Int(d[o])
        }
    }
    // writes then reads back
    func regler(_ code: UInt16, _ v: Int, noter: Bool = true) -> Bool {
        let rc = envoyer(0x1016, [UInt32(code)], donnees: encoder(v, type: types[code] ?? 2)).1
        let relu = lire(code)
        if rc != 0x2001 || relu != v { if noter { note("  \(noms[code] ?? "?") = \(v): \(texte(rc)), read back \(relu.map(String.init) ?? "?")") }; return false }
        return true
    }
    // linked settings (color mode II ⇔ Adobe RGB) are refused depending on the order: those refused on the first pass
    // are tried again once, after the others
    func reglerTout(_ liste: [(UInt16, Int)]) -> [(UInt16, Int)] {
        let refuses = liste.filter { !regler($0.0, $0.1, noter: false) }
        return refuses.filter { !regler($0.0, $0.1) }
    }

    func demarrer() {
        navigateur.delegate = self
        navigateur.browsedDeviceTypeMask = ICDeviceTypeMask(rawValue: ICDeviceTypeMask.camera.rawValue | ICDeviceLocationTypeMask.local.rawValue)!
        navigateur.start()
    }
    func deviceBrowser(_ browser: ICDeviceBrowser, didAdd device: ICDevice, moreComing: Bool) {
        guard boitier == nil, let b = device as? ICCameraDevice else { return }
        // the D750 will be connected at the same time for its own session: we talk only to the D200
        guard (b.name ?? "").uppercased().contains("D200") else { print("Ignored: \(b.name ?? "?") (not a D200)"); return }
        print("Camera found: \(b.name ?? "?")")
        boitier = b; b.delegate = self; b.requestOpenSession()
    }
    func deviceBrowser(_ browser: ICDeviceBrowser, didRemove device: ICDevice, moreGoing: Bool) {}
    func device(_ device: ICDevice, didOpenSessionWithError error: Error?) {
        if let error { print("Session refused: \(error.localizedDescription)"); fini = true; return }
        DispatchQueue.global().async { self.travail(); self.boitier?.requestCloseSession(); self.fini = true }
    }

    func evenements() -> [(UInt16, UInt32)] {
        let (d, rc) = envoyer(0x90C7, [], delai: 10)
        guard rc == 0x2001 else { return [] }
        var l = Lecteur(d); let n = Int(l.u16())
        return (0..<min(n, 500)).map { _ in (l.u16(), l.u32()) }
    }
    func nomObjet(_ h: UInt32) -> (UInt16, String) {
        var l = Lecteur(envoyer(0x1008, [h]).0)
        _ = l.u32(); let format = l.u16()
        for _ in 0..<23 { _ = l.u16() }   // up to the name (ObjectInfo, PTP 1.0)
        return (format, l.chaine())
    }

    func travail() {
        try? FileManager.default.createDirectory(at: images, withIntermediateDirectories: true)
        note("Session \(Date()): \(plan.count) shots" + (simulation ? " (SIMULATION: nothing is written, no shutter release)" : ""))
        var l = Lecteur(envoyer(0x1001).0)
        _ = l.u16(); _ = l.u32(); _ = l.u16(); _ = l.chaine(); _ = l.u16()
        let ops = Set(l.tableau16()); _ = l.tableau16(); _ = l.tableau16(); _ = l.tableau16(); _ = l.tableau16()
        _ = l.chaine(); let modele = l.chaine(), version = l.chaine()
        note("Model: \(modele) | firmware: \(version)")
        guard modele.contains("D200") else { note("This is not a D200: stopping."); return }
        let manquantes = [0x100E, 0x90C5, 0x90C6, 0x90C7, 0x90C8, 0x1004, 0x1005, 0x1007, 0x1008, 0x1009, 0x1014, 0x1016].filter { !ops.contains(UInt16($0)) }
        guard manquantes.isEmpty else { note("Commands not announced: \(manquantes.map { String(format: "0x%04X", $0) }): stopping."); return }

        if let i = options.firstIndex(of: "--rapatrier"), i + 1 < options.count, let k = Int(options[i + 1]) {
            var lh = Lecteur(envoyer(0x1007, [0xFFFFFFFF, 0, 0]).0)
            let deja = Set(((try? FileManager.default.contentsOfDirectory(atPath: images.path)) ?? []).compactMap { $0.split(separator: "-").last.map(String.init) })
            for h in lh.tableau32().suffix(k) {
                let (format, nom) = nomObjet(h)
                guard format != 0x3001, !nom.isEmpty, !deja.contains(nom) else { continue }
                let (data, rc) = envoyer(0x1009, [h], delai: 120)
                if rc == 0x2001, !data.isEmpty { try? data.write(to: images.appendingPathComponent("rapatrie-" + nom)) }
                note("Fetched \(nom): " + (rc == 0x2001 ? "\(data.count / 1024) Ko" : texte(rc)))
            }
            return
        }

        // starting state, saved at the first run and never overwritten (resuming after an interruption)
        let fichierAvant = dossier.appendingPathComponent("avant.json")
        var avant: [String: Int] = [:]
        for c in touches {
            guard let v = lire(c) else { note("Cannot read \(noms[c]!): stopping."); return }
            avant[String(format: "0x%04X", c)] = v
        }
        if let d = try? Data(contentsOf: fichierAvant), let a = try? JSONDecoder().decode([String: Int].self, from: d), a.count == touches.count {
            avant = a; note("Resuming: starting settings read back from avant.json")
        } else if let d = try? JSONEncoder().encode(avant) { try? d.write(to: fichierAvant) }
        note("Start: " + touches.map { "\(noms[$0]!) = \(avant[String(format: "0x%04X", $0)]!)" }.joined(separator: ", "))
        // checks at the start: battery, card, image size
        let batterie = lire(BATTERIE) ?? 0
        var ls = Lecteur(envoyer(0x1004).0); var libre: UInt64 = 0
        for id in ls.tableau32() {
            var l = Lecteur(envoyer(0x1005, [id]).0)
            _ = l.u16(); _ = l.u16(); _ = l.u16(); _ = l.u32(); _ = l.u32()   // types, access, capacity
            libre += UInt64(l.u32()) | UInt64(l.u32()) << 32
        }
        var lt = Lecteur(envoyer(0x1015, [UInt32(TAILLE)]).0); let taille = lt.chaine()
        let restantes = plan.filter { $0.numero >= depuis }.count
        note("Battery \(batterie)%; card: \(libre / 1_000_000) MB free for \(restantes) shots; image size \(taille)")
        guard batterie >= 30 else { note("Battery below 30%: charge it before the session. Stopping."); return }
        guard libre >= UInt64(restantes) * PAR_VUE else { note("Not enough space on the card (\(UInt64(restantes) * PAR_VUE / 1_000_000) MB needed): stopping."); return }
        guard taille.hasPrefix("3872") else { note("Image size \(taille): set it to L (3872 × 2592) in the Shooting menu. Stopping."); return }
        let fichierCourbe = dossier.appendingPathComponent("avant_courbe.bin")
        let (lue, rcc) = envoyer(0x90C5)
        guard rcc == 0x2001, lue.count == TAILLE_COURBE else { note("Cannot read the custom curve (\(texte(rcc)), \(lue.count) bytes): stopping."); return }
        let courbeAvant: Data
        if let d = try? Data(contentsOf: fichierCourbe), d.count == TAILLE_COURBE { courbeAvant = d; note("Resuming: original curve read back from avant_courbe.bin") }
        else { courbeAvant = lue; try? lue.write(to: fichierCourbe) }
        note("Starting custom curve: " + (courbeAvant[courbeAvant.startIndex] != 0 && courbeAvant[courbeAvant.startIndex + 1] != 0 ? "present" : "none (null header)"))
        var blocs: [String: Data] = [:]
        for v in plan {
            for r in v.reglages where r.count != 2 || noms[UInt16(r[0])] == nil { note("Shot \(v.numero): unknown setting \(r): stopping."); return }
            guard let c = v.courbe else { continue }
            guard let b = try? Data(contentsOf: dossier.appendingPathComponent(c)), b.count == TAILLE_COURBE, b[0] != 0, b[1] != 0 else {
                note("Shot \(v.numero): curve \(c) missing or invalid (2,116 bytes, bytes 0 and 1 non-zero): stopping."); return }
            blocs[c] = b
        }
        note("Plan checked: \(plan.count) shots, \(blocs.count) curves")
        if simulation { note("Simulation finished: everything was read, nothing was written."); return }

        defer {
            let rcf = envoyer(0x90C6, donnees: courbeAvant).1
            note("End: original custom curve sent back: " + (rcf == 0x2001 && envoyer(0x90C5).0 == courbeAvant ? "verified" : "FAILED (\(texte(rcf)))"))
            let echecs = Set(reglerTout(touches.map { ($0, avant[String(format: "0x%04X", $0)]!) }).map { $0.0 })
            for c in touches {
                note("End: \(noms[c]!) put back to \(avant[String(format: "0x%04X", c)]!): " + (echecs.contains(c) ? "FAILED, put it back in the menu" : "verified"))
            }
        }
        for (c, v) in [(BALANCE, ENSOLEILLE), (QUALITE, NEF_FINE), (CORRECTION, 0)] where !regler(c, v) {
            note("\(noms[c]!): session setting refused: stopping."); return
        }
        note("Set for the session: white balance Direct sunlight, quality NEF + JPEG fine, exposure compensation 0")
        _ = evenements()   // empties the queue
        for vue in plan where vue.numero >= depuis {
            if let c = vue.courbe, let b = blocs[c] {
                var rcu: UInt16 = 0
                for _ in 0..<20 { rcu = envoyer(0x90C6, donnees: b).1; if rcu != 0x2019 { break }; Thread.sleep(forTimeInterval: 0.3) }
                guard rcu == 0x2001, envoyer(0x90C5).0 == b else { note("Shot \(vue.numero) \(vue.nom): sending the curve was refused or it read back differently (\(texte(rcu))): stopping."); return }
            }
            if !reglerTout(vue.reglages.map { (UInt16($0[0]), $0[1]) }).isEmpty { note("Shot \(vue.numero) \(vue.nom): setting refused: stopping."); return }
            guard let fichiers = declencher(), !fichiers.isEmpty else { note("Shot \(vue.numero) \(vue.nom): no image received: stopping."); return }
            for (handle, nomFichier) in fichiers {
                let (data, rco) = envoyer(0x1009, [handle], delai: 120)
                let cible = images.appendingPathComponent(String(format: "%02d-", vue.numero) + vue.nom + "-" + nomFichier)
                if rco == 0x2001, !data.isEmpty { try? data.write(to: cible) }
                note("Shot \(vue.numero) \(vue.nom): \(nomFichier) " + (rco == 0x2001 ? "\(data.count / 1024) Ko" : "not fetched (\(texte(rco))), it stays on the card"))
            }
            if vue.numero == depuis, !fichiers.contains(where: { $0.1.uppercased().hasSuffix(".NEF") }) {
                note("No NEF: set the image quality to NEF + JPEG fine (or NEF), then run again with --depuis \(vue.numero): stopping."); return
            }
        }
        note("Session finished.")
    }

    // releases the shutter to the card and returns the files created (handle, name)
    func declencher() -> [(UInt32, String)]? {
        var rc: UInt16 = 0
        for _ in 0..<50 {
            rc = envoyer(0x100E, [0, 0]).1
            if rc != 0x2019 { break }
            Thread.sleep(forTimeInterval: 0.2)
        }
        guard rc == 0x2001 else { note("  shutter release: \(texte(rc))"); return nil }
        // the NEF can follow the JPEG by several seconds (D750, October 2026): we wait for both, without taking a file already seen
        let debut = Date(); var out: [(UInt32, String)] = []; var pretDepuis: Date?
        while Date().timeIntervalSince(debut) < 60 {
            for (code, h) in evenements() where code == 0x4002 && !vus.contains(h) {
                vus.insert(h)
                let (format, nom) = nomObjet(h)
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
Before running: tripod, fixed scene in daylight, USB cable, Photos and Image Capture closed.
Battery, card, size, quality, white balance and exposure compensation are checked or set by the tool, then put back.
""")
let seance = Seance()
seance.demarrer()
let limiteRecherche = Date().addingTimeInterval(20)
while !seance.fini && (seance.boitier != nil || Date() < limiteRecherche) { RunLoop.main.run(until: Date().addingTimeInterval(0.2)) }
if seance.boitier == nil { print("No D200 found: switched on (half-press the shutter button if it is asleep), USB cable connected? Close Photos and Image Capture.") }
else { print("Log and images in \(dossier.path)") }
