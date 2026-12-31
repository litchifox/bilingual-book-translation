import Foundation
import PDFKit
import Vision
import CoreGraphics

struct LineItem: Codable {
    let text: String
    let x: Double
    let y: Double
    let w: Double
    let h: Double
    let confidence: Float
}

struct PageResult: Codable {
    let pdfPage: Int
    let width: Double
    let height: Double
    let lines: [LineItem]
}

let args = CommandLine.arguments
guard args.count >= 5 else {
    fputs("Usage: ocr_pdf <pdf_path> <start_page_1based> <end_page_1based> <output_jsonl> [scale=2.5] [languages=en-GB,en-US]\n", stderr)
    exit(1)
}

let pdfPath = args[1]
let startPage = Int(args[2]) ?? 1
let endPage = Int(args[3]) ?? 1
let outputPath = args[4]
let scale: CGFloat = args.count >= 6 ? CGFloat(Double(args[5]) ?? 2.5) : 2.5
let languages: [String] = args.count >= 7 ? args[6].split(separator: ",").map(String.init) : ["en-GB", "en-US"]

guard let pdfDoc = PDFDocument(url: URL(fileURLWithPath: pdfPath)) else {
    fputs("Failed to open PDF: \(pdfPath)\n", stderr)
    exit(1)
}

let totalPages = pdfDoc.pageCount
let clampedStart = max(1, startPage)
let clampedEnd = min(totalPages, endPage)
let count = clampedEnd - clampedStart + 1

guard count > 0 else {
    fputs("Invalid page range\n", stderr)
    exit(1)
}

func renderPage(_ page: PDFPage, scale: CGFloat) -> CGImage? {
    let mediaBox = page.bounds(for: .mediaBox)
    let imgWidth = Int(mediaBox.width * scale)
    let imgHeight = Int(mediaBox.height * scale)
    guard imgWidth > 0, imgHeight > 0 else { return nil }
    let colorSpace = CGColorSpaceCreateDeviceRGB()
    guard let ctx = CGContext(
        data: nil,
        width: imgWidth,
        height: imgHeight,
        bitsPerComponent: 8,
        bytesPerRow: 0,
        space: colorSpace,
        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
    ) else { return nil }
    ctx.setFillColor(CGColor(red: 1, green: 1, blue: 1, alpha: 1))
    ctx.fill(CGRect(x: 0, y: 0, width: imgWidth, height: imgHeight))
    ctx.scaleBy(x: scale, y: scale)
    page.draw(with: .mediaBox, to: ctx)
    return ctx.makeImage()
}

// Fast 1-page preflight to fail immediately if Vision XPC is blocked by sandbox
do {
    guard let preDoc = PDFDocument(url: URL(fileURLWithPath: pdfPath)),
          let prePage = preDoc.page(at: clampedStart - 1),
          let cgImage = renderPage(prePage, scale: scale) else {
        fputs("Preflight failed: could not render start page \(clampedStart)\n", stderr)
        exit(2)
    }
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.recognitionLanguages = languages
    req.usesLanguageCorrection = true
    try VNImageRequestHandler(cgImage: cgImage, options: [:]).perform([req])
} catch {
    fputs("Preflight Vision OCR failed: \(error)\n", stderr)
    exit(2)
}

var results = Array<PageResult?>(repeating: nil, count: count)
let lock = NSLock()
var completed = 0
var errorCount = 0
let sem = DispatchSemaphore(value: 6)

DispatchQueue.concurrentPerform(iterations: count) { idx in
    sem.wait()
    defer { sem.signal() }
    autoreleasepool {
        let pageNum = clampedStart + idx
        guard let localDoc = PDFDocument(url: URL(fileURLWithPath: pdfPath)),
              let page = localDoc.page(at: pageNum - 1),
              let cgImage = renderPage(page, scale: scale) else {
            return
        }
        let mediaBox = page.bounds(for: .mediaBox)
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        request.recognitionLanguages = languages
        request.usesLanguageCorrection = true

        let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
        do {
            try handler.perform([request])
        } catch {
            lock.lock()
            errorCount += 1
            lock.unlock()
            fputs("OCR error on page \(pageNum): \(error)\n", stderr)
        }

        var lineItems: [LineItem] = []
        if let observations = request.results {
            for obs in observations {
                if let top = obs.topCandidates(1).first {
                    let bb = obs.boundingBox
                    let topY = 1.0 - (bb.origin.y + bb.size.height)
                    lineItems.append(LineItem(
                        text: top.string,
                        x: Double(bb.origin.x),
                        y: Double(topY),
                        w: Double(bb.size.width),
                        h: Double(bb.size.height),
                        confidence: top.confidence
                    ))
                }
            }
        }
        lineItems.sort { a, b in
            if abs(a.y - b.y) < 0.008 {
                return a.x < b.x
            }
            return a.y < b.y
        }

        let res = PageResult(
            pdfPage: pageNum,
            width: Double(mediaBox.width),
            height: Double(mediaBox.height),
            lines: lineItems
        )

        lock.lock()
        results[idx] = res
        completed += 1
        if completed % 20 == 0 || completed == count {
            fputs("Progress: \(completed)/\(count)\n", stderr)
        }
        lock.unlock()
    }
}

let encoder = JSONEncoder()
var outLines: [String] = []
for r in results {
    if let res = r, let data = try? encoder.encode(res), let str = String(data: data, encoding: .utf8) {
        outLines.append(str)
    }
}

let outputStr = outLines.joined(separator: "\n") + "\n"
do {
    try outputStr.write(toFile: outputPath, atomically: true, encoding: .utf8)
    print("Wrote \(outLines.count) pages to \(outputPath) (errors: \(errorCount))")
} catch {
    fputs("Failed to write output: \(error)\n", stderr)
    exit(1)
}
