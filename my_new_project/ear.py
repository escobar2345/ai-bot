import speech_recognition as sr
import time
from difflib import SequenceMatcher
import winsound  # Windows built-in


class MicrophoneController:
    def __init__(self, wake_word="quossi", silence_timeout=3, similarity_threshold=0.7):
        self.wake_word = wake_word.lower()
        self.silence_timeout = silence_timeout
        self.similarity_threshold = similarity_threshold

        self.is_active = False
        self.last_speech_time = None
        self.running = True

        self.recognizer = sr.Recognizer()
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.pause_threshold = 0.5

        self.microphone = sr.Microphone()

        print("🎧 Calibrating microphone...")
        with self.microphone as source:
            self.recognizer.adjust_for_ambient_noise(source, duration=1)
        print("✅ Ready\n")

    def play_activation_sound(self):
        """Play notification sound when mic activates"""
        winsound.Beep(1200, 120)  # frequency, duration (ms)

    def similarity(self, a, b):
        return SequenceMatcher(None, a, b).ratio()

    def wake_word_detected(self, text):
        for word in text.split():
            if self.similarity(word, self.wake_word) >= self.similarity_threshold:
                print(f"🧠 Wake match: {word}")
                return True
        return False

    def listen_forever(self):
        print(f"👂 Always listening for wake word similar to '{self.wake_word}'\n")

        with self.microphone as source:
            while self.running:
                try:
                    audio = self.recognizer.listen(
                        source,
                        timeout=0.6,
                        phrase_time_limit=2
                    )

                    try:
                        text = self.recognizer.recognize_google(audio).lower()
                        print(f"Heard: {text}")

                        # Wake word detected
                        if not self.is_active and self.wake_word_detected(text):
                            self.is_active = True
                            self.last_speech_time = time.time()
                            self.play_activation_sound()
                            print("🎤 MICROPHONE ACTIVE")

                        # Speech while active
                        elif self.is_active:
                            self.last_speech_time = time.time()

                    except sr.UnknownValueError:
                        pass

                except sr.WaitTimeoutError:
                    pass

                # Silence timeout (instant re-arm)
                if self.is_active and self.last_speech_time:
                    if time.time() - self.last_speech_time >= self.silence_timeout:
                        self.is_active = False
                        self.last_speech_time = None
                        print("🔇 MICROPHONE INACTIVE → Re-armed\n")

    def start(self):
        try:
            self.listen_forever()
        except KeyboardInterrupt:
            print("\n🛑 Stopped")
            self.running = False


if __name__ == "__main__":
    controller = MicrophoneController(
        wake_word="quossi",
        silence_timeout=3,
        similarity_threshold=0.7
    )

    print("=" * 50)
    print(" REAL-TIME WAKE WORD CONTROLLER ")
    print("=" * 50)
    print("🔔 Beep on activation | Fast | Always listening")
    print("Press Ctrl+C to exit")
    print("=" * 50)

    controller.start()