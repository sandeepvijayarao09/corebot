// corebot-listen: hears one thing you say, using Apple's speech recognition
// (the same service as Dictation), then exits.
//
// Prints one JSON object per line:
//   {"partial": "what it has heard so far"}
//   {"final": "the whole sentence"}   after you pause, then it exits
//   {"error": "why it can't listen"}  then it exits with status 1
import AVFoundation
import Foundation
import Speech

let pauseSeconds = 1.2

func emit(_ message: [String: String]) {
    guard let data = try? JSONSerialization.data(withJSONObject: message) else { return }
    FileHandle.standardOutput.write(data + Data("\n".utf8))
}

func fail(_ reason: String) -> Never {
    emit(["error": reason])
    exit(1)
}

final class Listener {
    let engine = AVAudioEngine()
    let request = SFSpeechAudioBufferRecognitionRequest()
    var task: SFSpeechRecognitionTask?
    var heard = ""
    var pause: Timer?
    var done = false

    func start() {
        guard let recognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-US")),
              recognizer.isAvailable
        else { fail("Speech recognition isn't available right now.") }
        request.shouldReportPartialResults = true
        let input = engine.inputNode
        input.installTap(onBus: 0, bufferSize: 1024, format: input.outputFormat(forBus: 0)) {
            [request] buffer, _ in request.append(buffer)
        }
        engine.prepare()
        do { try engine.start() } catch {
            fail("Couldn't use the microphone: \(error.localizedDescription)")
        }
        task = recognizer.recognitionTask(with: request) { result, error in
            DispatchQueue.main.async { self.handle(result, error) }
        }
    }

    func handle(_ result: SFSpeechRecognitionResult?, _ error: Error?) {
        if done { return }
        if let result {
            heard = result.bestTranscription.formattedString
            emit(["partial": heard])
            if result.isFinal { return finish() }
            // A pause in speech ends the sentence.
            pause?.invalidate()
            pause = Timer.scheduledTimer(withTimeInterval: pauseSeconds, repeats: false) { _ in
                self.finish()
            }
        } else if error != nil {
            // Usually a long silence; an empty result means "listen again".
            finish()
        }
    }

    func finish() {
        done = true
        emit(["final": heard])
        exit(0)
    }
}

let listener = Listener()

AVCaptureDevice.requestAccess(for: .audio) { micAllowed in
    guard micAllowed else {
        fail("Microphone access is off. Turn it on in System Settings → Privacy & Security → Microphone.")
    }
    SFSpeechRecognizer.requestAuthorization { status in
        guard status == .authorized else {
            fail("Speech recognition is off. Turn it on in System Settings → Privacy & Security → Speech Recognition.")
        }
        DispatchQueue.main.async { listener.start() }
    }
}

RunLoop.main.run()
