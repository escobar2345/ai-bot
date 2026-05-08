import os
import asyncio
from deepgram import DeepgramClient
import pyaudio
import threading
import wave
import tempfile
from dotenv import load_dotenv
from chatmodel import TradingAssistant
import mouth

load_dotenv()

# Configuration
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")

# Audio settings
CHUNK = 1024
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 16000
RECORD_SECONDS = 30  # Maximum recording time per turn
SILENCE_THRESHOLD = 700  # Increased from 500 (70% less sensitive - only detects voice)
SILENCE_DURATION = 1.0  # Seconds of silence before stopping

class VoiceChatAI:
    def __init__(self):
        self.deepgram = DeepgramClient(api_key=DEEPGRAM_API_KEY)
        # Initialize the Trading Assistant
        self.assistant = TradingAssistant(
            openrouter_api_key=GEMINI_API_KEY,
            bybit_api_key=os.getenv("BYBIT_API_KEY"),
            bybit_api_secret=os.getenv("BYBIT_API_SECRET"),
            mt5_account=int(os.getenv("MT5_ACCOUNT")) if os.getenv("MT5_ACCOUNT") else None,
            mt5_password=os.getenv("MT5_PASSWORD"),
            mt5_server=os.getenv("MT5_SERVER")
        )
        self.user_id = "voice_user"
        
    async def start_chat(self):
        """Start the voice chat session"""
        print("\n🎙️  Voice Chat with Trading Assistant")
        print("=" * 50)
        print("Instructions:")
        print("1. App will continuously listen for your voice")
        print("2. Speak your message - recording stops when you stop talking")
        print("3. AI response will be displayed and spoken")
        print("4. Press Ctrl+C to exit")
        print("=" * 50 + "\n")
        
        print("🔄 Connecting to Trading Assistant...")
        await self.assistant.start()
        print("✅ Trading Assistant connected.\n")
        
        # Start mouth VAD for interruption handling
        print("👂 Starting interruption monitor...")
        vad_thread = threading.Thread(target=mouth.microphone_vad_monitor, daemon=True)
        vad_thread.start()

        try:
            while True:
                # Automatically start recording
                print("🎧 Listening... Start speaking!")
                
                # Record audio
                audio_file = await self.record_audio()
                
                if not audio_file:
                    print("Recording failed. Please try again.\n")
                    continue
                
                # Transcribe audio
                user_text = await self.transcribe_audio(audio_file)
                
                # Clean up audio file
                if os.path.exists(audio_file):
                    os.remove(audio_file)
                
                if not user_text or user_text.strip() == "":
                    print("No speech detected. Please try again.\n")
                    continue
                
                print(f"\n🗣️  You said: {user_text}")
                
                # Check for exit commands
                if user_text.lower() in ["exit", "quit", "goodbye", "bye"]:
                    print("\n👋 Goodbye! Ending chat session.")
                    break
                
                # Get AI response
                ai_response = await self.get_ai_response(user_text)
                print(f"\n🤖 AI: {ai_response}\n")
                
                # Speak the response
                await self.speak_response(ai_response)
                
                print("\n" + "=" * 50 + "\n")
                
        except KeyboardInterrupt:
            print("\n\n👋 Chat session ended.")
        finally:
            await self.assistant.stop()
    
    async def record_audio(self):
        """Record audio from microphone with voice activity detection"""
        audio = pyaudio.PyAudio()
        
        try:
            # Find the default input device
            default_device = audio.get_default_input_device_info()
            print(f"\n🎤 Using microphone: {default_device['name']}")
            
            stream = audio.open(
                format=FORMAT,
                channels=CHANNELS,
                rate=RATE,
                input=True,
                input_device_index=default_device['index'],
                frames_per_buffer=CHUNK
            )
            
            frames = []
            silent_chunks = 0
            silence_limit = int(SILENCE_DURATION * RATE / CHUNK)
            has_spoken = False
            
            # First, wait for speech to start
            while True:
                try:
                    data = stream.read(CHUNK, exception_on_overflow=False)
                except Exception as e:
                    print(f"Error reading audio stream: {e}")
                    break
                
                # Calculate audio amplitude
                import struct
                try:
                    amplitude = max(struct.unpack('<' + ('h' * (len(data) // 2)), data))
                except:
                    continue
                
                # Detect if speech started
                if amplitude > SILENCE_THRESHOLD:
                    print("🗣️ Speech detected! Recording...")
                    frames.append(data)
                    has_spoken = True
                    break
            
            # Now record until silence is detected
            max_chunks = int(RATE / CHUNK * RECORD_SECONDS)
            
            for i in range(max_chunks):
                try:
                    data = stream.read(CHUNK, exception_on_overflow=False)
                except Exception as e:
                    print(f"Error reading audio: {e}")
                    break
                    
                frames.append(data)
                
                # Calculate audio amplitude
                import struct
                try:
                    amplitude = max(struct.unpack('<' + ('h' * (len(data) // 2)), data))
                except:
                    amplitude = 0
                
                # Detect if currently speaking or silent
                if amplitude > SILENCE_THRESHOLD:
                    silent_chunks = 0
                else:
                    silent_chunks += 1
                
                # Stop if silence detected after speaking
                if silent_chunks > silence_limit:
                    print("✅ Silence detected, stopping recording...")
                    break
            
            print("✅ Recording finished!")
            
            stream.stop_stream()
            stream.close()
            
            # Save to temporary file
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
            temp_filename = temp_file.name
            temp_file.close()
            
            wf = wave.open(temp_filename, 'wb')
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(audio.get_sample_size(FORMAT))
            wf.setframerate(RATE)
            wf.writeframes(b''.join(frames))
            wf.close()
            
            return temp_filename
            
        except Exception as e:
            print(f"Error recording audio: {e}")
            return None
        finally:
            audio.terminate()
    
    async def transcribe_audio(self, audio_file):
        """Transcribe audio file using Deepgram"""
        try:
            with open(audio_file, 'rb') as audio:
                buffer_data = audio.read()
            
            # Use the new API format
            response = self.deepgram.listen.v1.media.transcribe_file(
                request=buffer_data,
                model="nova-3",
                smart_format=True,
                language="en-US"
            )
            
            # Extract transcript from response
            transcript = response.results.channels[0].alternatives[0].transcript
            return transcript
            
        except Exception as e:
            print(f"Error during transcription: {e}")
            return ""
    
    async def get_ai_response(self, user_text):
        """Get response from Trading Assistant"""
        try:
            # Pass the voice input to the trading assistant
            response_data = await self.assistant.chat(
                user_id=self.user_id,
                message=user_text
            )
            
            ai_response = response_data.get("response", "I didn't get a response.")
            
            # Check if an alert was created and notify the user
            if 'alert_created' in response_data:
                print(f"\n🔔 Alert Created: {response_data['alert_created']['message']}")
            
            return ai_response
            
        except Exception as e:
            return f"Sorry, I encountered an error: {e}"
    
    async def speak_response(self, text):
        """Convert text to speech using mouth.py"""
        try:
            # Run the blocking speak_text function in a separate thread to avoid freezing the chat loop
            await asyncio.to_thread(mouth.speak_text, text)
                
        except Exception as e:
            print(f"Could not generate/play audio: {e}")
            print(f"AI Response (text only): {text}")


async def main():
    # Check for API keys
    if not DEEPGRAM_API_KEY:
        print("❌ Error: DEEPGRAM_API_KEY environment variable not set")
        print("\nOn Windows PowerShell, set it with:")
        print('$env:DEEPGRAM_API_KEY="your_key_here"')
        print("\nOr permanently:")
        print('setx DEEPGRAM_API_KEY "your_key_here"')
        return
    
    if not GEMINI_API_KEY:
        print("❌ Error: OPENROUTER_API_KEY environment variable not set")
        print("\nOn Windows PowerShell, set it with:")
        print('$env:OPENROUTER_API_KEY="your_key_here"')
        print("\nOr permanently:")
        print('setx OPENROUTER_API_KEY "your_key_here"')
        return
    
    # Start the voice chat
    chat = VoiceChatAI()
    await chat.start_chat()


if __name__ == "__main__":
    asyncio.run(main())
