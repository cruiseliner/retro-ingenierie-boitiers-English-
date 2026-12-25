// Develops a RAW (RAF, NEF…) with the macOS decoder, without a curve or a look:
// 16-bit TIFF output in linear sRGB, reduced, pixels in the sensor's orientation.
// Serves as a "scene" reference to measure a rendering (Classic Chrome…) against its RAW.
//
//   swiftc -O outils/raw_lineaire.swift -o <throwaway folder>/raw_lineaire
//   raw_lineaire <input.RAF> <output.tif> [scale=0.125]
import CoreImage
import Foundation

let args = CommandLine.arguments
guard args.count >= 3 else {
    FileHandle.standardError.write("usage: raw_lineaire <raw> <output.tif> [scale]\n".data(using: .utf8)!)
    exit(2)
}
let entree = URL(fileURLWithPath: args[1])
let sortie = URL(fileURLWithPath: args[2])
let echelle = args.count > 3 ? Float(args[3]) ?? 0.125 : 0.125

guard let raw = CIRAWFilter(imageURL: entree) else {
    FileHandle.standardError.write("unreadable RAW: \(args[1])\n".data(using: .utf8)!)
    exit(1)
}
raw.boostAmount = 0              // linear response, no base curve
raw.boostShadowAmount = 0
raw.isGamutMappingEnabled = false
raw.exposure = 0
raw.shadowBias = 0
raw.localToneMapAmount = 0
raw.contrastAmount = 0
raw.extendedDynamicRangeAmount = 0
raw.sharpnessAmount = 0
raw.luminanceNoiseReductionAmount = 0
raw.colorNoiseReductionAmount = 0
raw.orientation = .up             // no rotation: same orientation as the pixels stored in the JPG
raw.scaleFactor = echelle

guard let image = raw.outputImage else {
    FileHandle.standardError.write("development failed\n".data(using: .utf8)!)
    exit(1)
}
let lineaire = CGColorSpace(name: CGColorSpace.linearSRGB)!
let contexte = CIContext(options: [.workingColorSpace: lineaire])
do {
    try contexte.writeTIFFRepresentation(of: image, to: sortie, format: .RGBA16, colorSpace: lineaire, options: [:])
} catch {
    FileHandle.standardError.write("cannot write: \(error)\n".data(using: .utf8)!)
    exit(1)
}
print("\(Int(image.extent.width))x\(Int(image.extent.height)) \(sortie.path)")
