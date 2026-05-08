import threading
import queue
import time
import pyaudio
import numpy as np
from gtts import gTTS
import tempfile
import os
from pydub import AudioSegment
from pydub.playback import play
import speech_recognition as sr

class InterruptibleSpeaker:
    def __init__(self, volume_threshold=1000, silence_duration=0.3):
        """
        Initialize the interruptible speaker system.
        
        Args:
            volume_threshold: Audio level above which speech is detected
            silence_duration: How long to wait before considering interruption over
        """
        self.volume_threshold = volume_threshold
        self.silence_duration = silence_duration
        self.is_speaking = False
        self.should_stop = False
        self.audio_queue = queue.Queue()
        self.interrupt_flag = threading.Event()
        
        # Audio setup for microphone monitoring
        self.p = pyaudio.PyAudio()
        self.CHUNK = 1024
        self.FORMAT = pyaudio.paInt16
        self.CHANNELS = 1
        self.RATE = 16000
        
    def get_audio_level(self, data):
        """Calculate the RMS (volume level) of audio data."""
        audio_data = np.frombuffer(data, dtype=np.int16)
        rms = np.sqrt(np.mean(audio_data**2))
        return rms
    
    def monitor_microphone(self):
        """Continuously monitor microphone for user interruptions."""
        stream = self.p.open(
            format=self.FORMAT,
            channels=self.CHANNELS,
            rate=self.RATE,
            input=True,
            frames_per_buffer=self.CHUNK
        )
        
        print("🎤 Microphone monitoring active...")
        
        while not self.should_stop:
            try:
                data = stream.read(self.CHUNK, exception_on_overflow=False)
                audio_level = self.get_audio_level(data)
                
                # If user is speaking and AI is also speaking, trigger interrupt
                if audio_level > self.volume_threshold and self.is_speaking:
                    print(f"\n⚠️ INTERRUPT DETECTED! (Level: {audio_level:.0f})")
                    self.interrupt_flag.set()
                    time.sleep(self.silence_duration)  # Wait for user to finish
                    
            except Exception as e:
                print(f"Microphone error: {e}")
                break
        
        stream.stop_stream()
        stream.close()
    
    def text_to_speech_segments(self, text, segment_length=50):
        """
        Convert text to speech in smaller segments for interruptibility.
        
        Args:
            text: Text to convert to speech
            segment_length: Characters per segment (smaller = more responsive)
        """
        words = text.split()
        segments = []
        current_segment = []
        current_length = 0
        
        for word in words:
            current_segment.append(word)
            current_length += len(word) + 1
            
            if current_length >= segment_length:
                segments.append(' '.join(current_segment))
                current_segment = []
                current_length = 0
        
        if current_segment:
            segments.append(' '.join(current_segment))
        
        return segments
    
    def speak_with_interruption(self, text):
        """
        Speak text continuously but allow interruption.
        
        Args:
            text: The text to speak
        """
        segments = self.text_to_speech_segments(text)
        
        for i, segment in enumerate(segments):
            # Check if interrupted
            if self.interrupt_flag.is_set():
                print("🛑 Speech interrupted! Pausing...")
                self.is_speaking = False
                
                # Wait until user finishes speaking
                while self.interrupt_flag.is_set():
                    time.sleep(0.1)
                
                print("▶️ Resuming speech...")
                self.is_speaking = True
            
            # Generate and play audio segment
            try:
                self.is_speaking = True
                print(f"🔊 Speaking: {segment}")
                
                # Create temporary file for audio
                with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as fp:
                    temp_file = fp.name
                
                # Generate speech
                tts = gTTS(text=segment, lang='en', slow=False)
                tts.save(temp_file)
                
                # Play audio
                audio = AudioSegment.from_mp3(temp_file)
                play(audio)
                
                # Cleanup
                os.unlink(temp_file)
                
            except Exception as e:
                print(f"Speech error: {e}")
            
            # Small pause between segments
            time.sleep(0.1)
        
        self.is_speaking = False
        print("✅ Finished speaking")
    
    def continuous_conversation(self, messages):
        """
        Speak multiple messages continuously with interruption support.
        
        Args:
            messages: List of text messages to speak
        """
        # Start microphone monitoring in background
        mic_thread = threading.Thread(target=self.monitor_microphone, daemon=True)
        mic_thread.start()
        
        print("\n" + "="*60)
        print("🎙️ INTERRUPTIBLE CONTINUOUS SPEECH SYSTEM")
        print("="*60)
        print("💡 The AI will speak continuously.")
        print("💡 Start talking anytime to interrupt!")
        print("💡 Press Ctrl+C to stop.\n")
        
        try:
            for i, message in enumerate(messages):
                print(f"\n📝 Message {i+1}/{len(messages)}")
                self.speak_with_interruption(message)
                
                # Clear interrupt flag for next message
                self.interrupt_flag.clear()
                
                # Brief pause between messages
                time.sleep(0.5)
                
        except KeyboardInterrupt:
            print("\n\n⏹️ Stopped by user")
        finally:
            self.should_stop = True
            self.is_speaking = False
    
    def cleanup(self):
        """Clean up audio resources."""
        self.p.terminate()


# Example usage
if __name__ == "__main__":
    # Sample continuous conversation
    conversation = [
        "Hello! Welcome to the interruptible speech system. I'm going to talk continuously, but you can interrupt me anytime by simply speaking.",
        "This system monitors your microphone in real-time. When it detects that you're speaking, it will pause immediately.",
        "Once you finish speaking, I'll automatically resume from where I left off. This creates a natural conversation flow.",
        "You can test this by speaking at any moment. Go ahead, try interrupting me right now!",
        "This is useful for voice assistants, automated customer service, or any application where natural conversation is important.",
        "The system is designed to be responsive and respectful of your input. Your voice matters and will always be heard."
    ]
    
    # Create speaker with custom settings
    speaker = InterruptibleSpeaker(
        volume_threshold=1000,  # Adjust based on your microphone sensitivity
        silence_duration=0.3     # How long to wait after detecting speech
    )
    
    try:
        # Start continuous conversation
        speaker.continuous_conversation(conversation)
    finally:
        speaker.cleanup()
        print("\n👋 Goodbye!")