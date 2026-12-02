// Draws Corebot's avatar: an original, abstract companion figure.
//
// Portrait 750x1108, matching what the pages expect:
//   bubble.html #head  72px circle, object-fit: cover, object-position 50% 12%
//                      -> shows original y 43..793, so the head sits at y~420
//   voice.html  #orb   240x320, img at 92% width, bottom-anchored
//   voice.html  .pip   52px circle, img at 150% -> the top ~45%
//
// No photograph and no likeness of any person: gradients and geometry only.
//
//   swift make-avatar.swift out.png
import AppKit

let out = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "avatar.png"
let W = 750.0, H = 1108.0

func rgb(_ hex: UInt32, _ a: Double = 1) -> CGColor {
  CGColor(red: Double((hex >> 16) & 0xff) / 255, green: Double((hex >> 8) & 0xff) / 255,
          blue: Double(hex & 0xff) / 255, alpha: a)
}
let space = CGColorSpaceCreateDeviceRGB()
func grad(_ stops: [(CGColor, CGFloat)]) -> CGGradient {
  CGGradient(colorsSpace: space, colors: stops.map { $0.0 } as CFArray,
             locations: stops.map { $0.1 })!
}

guard let ctx = CGContext(data: nil, width: Int(W), height: Int(H), bitsPerComponent: 8,
                          bytesPerRow: 0, space: space,
                          bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
else { fatalError("no context") }

// Work in screen coordinates: y = 0 at the top.
ctx.translateBy(x: 0, y: H); ctx.scaleBy(x: 1, y: -1)
ctx.setAllowsAntialiasing(true)

let orbC = CGPoint(x: 375, y: 428), orbR = 246.0
let horizon = 838.0

// 1. Ground. Matches #head's #151a24 so the circular crop blends into the bubble.
ctx.drawLinearGradient(grad([(rgb(0x1b2130), 0), (rgb(0x151a24), 0.5), (rgb(0x0f131c), 1)]),
                       start: CGPoint(x: 0, y: 0), end: CGPoint(x: 0, y: H), options: [])

// 2. Bloom. The orb is the only light source, so everything else answers to it.
ctx.drawRadialGradient(grad([(rgb(0x8b5cf6, 0.40), 0), (rgb(0x6d4bd8, 0.17), 0.42),
                             (rgb(0x4d74ff, 0.07), 0.72), (rgb(0x8b5cf6, 0), 1)]),
                       startCenter: orbC, startRadius: 0,
                       endCenter: orbC, endRadius: 520, options: [])

// 3. The cradle: one wide, shallow curve the orb rests in. Deliberately not
//    shoulders — a head-and-shoulders silhouette reads as a "no profile picture"
//    placeholder, which is the one thing an avatar must not look like.
let cradle = CGPath(ellipseIn: CGRect(x: -210, y: horizon, width: 1170, height: 560), transform: nil)
ctx.saveGState()
ctx.addPath(cradle); ctx.clip()
ctx.drawLinearGradient(grad([(rgb(0x2b3450), 0), (rgb(0x1d2435), 0.45), (rgb(0x151b27), 1)]),
                       start: CGPoint(x: 0, y: horizon), end: CGPoint(x: 0, y: H), options: [])
// Light spilling onto the cradle from directly under the orb.
ctx.drawRadialGradient(grad([(rgb(0x8b5cf6, 0.30), 0), (rgb(0x6d4bd8, 0.10), 0.55), (rgb(0x8b5cf6, 0), 1)]),
                       startCenter: CGPoint(x: 375, y: horizon + 14), startRadius: 0,
                       endCenter: CGPoint(x: 375, y: horizon + 14), endRadius: 330, options: [])
// A soft reflection, so the orb sits in the scene instead of on top of it.
ctx.saveGState()
ctx.addPath(CGPath(ellipseIn: CGRect(x: 375 - 150, y: horizon + 4, width: 300, height: 92), transform: nil))
ctx.clip()
ctx.drawLinearGradient(grad([(rgb(0xa78bfa, 0.17), 0), (rgb(0xa78bfa, 0), 1)]),
                       start: CGPoint(x: 0, y: horizon + 6), end: CGPoint(x: 0, y: horizon + 110), options: [])
ctx.restoreGState()
ctx.restoreGState()

// Rim light along the cradle's edge, catching the orb.
ctx.saveGState()
ctx.addPath(cradle); ctx.clip()
ctx.setStrokeColor(rgb(0xa78bfa, 0.34)); ctx.setLineWidth(4)
ctx.addPath(cradle); ctx.strokePath()
ctx.restoreGState()

// 4. The orb. The one saturated element, so the eye lands here at any size.
let orbRect = CGRect(x: orbC.x - orbR, y: orbC.y - orbR, width: orbR * 2, height: orbR * 2)
ctx.saveGState()
ctx.addEllipse(in: orbRect); ctx.clip()
ctx.drawLinearGradient(grad([(rgb(0xb79dfb), 0), (rgb(0x8b5cf6), 0.40), (rgb(0x5b82ff), 0.80), (rgb(0x3d6bff), 1)]),
                       start: CGPoint(x: orbC.x - orbR, y: orbC.y - orbR),
                       end: CGPoint(x: orbC.x + orbR, y: orbC.y + orbR), options: [])
ctx.drawRadialGradient(grad([(rgb(0xffffff, 0.50), 0), (rgb(0xffffff, 0), 1)]),
                       startCenter: CGPoint(x: orbC.x - 74, y: orbC.y - 86), startRadius: 0,
                       endCenter: CGPoint(x: orbC.x - 74, y: orbC.y - 86), endRadius: 180, options: [])
// Weight at the base, so it reads spherical rather than flat.
ctx.drawLinearGradient(grad([(rgb(0x000000, 0), 0), (rgb(0x171a3d, 0.42), 1)]),
                       start: CGPoint(x: orbC.x, y: orbC.y + 30),
                       end: CGPoint(x: orbC.x, y: orbC.y + orbR), options: [])
// Bounced light off the cradle, along the lower edge.
ctx.drawRadialGradient(grad([(rgb(0xa78bfa, 0.34), 0), (rgb(0xa78bfa, 0), 1)]),
                       startCenter: CGPoint(x: orbC.x, y: orbC.y + orbR - 26), startRadius: 0,
                       endCenter: CGPoint(x: orbC.x, y: orbC.y + orbR - 26), endRadius: 150, options: [])
ctx.restoreGState()

// 5. Crisp rim.
ctx.setStrokeColor(rgb(0xc9b8fd, 0.58)); ctx.setLineWidth(3)
ctx.strokeEllipse(in: orbRect.insetBy(dx: 1.5, dy: 1.5))

// 6. A single quiet arc: presence without a face. No eyes, nothing to read as a
//    person, and nothing that could resemble anyone.
ctx.setStrokeColor(rgb(0xffffff, 0.28)); ctx.setLineWidth(9); ctx.setLineCap(.round)
ctx.addArc(center: orbC, radius: orbR - 54, startAngle: .pi * 0.88, endAngle: .pi * 1.32, clockwise: false)
ctx.strokePath()

guard let img = ctx.makeImage() else { fatalError("no image") }
let rep = NSBitmapImageRep(cgImage: img)
guard let png = rep.representation(using: .png, properties: [:]) else { fatalError("no png") }
try! png.write(to: URL(fileURLWithPath: out))
print("wrote \(out)  \(Int(W))x\(Int(H))")
