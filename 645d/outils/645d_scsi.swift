// Pentax SCSI commands of the 645D in MSC mode (menu R2 "USB Connection" = MSC), without installing anything: macOS's IOUSBHost
// framework captures the device (one must be root: "If the caller has root privelages the entitlement and authorization
// is not needed", IOUSBHostDefinitions.h) and the tool itself speaks the Bulk-Only Transport (CBW, data, CSW).
//   sudo 645d_scsi lire                       INQUIRY, [00 04] identity, [01 01] version, [00 01] short status, [00 08] complete state
//   sudo 645d_scsi lire-reglages              in addition: [18 00] settings block (58 words: white balance, Kelvin, Custom Image)
// Protocol: pkTriggerCord, pentax_scsi_protocol.md (8-byte CDB, opcode 0xF0; 0x4F arguments, 0x24 command, 0x26 status,
// 0x49 reading the result). The 645D is big-endian: arguments and results in big-endian (recherche/645d-firmware-usb.md).
// Reading only: no command that changes a setting is sent (list `permises`); only [00 00] (connected mode,
// 1 then 0, like pkTriggerCord at each session) is allowed, and only if the identity is refused without it.
// The cards are unmounted before the capture; at the end, `destroy` gives the device back and macOS mounts them again.
// Launch: 645d_scsi.sh (macOS authorization window, no typing in the terminal).
// Results: 645d/sondes/usb/scsi-<timestamp>/. Analysis: 645d/recherche/645d-usb-et-reglages.md §6.
import Foundation
import IOKit
import IOUSBHost

let a = Array(CommandLine.arguments.dropFirst())
let action = a.first ?? "lire"
let horodatage: String = { let f = DateFormatter(); f.dateFormat = "yyyyMMdd-HHmmss"; return f.string(from: Date()) }()
let sortie = URL(fileURLWithPath: "645d/sondes/usb/scsi-\(horodatage)")
// (group, number) allowed: reads only
let permises: Set<[UInt8]> = [[0x00, 0x00], [0x00, 0x01], [0x00, 0x04], [0x01, 0x01], [0x00, 0x08], [0x18, 0x00]]
var journal: [String] = []
setvbuf(stdout, nil, _IONBF, 0)
func note(_ s: String) {
    print(s); journal.append(s)
    try? journal.joined(separator: "\n").write(toFile: "/private/tmp/645d_scsi-journal.txt", atomically: true, encoding: .utf8)
    try? FileManager.default.createDirectory(at: sortie, withIntermediateDirectories: true)
    try? journal.joined(separator: "\n").write(to: sortie.appendingPathComponent("journal.txt"), atomically: true, encoding: .utf8)
}
func hexa(_ d: Data, _ n: Int = 64) -> String { d.prefix(n).map { String(format: "%02x", $0) }.joined(separator: " ") + (d.count > n ? " …" : "") }
func be32(_ d: Data, _ i: Int) -> UInt32 { (0..<4).reduce(0) { $0 << 8 | UInt32(d[d.startIndex + i + $1]) } }
func le(_ v: UInt32) -> [UInt8] { [UInt8(v & 0xFF), UInt8(v >> 8 & 0xFF), UInt8(v >> 16 & 0xFF), UInt8(v >> 24)] }

guard getuid() == 0 else { print("To be run as root (sudo or macOS authorization window): the USB capture requires it."); exit(2) }

// 1. the 645D in MSC (vendor 0x25FB, product 0xF0)
let correspondance = IOServiceMatching("IOUSBHostDevice") as NSMutableDictionary
correspondance["idVendor"] = 0x25FB
correspondance["idProduct"] = 0xF0
let service = IOServiceGetMatchingService(kIOMainPortDefault, correspondance)
guard service != 0 else { print("No 645D in MSC (product 0xF0): menu R2 USB Connection = MSC, camera on and connected."); exit(1) }

// 2. unmount its cards (macOS will mount them again at the end); they are mounted a few seconds after the switch to MSC
func cartes() -> [String] { ((try? FileManager.default.contentsOfDirectory(atPath: "/Volumes")) ?? []).filter { $0.hasPrefix("645D") } }
for _ in 0..<20 where cartes().count < 2 { Thread.sleep(forTimeInterval: 1) }
for v in cartes() {
    let p = Process(); p.executableURL = URL(fileURLWithPath: "/usr/sbin/diskutil"); p.arguments = ["unmount", "/Volumes/\(v)"]
    try? p.run(); p.waitUntilExit()
    note("Card unmounted: /Volumes/\(v) (code \(p.terminationStatus))")
}

// 3. capture of the device: macOS removes its drivers, including that of the storage interface, which stays in place
// (IOUSBHostDefinitions.h). Do not reconfigure: that destroys the interface and the old one disappears while it is being opened
// (October crash).
let file = DispatchQueue(label: "645d.usb")
let peripherique: IOUSBHostDevice
do { peripherique = try IOUSBHostDevice(__ioService: service, options: [.deviceCapture], queue: file, interestHandler: { _, _, _ in }) }
catch { note("Capture refused: \(error)"); exit(1) }
note("Capture faite")
func interfaces() -> [io_service_t] {
    var r: [io_service_t] = [], enfants: io_iterator_t = 0
    IORegistryEntryGetChildIterator(service, kIOServicePlane, &enfants)
    while case let e = IOIteratorNext(enfants), e != 0 { if IOObjectConformsTo(e, "IOUSBHostInterface") != 0 { r.append(e) } else { IOObjectRelease(e) } }
    IOObjectRelease(enfants)
    return r
}
func identifiant(_ e: io_service_t) -> UInt64 { var i: UInt64 = 0; IORegistryEntryGetRegistryEntryID(e, &i); return i }
func pilotes(_ e: io_service_t) -> Int { var it: io_iterator_t = 0, n = 0; IORegistryEntryGetChildIterator(e, kIOServicePlane, &it); while case let c = IOIteratorNext(it), c != 0 { n += 1; IOObjectRelease(c) }; IOObjectRelease(it); return n }
// IOUSBHost crashes (NSException) when macOS refuses to open an interface: its error message comes out empty as root
// (October, "IOServiceOpen failed" in -[IOUSBHostObject openWithOptions:error:]). So we first do
// the same opening ourselves (IOServiceOpen, type 0, like the framework) and call the framework only if it succeeds.
func registre() {
    let p = Process(), tube = Pipe(); p.executableURL = URL(fileURLWithPath: "/usr/sbin/ioreg"); p.arguments = ["-r", "-c", "IOUSBHostDevice", "-w0", "-t"]
    p.standardOutput = tube; try? p.run()
    let t = String(decoding: tube.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self)   // read before waiting: otherwise the pipe
    p.waitUntilExit()                                                                           // plein bloque ioreg (octobre)
    var dedans = false
    for l in t.split(separator: "\n") { if l.contains("645D@") { dedans = true } else if l.hasPrefix("+-o") { dedans = false }; if dedans { note("  | " + l) } }
}
func ouvrable(_ e: io_service_t) -> kern_return_t {
    var c: io_connect_t = 0
    let kr = IOServiceOpen(e, mach_task_self_, 0, &c)
    if kr == KERN_SUCCESS { IOServiceClose(c) }
    return kr
}
var interface: IOUSBHostInterface?
func essayer(_ etiquette: String, _ exclus: Set<UInt64> = []) {
    for essai in 0..<20 where interface == nil {
        for e in interfaces() where interface == nil && !exclus.contains(identifiant(e)) {
            if pilotes(e) > 0 && essai < 10 { continue }   // storage driver not gone yet
            let kr = ouvrable(e)
            if essai % 5 == 0 || kr == KERN_SUCCESS { note("  \(etiquette) trial \(essai + 1): interface \(identifiant(e)), \(pilotes(e)) child(ren), IOServiceOpen 0x\(String(UInt32(bitPattern: kr), radix: 16))") }
            guard kr == KERN_SUCCESS else { continue }
            do { interface = try IOUSBHostInterface(__ioService: e, options: [], queue: file, interestHandler: { _, _, _ in }) }
            catch { note("  ouverture IOUSBHost : \(error)") }
        }
        if interface == nil { Thread.sleep(forTimeInterval: 0.5) }
    }
}
registre()
essayer("after capture")
if interface == nil {
    let anciennes = Set(interfaces().map(identifiant))
    note("Route 2: reconfiguration 1 without a driver, then a new interface")
    do { try peripherique.__configure(withValue: 1, matchInterfaces: false) } catch { note("  configuration : \(error)") }
    Thread.sleep(forTimeInterval: 1)
    registre()
    essayer("after reconfiguration", anciennes)
}
guard let interface else { note("Storage interface impossible to open: nothing sent to the camera."); registre(); peripherique.destroy(); exit(1) }

// bulk endpoints: the descriptors of the interface are read
var entree: IOUSBHostPipe?, sortieBulk: IOUSBHostPipe?
let config = interface.configurationDescriptor, desc = interface.interfaceDescriptor
var courant = UnsafePointer<IOUSBDescriptorHeader>(OpaquePointer(desc))
while let e = IOUSBGetNextEndpointDescriptor(config, desc, courant) {
    let adresse = e.pointee.bEndpointAddress, genre = e.pointee.bmAttributes & 0x03
    if genre == 2 {
        if adresse & 0x80 != 0 { entree = try? interface.copyPipe(withAddress: Int(adresse)) } else { sortieBulk = try? interface.copyPipe(withAddress: Int(adresse)) }
    }
    courant = UnsafePointer<IOUSBDescriptorHeader>(OpaquePointer(e))
}
guard let entree, let sortieBulk else { note("Bulk endpoints not found."); interface.destroy(); peripherique.destroy(); exit(1) }
note("645D captured: interface 0, bulk out 0x\(String(sortieBulk.endpointAddress, radix: 16)), in 0x\(String(entree.endpointAddress, radix: 16))")

// 4. Bulk-Only Transport
var etiquette: UInt32 = 1
enum Sens { case aucun, lecture(Int), ecriture(Data) }
func transfert(_ cdb: [UInt8], _ sens: Sens) -> (Data, UInt8)? {
    etiquette += 1
    var cbw = Data(le(0x43425355) + le(etiquette))
    switch sens {
    case .aucun: cbw += le(0) + [0x00]
    case .lecture(let n): cbw += le(UInt32(n)) + [0x80]
    case .ecriture(let d): cbw += le(UInt32(d.count)) + [0x00]
    }
    cbw += [0x00, UInt8(cdb.count)] + cdb + [UInt8](repeating: 0, count: 16 - cdb.count)
    do { try sortieBulk.__sendIORequest(with: NSMutableData(data: cbw), bytesTransferred: nil, completionTimeout: 5) }
    catch { note("  CBW \(hexa(Data(cdb))) : \(error)"); return nil }
    // a refused command may stall (STALL) the data phase: we clear it and read the CSW anyway
    var recu = Data()
    switch sens {
    case .aucun: break
    case .lecture(let n):
        let tampon = NSMutableData(length: n)!; var nb = 0
        do { try entree.__sendIORequest(with: tampon, bytesTransferred: &nb, completionTimeout: 10); recu = Data(tampon.prefix(nb)) }
        catch { note("  data \(hexa(Data(cdb))): \(error)"); try? entree.clearStall() }
    case .ecriture(let d):
        do { try sortieBulk.__sendIORequest(with: NSMutableData(data: d), bytesTransferred: nil, completionTimeout: 10) }
        catch { note("  data \(hexa(Data(cdb))): \(error)"); try? sortieBulk.clearStall() }
    }
    for essai in 0..<2 {
        let csw = NSMutableData(length: 13)!; var nb = 0
        do { try entree.__sendIORequest(with: csw, bytesTransferred: &nb, completionTimeout: 10) }
        catch { note("  CSW \(hexa(Data(cdb))): \(error)"); try? entree.clearStall(); if essai == 0 { continue } else { return nil } }
        let c = Data(csw)
        guard nb == 13, c.prefix(4) == Data(le(0x53425355)) else { note("  CSW invalide : \(hexa(c))"); return nil }
        return (recu, c[12])
    }
    return nil
}

// 5. commandes Pentax
func executer(_ groupe: UInt8, _ numero: UInt8, _ args: [UInt32] = []) -> (UInt8, Data)? {
    guard permises.contains([groupe, numero]) else { note("  [\(String(format: "%02X %02X", groupe, numero))] refused by the tool (not a read)"); return nil }
    if !args.isEmpty {
        let d = Data(args.flatMap { v in [UInt8(v >> 24), UInt8(v >> 16 & 0xFF), UInt8(v >> 8 & 0xFF), UInt8(v & 0xFF)] })
        guard transfert([0xF0, 0x4F, 0, 0, UInt8(d.count), 0, 0, 0], .ecriture(d))?.1 == 0 else { return nil }
    }
    guard transfert([0xF0, 0x24, groupe, numero, UInt8(4 * args.count), 0, 0, 0], .aucun)?.1 == 0 else { return nil }
    var etat = Data()
    for _ in 0..<100 {
        guard let (d, s) = transfert([0xF0, 0x26, 0, 0, 0, 0, 0, 0], .lecture(8)), s == 0, d.count == 8 else { return nil }
        etat = d
        if d[6] == 0x01 || d[7] & 0x80 != 0 { break }   // byte 6 = 1: result ready (pkTriggerCord get_result)
        Thread.sleep(forTimeInterval: 0.05)
    }
    guard etat.count == 8 else { return nil }
    let longueur = Int(etat[0]) | Int(etat[1]) << 8 | Int(etat[2]) << 16 | Int(etat[3]) << 24
    var resultat = Data()
    if etat[7] & 0x80 == 0, longueur > 0, longueur < 0x10000 {
        let n = (longueur + 3) & ~3
        if let (d, s) = transfert([0xF0, 0x49, 0, 0, UInt8(n & 0xFF), UInt8(n >> 8), 0, 0], .lecture(n)), s == 0 { resultat = d }
    }
    return (etat[7], resultat)
}
func texteEtat(_ s: UInt8) -> String { [0x00: "OK", 0x01: "OK", 0x81: "not available", 0x82: "refused", 0x83: "illegal parameter", 0x84: "refused (state)"][s] ?? String(format: "0x%02x", s) }

// INQUIRY standard
if let (d, s) = transfert([0x12, 0, 0, 0, 36, 0], .lecture(36)) {
    note("INQUIRY: status \(s) | \"\(String(decoding: d.dropFirst(8).prefix(8), as: UTF8.self))\" \"\(String(decoding: d.dropFirst(16).prefix(16), as: UTF8.self))\" \"\(String(decoding: d.dropFirst(32).prefix(4), as: UTF8.self))\"")
}
var lectures: [(UInt8, UInt8, String)] = [(0x00, 0x04, "identity"), (0x01, 0x01, "version"), (0x00, 0x01, "short status"), (0x00, 0x08, "complete state")]
if action == "lire-reglages" { lectures.append((0x18, 0x00, "settings block")) }
var connecte = false
if let (st, _) = executer(0x00, 0x04), st & 0x80 != 0 {
    note("[00 04] refused outside connected mode (\(texteEtat(st))): [00 00] 1")
    connecte = executer(0x00, 0x00, [1]) != nil
}
for (g, n, nom) in lectures {
    guard let (s, d) = executer(g, n) else { note("[\(String(format: "%02X %02X", g, n))] \(nom): no answer, stopping"); break }
    try? d.write(to: sortie.appendingPathComponent(String(format: "res_%02x%02x.bin", g, n)))
    let mots = stride(from: 0, to: d.count - 3, by: 4).map { be32(d, $0) }
    note("[\(String(format: "%02X %02X", g, n))] \(nom): \(texteEtat(s)), \(d.count) bytes | " + mots.prefix(16).map { String(format: "0x%X", $0) }.joined(separator: " "))
}
if connecte { note("[00 00] 0: \(executer(0x00, 0x00, [0]).map { texteEtat($0.0) } ?? "no answer")") }
interface.destroy()
peripherique.destroy()
note("End: device given back to macOS (the cards mount again by themselves).")
