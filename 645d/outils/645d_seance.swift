// Test session of the Pentax 645D over USB (PTP, manufacturer mode): set the Custom Image, release the shutter, fetch PEF and JPEG.
// Settings only, like d750_preparer.swift: no byte of firmware, starting state saved before any write and put back at the end.
//   swift 645d/outils/645d_seance.swift <folder> --sauver             reads the 10 settings of the 8 Custom Image modes (avant-reglages.json,
//                                                                never overwritten); changes the mode during the reading, then puts it back
//   swift 645d/outils/645d_seance.swift <folder> --essai              one shot with the current settings, fetched (no write)
//   swift 645d/outils/645d_seance.swift <folder> [--simulation] [--depuis N]   runs plan.json: each shot sets, reads back, releases, fetches
//   swift 645d/outils/645d_seance.swift <folder> --remettre           puts avant-reglages.json back (each mode, then the starting mode)
//   swift 645d/outils/645d_seance.swift <folder> --rapatrier K        read only: fetches the last K files of the card
// plan.json: {"vues": [{"nom": "mono-d024-0", "reglages": {"D020": 5, "D024": 0}}, …]}; the mode (D020) is always written first,
// each setting applies to the current mode (firmware 1.33: one set of 10 parameters per mode, 645d/recherche/645d-firmware-usb.md §5.1).
// Codes: 0x9001 SetPentaxVendorMode (0x0D, 0x12E08, 1 then 0), 0x1015/0x1016 Get/SetDevicePropValue, 0x9011 shutter release
// (0 = single shot, 2 = full press; handler 0x10821140: [10 0C] 0, [10 0D] 0, then [10 05] with the 2nd parameter),
// 0x1007/0x1008/0x1009 to find and fetch the files created. Writes allowed: the list `ecrivables`, nothing else.
// The PEF is enough: it contains the full-size JPEG rendered by the camera with the Custom Image (JpgFromRaw, 7264 × 5440).
// A shot released over USB is not written to the card: the camera keeps it in memory under a provisional name and erases it
// when the session is closed. Each shot is therefore fetched before closing its session (23 shots lost in October without this).
// Safety: at the first command without an answer, the tool sends nothing more. In October, twice, the first write after a
// shot in the same session froze the camera's USB (battery removed): each shot is therefore made in a new session, opened
// once the state D003 is still. In Monochrome, filter through D024, not D021.
// Preconditions: tripod or stable support, fixed scene, fixed exposure (mode M) and focus (MF), fixed white balance,
// Photos and Image Capture closed. D750 and D200 may be connected: filter "645D". Results: 645d/recherche/645d-usb-et-reglages.md.
import Foundation
import ImageCaptureCore

let a = Array(CommandLine.arguments.dropFirst())
let options = CommandLine.arguments
let arguments = a.indices.filter { !a[$0].hasPrefix("--") && !($0 > 0 && ["--depuis", "--rapatrier"].contains(a[$0 - 1])) }.map { a[$0] }
guard arguments.count == 1 else { print("swift 645d/outils/645d_seance.swift <folder> [--sauver|--essai|--remettre|--rapatrier K|--simulation|--depuis N]"); exit(2) }
let dossier = URL(fileURLWithPath: arguments[0])
let images = dossier.appendingPathComponent("images")
let simulation = options.contains("--simulation"), sauver = options.contains("--sauver"), essai = options.contains("--essai"), remettre = options.contains("--remettre")
func valeurOption(_ nom: String) -> Int? { if let i = options.firstIndex(of: nom), i + 1 < options.count { return Int(options[i + 1]) }; return nil }
let depuis = valeurOption("--depuis") ?? 1, rapatrier = valeurOption("--rapatrier")

// settings of a Custom Image mode, read and put back by --sauver / --remettre (D023 and D028: write always refused by the firmware)
let parMode: [UInt16] = [0xD024, 0xD025, 0xD021, 0xD022, 0x5014, 0x5015, 0xD026, 0xD027, 0xD023, 0xD028]
let ecrivables: Set<UInt16> = [0xD020, 0xD021, 0xD022, 0xD024, 0xD025, 0xD026, 0xD027, 0x5014, 0x5015, 0xD023, 0xD028]
let noms: [UInt16: String] = [0xD020: "mode", 0xD021: "saturation", 0xD022: "hue", 0xD023: "D023", 0xD024: "D024", 0xD025: "D025",
                              0xD026: "D026", 0xD027: "D027", 0xD028: "D028", 0x5014: "contrast", 0x5015: "sharpness"]
let modes = ["Natural", "Bright", "Portrait", "Landscape", "Vibrant", "Monochrome", "Muted", "Reversal Film"]   // USB codes 0 to 7 (pkTriggerCord), to be confirmed through the EXIF
let reponses: [UInt16: String] = [0x2001: "OK", 0x2002: "general error", 0x2005: "not supported", 0x2006: "parameters not supported",
                                  0x200F: "access denied", 0x2017: "manufacturer mode closed", 0x2019: "camera busy", 0x201B: "value refused",
                                  0x201C: "value out of range", 0x201D: "parameter refused", 0xA001: "Pentax: shutter release failed"]
func texte(_ rc: UInt16) -> String { String(format: "0x%04x", rc) + " " + (reponses[rc] ?? "?") }

struct Lecteur {
    let d: Data; var i = 0
    init(_ d: Data) { self.d = d }
    mutating func u8() -> UInt8 { defer { i += 1 }; return i < d.count ? d[d.startIndex + i] : 0 }
    mutating func u16() -> UInt16 { UInt16(u8()) | UInt16(u8()) << 8 }
    mutating func u32() -> UInt32 { UInt32(u16()) | UInt32(u16()) << 16 }
    mutating func tableau32() -> [UInt32] { let n = Int(u32()); return n > 200000 ? [] : (0..<n).map { _ in u32() } }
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

struct Vue: Decodable { let nom: String; let reglages: [String: Int] }
struct Plan: Decodable { let vues: [Vue] }
struct Sauvegarde: Codable { var heure: String; var mode: Int; var modes: [String: [String: Int]] }

final class Seance: NSObject, ICDeviceBrowserDelegate, ICCameraDeviceDelegate {
    let navigateur = ICDeviceBrowser()
    var boitier: ICCameraDevice?
    var fini = false
    var transaction: UInt32 = 1
    var journal: [String] = []
    var connus = Set<UInt32>()
    var premiereOuverture = true
    let ouverture = DispatchSemaphore(value: 0), fermeture = DispatchSemaphore(value: 0)
    var bloque = false   // a command without an answer: nothing more is sent (October incident, camera frozen)
    let nomJournal = rapatrier != nil ? "journal-rapatriement.txt" : "journal.txt"
    func note(_ s: String) { print(s); journal.append(s); try? journal.joined(separator: "\n").write(to: dossier.appendingPathComponent(nomJournal), atomically: true, encoding: .utf8) }

    func envoyer(_ code: UInt16, _ params: [UInt32] = [], donnees: Data? = nil, delai: Double = 30) -> (Data, UInt16) {
        guard let b = boitier, !bloque else { return (Data(), 0) }
        if code == 0x1016, let p = params.first, !ecrivables.contains(UInt16(p)) { note("  write 0x\(String(p, radix: 16)) refused by the tool"); return (Data(), 0) }
        if simulation, [0x1016, 0x9011].contains(code) { return (Data(), 0x2001) }
        for _ in 0..<40 {
            transaction += 1
            let s = DispatchSemaphore(value: 0); var res = (Data(), UInt16(0))
            b.requestSendPTPCommand(commande(code, transaction: transaction, parametres: params), outData: donnees) { d, r, e in
                if let e { self.note("  0x\(String(code, radix: 16)): error \(e.localizedDescription)") } else { res = (sansEntete(d), codeReponse(r)) }
                s.signal()
            }
            if s.wait(timeout: .now() + delai) == .timedOut {
                bloque = true
                note("  0x\(String(code, radix: 16)): no answer in \(Int(delai)) s: STOP, no further command (switch the camera off and on again)")
                return res
            }
            if res.1 != 0x2019 { return res }
            Thread.sleep(forTimeInterval: 0.25)
        }
        return (Data(), 0x2019)
    }
    func lire(_ code: UInt16) -> Int? {
        let (d, rc) = envoyer(0x1015, [UInt32(code)])
        guard rc == 0x2001, !d.isEmpty else { return nil }
        return (0..<min(4, d.count)).reduce(0) { $0 | Int(d[d.startIndex + $1]) << (8 * $1) }
    }
    // written then read back; returns true if the value read back is the right one
    func regler(_ code: UInt16, _ v: Int, silencieux: Bool = false) -> Bool {
        let avant = lire(code)
        if avant == v { return true }
        let octets = code == 0xD029 || code == 0xD013 ? 4 : 1
        let rc = envoyer(0x1016, [UInt32(code)], donnees: Data((0..<octets).map { UInt8(truncatingIfNeeded: v >> (8 * $0)) }), delai: 15).1
        if bloque { return false }
        let relu = simulation ? v : lire(code)
        if rc != 0x2001 || relu != v {
            note("  \(noms[code] ?? "?") (0x\(String(code, radix: 16, uppercase: true))) = \(v): \(texte(rc)), read back \(relu.map(String.init) ?? "?")"); return false
        }
        if !silencieux { note("  \(noms[code] ?? "?"): \(avant.map(String.init) ?? "?") → \(v)") }
        return true
    }
    func handles() -> [UInt32]? {
        let (d, rc) = envoyer(0x1007, [0xFFFFFFFF, 0, 0], delai: 60)
        guard rc == 0x2001 else { return nil }
        var l = Lecteur(d); return l.tableau32()
    }
    func rapatrierObjet(_ h: UInt32, prefixe: String) -> String {
        var l = Lecteur(envoyer(0x1008, [h]).0)
        _ = l.u32(); let format = l.u16(); for _ in 0..<23 { _ = l.u16() }
        let nom = l.chaine()
        if format == 0x3001 { return "folder \(nom)" }
        let (data, rc) = envoyer(0x1009, [h], delai: 240)
        guard rc == 0x2001, !data.isEmpty else { return "\(nom) not fetched (\(texte(rc)))" }
        try? data.write(to: images.appendingPathComponent(prefixe + nom))
        return "\(prefixe + nom) \(data.count / 1024) KB"
    }
    // releases the shutter (single shot, full press) and fetches the files that have appeared
    func declencher(_ prefixe: String) -> Bool {
        let rc = envoyer(0x9011, [0, 2, 0], delai: 60).1
        guard rc == 0x2001 else { note("  shutter release: \(texte(rc))"); return false }
        if simulation { return true }
        // the PEF and the JPEG do not necessarily arrive together (D750): we wait until the list has not changed for 4 s
        let debut = Date(); var nouveaux: [UInt32] = []; var change = Date()
        while Date().timeIntervalSince(debut) < 90 {
            Thread.sleep(forTimeInterval: 0.7)
            guard let hs = handles() else { continue }
            let n = hs.filter { !connus.contains($0) }
            if n.count != nouveaux.count { nouveaux = n; change = Date() }
            if !nouveaux.isEmpty && Date().timeIntervalSince(change) > 4 { break }
        }
        if nouveaux.isEmpty { note("  no new file on the card in 90 s"); return false }
        // a shot taken over USB is NOT written to the card: it exists only in memory, until the end of the session (October)
        for h in nouveaux { connus.insert(h); note("  " + rapatrierObjet(h, prefixe: prefixe)) }
        return lire(0x5001) != nil
    }
    func releverModes() -> Sauvegarde? {
        guard let depart = lire(0xD020) else { note("Custom Image mode unreadable: stopping."); return nil }
        var s = Sauvegarde(heure: "\(Date())", mode: depart, modes: [:])
        for m in 0..<8 {
            if m != depart && !regler(0xD020, m, silencieux: true) { note("  mode \(m): impossible to select"); continue }
            var r: [String: Int] = [:]
            for c in parMode { if let v = lire(c) { r[String(format: "%04X", c)] = v } }
            s.modes["\(m)"] = r
            note("  \(m) \(modes[m]) : " + parMode.map { c in "\(noms[c]!) \(r[String(format: "%04X", c)].map(String.init) ?? "?")" }.joined(separator: ", "))
        }
        _ = regler(0xD020, depart, silencieux: true)
        note("  mode put back: \(depart) \(modes[depart])")
        return s
    }

    func travail() {
        try? FileManager.default.createDirectory(at: images, withIntermediateDirectories: true)
        note("645D session \(Date())" + (simulation ? " (SIMULATION: nothing is written, no shutter release)" : ""))
        guard envoyer(0x9001, [0x0D, 0x12E08, 1]).1 == 0x2001 else { note("Manufacturer mode refused: stopping."); return }
        defer { if !bloque { note("Manufacturer mode closed: \(texte(envoyer(0x9001, [0x0D, 0x12E08, 0]).1))") } }
        if let b = lire(0x5001) { note("Battery \(b)%") }
        connus = Set(handles() ?? [])
        note("Files already on the card: \(connus.count)")

        if let k = rapatrier {
            for h in connus.sorted().suffix(k) { note("  " + rapatrierObjet(h, prefixe: "rapatrie-")) }
            return
        }
        let fichierAvant = dossier.appendingPathComponent("avant-reglages.json")
        if sauver {
            if FileManager.default.fileExists(atPath: fichierAvant.path) { note("avant-reglages.json already exists: kept as it is (state of the first reading)."); return }
            note("Reading of the 8 modes:")
            guard let s = releverModes() else { return }
            let enc = JSONEncoder(); enc.outputFormatting = [.prettyPrinted, .sortedKeys]
            if !simulation, let d = try? enc.encode(s) { try? d.write(to: fichierAvant) }
            return
        }
        if remettre {
            guard let d = try? Data(contentsOf: fichierAvant), let s = try? JSONDecoder().decode(Sauvegarde.self, from: d) else { note("avant-reglages.json missing: nothing to put back."); return }
            var ok = true
            for m in 0..<8 {
                guard let r = s.modes["\(m)"] else { continue }
                if !regler(0xD020, m, silencieux: true) { ok = false; continue }
                for c in parMode where c != 0xD023 && c != 0xD028 { if let v = r[String(format: "%04X", c)], !regler(c, v) { ok = false } }
                for c in parMode { if let v = r[String(format: "%04X", c)], lire(c) != v { note("  mode \(m): \(noms[c]!) read back \(lire(c).map(String.init) ?? "?") instead of \(v)"); ok = false } }
            }
            if !regler(0xD020, s.mode, silencieux: true) { ok = false }
            note(ok ? "Starting settings put back (8 modes, mode \(s.mode) \(modes[s.mode]))." : "Restore incomplete: see above.")
            return
        }
        if essai {
            let n = ((try? FileManager.default.contentsOfDirectory(atPath: images.path)) ?? []).count / 2 + 1
            note("Trial shot, current settings (mode \(lire(0xD020).map(String.init) ?? "?")):")
            _ = declencher(String(format: "essai%02d-", n))
            return
        }
        guard FileManager.default.fileExists(atPath: fichierAvant.path) else { note("Run --sauver first (starting state)."); return }
        guard let p = try? JSONDecoder().decode(Plan.self, from: Data(contentsOf: dossier.appendingPathComponent("plan.json"))) else { note("plan.json unreadable."); return }
        var premiere = true
        for (i, v) in p.vues.enumerated() where i + 1 >= depuis {
            if !premiere && !nouvelleSession() { note("  stopping before shot \(i + 1): resume with --depuis \(i + 1)"); return }
            premiere = false
            note(String(format: "Shot %02d/%02d %@", i + 1, p.vues.count, v.nom))
            var ok = true
            if let m = v.reglages["D020"] { ok = regler(0xD020, m) && ok }
            for (k, val) in v.reglages.sorted(by: { $0.key < $1.key }) where k != "D020" {
                guard let c = UInt16(k, radix: 16) else { continue }
                ok = regler(c, val) && ok
            }
            if !ok { note("  setting refused: shot made anyway (the EXIF will tell what was applied)") }
            if bloque { note("  stopped on a freeze: resume with --depuis \(i + 1) after restarting the camera"); return }
            if !declencher(String(format: "%02d-%@-", i + 1, v.nom)) { note("  shot missed: resume with --depuis \(i + 1)"); return }
        }
        note("Plan finished. Put the starting state back: --remettre")
    }

    func demarrer() {
        navigateur.delegate = self
        navigateur.browsedDeviceTypeMask = ICDeviceTypeMask(rawValue: ICDeviceTypeMask.camera.rawValue | ICDeviceLocationTypeMask.local.rawValue)!
        navigateur.start()
    }
    func deviceBrowser(_ browser: ICDeviceBrowser, didAdd device: ICDevice, moreComing: Bool) {
        guard boitier == nil, let b = device as? ICCameraDevice, (b.name ?? "").uppercased().contains("645D"), !(b.transportType ?? "").contains("MassStorage") else { return }
        print("Camera found: \(b.name ?? "?")")
        boitier = b; b.delegate = self; b.requestOpenSession()
    }
    func deviceBrowser(_ browser: ICDeviceBrowser, didRemove device: ICDevice, moreGoing: Bool) {}
    func device(_ device: ICDevice, didOpenSessionWithError error: Error?) {
        if !premiereOuverture { if let error { note("  session refused: \(error.localizedDescription)") } else { ouverture.signal() }; return }
        premiereOuverture = false
        if let error { print("Session refused: \(error.localizedDescription)"); fini = true; return }
        DispatchQueue.global().async { self.travail(); if !self.bloque { self.boitier?.requestCloseSession() }; self.fini = true }
    }
    func device(_ device: ICDevice, didCloseSessionWithError error: Error?) { fermeture.signal() }
    // After a shot, the first write in the same session got no answer (October, twice: battery
    // removed). What worked: close the session, open another one, then write. We also wait until the state D003 no longer changes.
    func nouvelleSession() -> Bool {
        guard let b = boitier, !bloque else { return false }
        _ = envoyer(0x9001, [0x0D, 0x12E08, 0])
        b.requestCloseSession()
        if fermeture.wait(timeout: .now() + 15) == .timedOut { note("  closing the session: no answer"); bloque = true; return false }
        Thread.sleep(forTimeInterval: 5)
        b.requestOpenSession()
        if ouverture.wait(timeout: .now() + 20) == .timedOut { note("  opening the session: no answer"); bloque = true; return false }
        guard envoyer(0x9001, [0x0D, 0x12E08, 1]).1 == 0x2001 else { note("  manufacturer mode refused on reopening"); return false }
        var precedent: [UInt8] = [], stables = 0
        let debut = Date()
        while Date().timeIntervalSince(debut) < 40 {
            let (d, rc) = envoyer(0x1015, [0xD003])
            guard rc == 0x2001 else { return false }
            // words 91 to 96: sensors (temperatures, voltages), they change by themselves
            let m = [UInt8](d.prefix(4 + 91 * 4)) + [UInt8](d.dropFirst(4 + 97 * 4))
            stables = m == precedent ? stables + 1 : 0
            precedent = m
            if stables >= 2 { break }
            Thread.sleep(forTimeInterval: 1)
        }
        if stables < 2 { note("  state still changing after 40 s: stopping to be safe"); return false }
        connus = Set(handles() ?? Array(connus))
        return true
    }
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

let seance = Seance()
seance.demarrer()
let limiteRecherche = Date().addingTimeInterval(20)
while !seance.fini && (seance.boitier != nil || Date() < limiteRecherche) { RunLoop.main.run(until: Date().addingTimeInterval(0.2)) }
if seance.boitier == nil { print("No 645D found: switched on (half-press if it is in standby), USB cable connected, PTP mode? Close Photos and Image Capture.") }
