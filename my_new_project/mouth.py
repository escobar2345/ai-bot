import time
import os
from elevenlabs import ElevenLabs, VoiceSettings
import pygame
import tempfile
import threading
from pynput import keyboard
import pyaudio
import webrtcvad
from collections import deque
from dotenv import load_dotenv

load_dotenv()

# Initialize ElevenLabs 
# Get your API key from: https://elevenlabs.io/
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")
client = ElevenLabs(api_key=ELEVENLABS_API_KEY)

# Voice settings - you can customize these
VOICE_ID = "pAJYohBhBNuIt4B4AzY9"  # Adam - deep male voice
# Other popular voices:
# "21m00Tcm4TlvDq8ikWAM" - Rachel (female)
# "EXAVITQu4vr4xnSDxMaL" - Sarah (female)
# "onwK4e9ZLuTAKqWW03F9" - Daniel (male)

print(f"Using ElevenLabs TTS with voice: {VOICE_ID}")

# Initialize pygame for audio playback
pygame.mixer.init()

# Global flags to control speech
stop_speaking = False
user_is_speaking = False

# VAD Configuration
RATE = 16000  # WebRTC VAD works with 8000, 16000, 32000, or 48000 Hz
FRAME_DURATION = 20  # Frame duration in ms (10, 20, or 30)
CHUNK = int(RATE * FRAME_DURATION / 1000)  # Number of samples per frame

# Initialize VAD
vad = webrtcvad.Vad()
vad.set_mode(3)  # LEAST aggressive (most tolerant of noise)

# Initialize PyAudio
audio = pyaudio.PyAudio()

# Voice detection buffer - requires sustained speech to trigger
SPEECH_FRAMES_THRESHOLD = 18
speech_frame_buffer = deque(maxlen=SPEECH_FRAMES_THRESHOLD)

def on_press(key):
    """Callback for keyboard events - stops speech when ESC is pressed"""
    global stop_speaking
    try:
        if key == keyboard.Key.esc:
            stop_speaking = True
            pygame.mixer.music.stop()
            print("\n[Speech stopped by user via ESC]")
    except AttributeError:
        pass

# Start keyboard listener in a separate thread
listener = keyboard.Listener(on_press=on_press)
listener.start()

def microphone_vad_monitor():
    """
    Continuously monitor microphone for user speech using Voice Activity Detection.
    Runs in a separate thread.
    """
    global user_is_speaking, stop_speaking
    
    try:
        # Open microphone stream
        stream = audio.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=RATE,
            input=True,
            frames_per_buffer=CHUNK
        )
        
        print("[VAD Monitor] Started - Listening for user speech (75% REDUCED sensitivity)...")
        
        while True:
            # Read audio chunk from microphone
            try:
                audio_frame = stream.read(CHUNK, exception_on_overflow=False)
                
                # Check if user is speaking using VAD
                is_speech = vad.is_speech(audio_frame, RATE)
                
                # Add to buffer
                speech_frame_buffer.append(is_speech)
                
                # Check if majority of recent frames contain speech
                speech_count = sum(speech_frame_buffer)
                
                if speech_count >= SPEECH_FRAMES_THRESHOLD * 0.93:
                    if not user_is_speaking:
                        user_is_speaking = True
                        stop_speaking = True
                        pygame.mixer.music.stop()
                        print("\n[VAD] User speech detected! Stopping TTS...")
                else:
                    if user_is_speaking:
                        user_is_speaking = False
                        print("[VAD] User stopped speaking.")
                        
            except Exception as e:
                # Handle buffer overflow gracefully
                if "Input overflowed" not in str(e):
                    print(f"[VAD Error] {e}")
                continue
                
            # Small sleep to prevent CPU overuse
            time.sleep(0.01)
            
    except Exception as e:
        print(f"[VAD Monitor Error] {e}")
    finally:
        if 'stream' in locals():
            stream.stop_stream()
            stream.close()

def speak_text(text):
    """Speak the given text using ElevenLabs TTS"""
    global stop_speaking, user_is_speaking
    
    if text.strip():  # Only speak if text is not empty
        print(f"\nSpeaking: {text}")
        print("Press ESC to stop | Speak to interrupt")
        
        # Reset stop flags
        stop_speaking = False
        user_is_speaking = False
        
        # Create a temporary file for the audio
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as temp_audio:
            temp_path = temp_audio.name
        
        try:
            # Generate speech using ElevenLabs
            audio_generator = client.text_to_speech.convert(
                text=text,
                voice_id=VOICE_ID,
                model_id="eleven_flash_v2",
                voice_settings=VoiceSettings(
                    stability=0.5,
                    similarity_boost=0.75,
                    style=0.0,
                    use_speaker_boost=True
                )
            )
            
            # Save audio to file
            with open(temp_path, 'wb') as f:
                for chunk in audio_generator:
                    f.write(chunk)
            
            # Play the audio
            pygame.mixer.music.load(temp_path)
            pygame.mixer.music.play()
            
            # Wait until playback is finished or user stops it
            while pygame.mixer.music.get_busy() and not stop_speaking:
                time.sleep(0.1)
            
            # If stopped by user or speech detection
            if stop_speaking or user_is_speaking:
                pygame.mixer.music.stop()
                if user_is_speaking:
                    print("[Interrupted by user speech]")
                
        except Exception as e:
            print(f"Error generating speech: {e}")
            print("Make sure your ELEVENLABS_API_KEY is set correctly")
        finally:
            # Clean up temp file
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except:
                    pass  # File might be in use, ignore

def monitor_file(filepath, interval=1):
    """
    Monitor a text file and speak any new content added to it
    
    Args:
        filepath: Path to the text file to monitor
        interval: How often to check for changes (seconds)
    """
    print(f"\nMonitoring file: {filepath}")
    print("Add text to the file and it will be spoken automatically.")
    print("Press Ctrl+C to stop.\n")
    
    # Track the last position in the file
    last_position = 0
    
    # Create file if it doesn't exist
    if not os.path.exists(filepath):
        open(filepath, 'w').close()
        print(f"Created new file: {filepath}\n")
    
    try:
        while True:
            if os.path.exists(filepath):
                with open(filepath, 'r', encoding='utf-8') as f:
                    # Move to last read position
                    f.seek(last_position)
                    
                    # Read new content
                    new_text = f.read()
                    
                    # Update position
                    last_position = f.tell()
                    
                    # Speak if there's new text
                    if new_text:
                        speak_text(new_text)
            
            time.sleep(interval)
            
    except KeyboardInterrupt:
        print("\n\nStopped monitoring.")

def clipboard_monitor(interval=1):
    """
    Monitor clipboard and speak any new text copied
    Requires: pip install pyperclip
    """
    try:
        import pyperclip
    except ImportError:
        print("Error: pyperclip not installed. Run: pip install pyperclip")
        return
    
    print("\nMonitoring clipboard...")
    print("Copy any text and it will be spoken automatically.")
    print("Press Ctrl+C to stop.\n")
    
    last_text = ""
    
    try:
        while True:
            current_text = pyperclip.paste()
            
            # If clipboard has new text, speak it
            if current_text != last_text and current_text.strip():
                speak_text(current_text)
                last_text = current_text
            
            time.sleep(interval)
            
    except KeyboardInterrupt:
        print("\n\nStopped monitoring.")

def direct_input_mode():
    """
    Continuously accept text input and speak it immediately
    Each line of input is spoken as soon as you press Enter
    """
    print("\nDirect Input Mode - Type text and press Enter to speak")
    print("Type 'quit' to exit\n")
    
    try:
        while True:
            text = input("> ")
            
            if text.lower() == 'quit':
                break
            
            speak_text(text)
            
    except KeyboardInterrupt:
        print("\n\nExiting...")

def save_to_file_mode():
    """Save spoken text to an audio file"""
    text = input("\nEnter text to convert: ")
    filename = input("Enter output filename (e.g., output.mp3): ")
    
    print(f"Generating audio file...")
    
    try:
        audio_generator = client.text_to_speech.convert(
            text=text,
            voice_id=VOICE_ID,
            model_id="eleven_monolingual_v1",
            voice_settings=VoiceSettings(
                stability=0.5,
                similarity_boost=0.75,
                style=0.0,
                use_speaker_boost=True
            )
        )
        
        with open(filename, 'wb') as f:
            for chunk in audio_generator:
                f.write(chunk)
        
        print(f"Audio saved to: {filename}")
    except Exception as e:
        print(f"Error: {e}")

def main():
    global audio
    
    print("\n" + "="*60)
    print("   ElevenLabs TTS with Voice Activity Detection (VAD)")
    print("="*60)
    print("\n⚠️  FEATURES:")
    print("  • Press ESC to stop speaking instantly")
    print("  • Speak into your microphone to interrupt TTS automatically")
    print("  • VAD monitors your voice in real-time (75% REDUCED sensitivity)")
    print("="*60 + "\n")
    
    # Check API key
    if not ELEVENLABS_API_KEY or ELEVENLABS_API_KEY == "your-api-key-here":
        print("⚠️  WARNING: Please set your ELEVENLABS_API_KEY")
        print("   Get it from: https://elevenlabs.io/")
        print("   Set it as an environment variable or edit the script\n")
    
    # Start VAD monitoring thread
    vad_thread = threading.Thread(target=microphone_vad_monitor, daemon=True)
    vad_thread.start()
    
    print("Choose a mode:")
    print("1. Monitor a text file (speaks new text added to file)")
    print("2. Monitor clipboard (speaks any text you copy)")
    print("3. Direct input (type and it speaks immediately)")
    print("4. Save speech to audio file")
    print("5. Quick speak (speak text once and exit)")
    
    choice = input("\nEnter choice (1-5): ")
    
    try:
        if choice == "1":
            filepath = input("Enter file path to monitor (default: speech.txt): ").strip()
            if not filepath:
                filepath = "speech.txt"
            monitor_file(filepath)
            
        elif choice == "2":
            clipboard_monitor()
            
        elif choice == "3":
            direct_input_mode()
            
        elif choice == "4":
            save_to_file_mode()
            
        elif choice == "5":
            text = input("Enter text to speak: ")
            speak_text(text)
            # Wait a bit for speech to finish
            time.sleep(2)
            
        else:
            print("Invalid choice!")
    
    finally:
        # Cleanup
        audio.terminate()
        listener.stop()

if __name__ == "__main__":
    main()