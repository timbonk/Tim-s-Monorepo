import base64
import io
import wave
from django.db import models
import uuid
from agents.types.base_types import VoiceProvider, Gender
from agents.utils import enum_to_choices
import requests
from io import BytesIO
from voices.constants import AUDIO_SAMPLES_BUCKET_NAME
from shared.utils.s3_client import S3Client
from shared.utils.vault import get_secret
from logger import Backend
import traceback

DEFAULT_SAMPLE_TEXT = "Hello, I'm an AI assistant. How can I help you today?"

class Voice(models.Model):
    """
    Model for storing voice information including samples.
    This allows users to preview and select voices for their agents.
    """
    PROVIDER_CHOICES = enum_to_choices(VoiceProvider)
    
    GENDER_CHOICES = enum_to_choices(Gender)
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    
    # Voice provider details
    provider = models.CharField(max_length=20, choices=PROVIDER_CHOICES)
    provider_voice_id = models.CharField(max_length=100, unique=True)
    
    # Voice characteristics
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES)
    
    # Voice sample audio URL in S3
    sample_audio_url = models.CharField(max_length=500, blank=True)
    
    # Is this voice available for use?
    is_active = models.BooleanField(default=True)
    
    # Organization that created/owns this voice (null means system voice)
    org_id = models.CharField(max_length=255, null=True, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.name} ({self.provider})"
    
    def save(self, *args, **kwargs):
        # If this is a new voice or the provider_voice_id changed, generate a new sample
        generate_sample = False
        
        if not self.pk:
            # This is a new voice
            generate_sample = True
        else:
            # Check if provider_voice_id changed for existing voice
            try:
                original_voice = Voice.objects.get(pk=self.pk)
                if original_voice.provider_voice_id != self.provider_voice_id:
                    generate_sample = True
            except Voice.DoesNotExist:
                # This shouldn't happen normally, but handle it just in case
                generate_sample = True
        
        if generate_sample:
            try:
                # Generate sample audio
                sample_audio, content_type = self.generate_sample_audio()
                if sample_audio:
                    # Upload to S3
                    s3_url = self.upload_to_s3(sample_audio, content_type)
                    if s3_url:
                        self.sample_audio_url = s3_url
            except Exception as e:
                Backend.error(f"Error generating sample audio: {str(e)}, traceback: {traceback.format_exc()}")
                # Continue saving even if sample generation fails
        
        # Call the original save method
        super().save(*args, **kwargs)
    
    def generate_sample_audio(self):
        """Generate a sample audio file using the configured provider"""
        sample_text = DEFAULT_SAMPLE_TEXT
        
        if self.provider == VoiceProvider.ELEVENLABS:
            return self._generate_elevenlabs_sample(sample_text)
        elif self.provider == VoiceProvider.CARTESIA:
            return self._generate_cartesia_sample(sample_text)
        elif self.provider == VoiceProvider.GEMINI:
            return self._generate_gemini_sample(sample_text)
        elif self.provider == VoiceProvider.ACTUALIZE:
            return self._generate_actualize_sample(sample_text)
        else:
            Backend.warning(f"Sample generation not implemented for provider: {self.provider}")
            return None, None
    
    def _generate_elevenlabs_sample(self, text):
        """Generate a sample using ElevenLabs API"""
        try:
            api_key = get_secret('ELEVENLABS_API_KEY')
            if not api_key:
                Backend.error("ELEVENLABS_API_KEY not found in secrets")
                return None, None
                
            url = f"https://api.elevenlabs.io/v1/text-to-speech/{self.provider_voice_id}"
            
            headers = {
                "Accept": "audio/mpeg",
                "Content-Type": "application/json",
                "xi-api-key": api_key
            }
            
            data = {
                "text": text,
                "model_id": "eleven_flash_v2_5",
                "voice_settings": {
                    "stability": 0.5,
                    "similarity_boost": 0.75
                }
            }
            
            response = requests.post(url, json=data, headers=headers, timeout = 30)
            
            if response.status_code == 200:
                return response.content, "audio/mpeg"
            else:
                Backend.error(f"ElevenLabs API error: {response.status_code} {response.text}")
                return None, None
        except Exception as e:
            Backend.error(f"Error calling ElevenLabs API: {str(e)}, traceback: {traceback.format_exc()}")
            return None, None
    
    def _generate_cartesia_sample(self, text):
        """Generate a sample using Cartesia API"""
        try:
            api_key = get_secret('CARTESIA_API_KEY')
            if not api_key:
                Backend.error("CARTESIA_API_KEY not found in secrets")
                return None, None
                
            url = "https://api.cartesia.ai/tts/bytes"
            
            headers = {
                "Content-Type": "application/json",
                "Cartesia-Version": "2025-04-16",
                "Authorization": f"Bearer {api_key}"
            }
            
            data = {
                "transcript": text,
                "model_id": "sonic-3",
                "voice": {
                    "mode": "id",
                    "id": self.provider_voice_id
                },
                "output_format": {
                    "container": "mp3",
                    "sample_rate": 44100
                }
            }
            
            response = requests.post(url, json=data, headers=headers, timeout = 30)
            
            if response.status_code == 200:
                return response.content, "audio/mpeg"
            else:
                Backend.error(f"Cartesia API error: {response.status_code} {response.text}")
                return None, None
        except Exception as e:
            Backend.error(f"Error calling Cartesia API: {str(e)}, traceback: {traceback.format_exc()}")
            return None, None
    
    def _generate_gemini_sample(self, text):
        """Generate a sample using Gemini TTS API"""
        try:
            api_key = get_secret('GEMINI_API_KEY')
            if not api_key:
                Backend.error("GEMINI_API_KEY not found in secrets")
                return None, None
                
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent"
            
            headers = {
                "x-goog-api-key": api_key,
                "Content-Type": "application/json"
            }
            
            # Use the voice name from provider_voice_id
            voice_name = self.provider_voice_id
            
            data = {
                "contents": [{
                    "parts":[{
                        "text": text
                    }]
                }],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {
                        "prebuiltVoiceConfig": {
                            "voiceName": voice_name
                            }
                        }
                    }
                },
                "model": "gemini-2.5-flash-preview-tts"
            }
            
            response = requests.post(url, json=data, headers=headers, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                
                # Check the structure
                if (result.get('candidates') and 
                    result['candidates'][0].get('content') and 
                    result['candidates'][0]['content'].get('parts')):
                    
                    for part in result['candidates'][0]['content']['parts']:
                        if part.get('inlineData'):
                            mime_type = part['inlineData'].get('mimeType')
                            
                            # Decode base64
                            encoded_audio = part['inlineData']['data']
                            audio_content = base64.b64decode(encoded_audio)
                            
                            # Gemini returns PCM audio
                            # Convert PCM to WAV for playback without ffmpeg
                            if mime_type and mime_type.startswith('audio/L16'):
                                # Wrap raw PCM in a WAV container to avoid ffmpeg dependency
                                wav_buffer = io.BytesIO()
                                with wave.open(wav_buffer, 'wb') as wav_file:
                                    wav_file.setnchannels(1)
                                    wav_file.setsampwidth(2)
                                    wav_file.setframerate(24000)
                                    wav_file.writeframes(audio_content)
                                wav_buffer.seek(0)
                                return wav_buffer.read(), "audio/wav"
                            else:
                                # Assume it's already MP3
                                return audio_content, "audio/mpeg"
                
                Backend.error("No audio content found in Gemini response")
                return None, None
            else:
                Backend.error(f"Gemini API error: {response.status_code} {response.text}")
                return None, None
                
        except Exception as e:
            Backend.error(f"Error calling Gemini API: {str(e)}, traceback: {traceback.format_exc()}")
            return None, None

    def _generate_actualize_sample(self, text):
        """Generate a sample using Actualize/Faseeh TTS API"""
        try:
            # Use a single, canonical secret name for Actualize TTS.
            # With ENV=local, this resolves to AWS secret "local/ACTUALIZE_API_KEY".
            api_key = get_secret("ACTUALIZE_API_KEY")
            if not api_key:
                Backend.error("ACTUALIZE_API_KEY not found in secrets")
                return None, None

            # Default to main Faseeh model; adjust if we later want mini/other variants.
            model_id = "faseeh-mini-v1-preview"

            url = f"https://api.faseeh.ai/api/v1/text-to-speech/{model_id}"

            headers = {
                "x-api-key": api_key,
                "Content-Type": "application/json",
            }

            data = {
                "voice_id": self.provider_voice_id,
                "text": text,
                "stability": 0.9,
                "streaming": False,  # complete WAV response
            }

            response = requests.post(url, json=data, headers=headers, timeout=30)

            if response.status_code == 200:
                # Faseeh returns a complete WAV file for this endpoint
                return response.content, "audio/wav"
            else:
                Backend.error(f"Actualize API error: {response.status_code} {response.text}")
                return None, None
        except Exception as e:
            Backend.error(f"Error calling Actualize API: {str(e)}, traceback: {traceback.format_exc()}")
            return None, None
    
    def upload_to_s3(self, audio_bytes, content_type):
        """Upload the sample audio to S3"""
        file_suffix = ".mp3"
        if content_type == "audio/wav":
            file_suffix = ".wav"
            
        try:
            s3_client = S3Client(bucket_name=AUDIO_SAMPLES_BUCKET_NAME)
            
            # Create a unique file name
            file_name = f"{self.id}_{uuid.uuid4().hex}{file_suffix}"
            
            # Upload the audio file to S3
            return s3_client.upload_file_sync(
                BytesIO(audio_bytes),
                file_name,
                public=False,
                extra_args={'ContentType': content_type}
            )
        except Exception as e:
            Backend.error(f"Error uploading to S3: {str(e)}, traceback: {traceback.format_exc()}")
            return None
        
    class Meta:
        ordering = ['name']
        indexes = [
            models.Index(fields=['provider']),
            models.Index(fields=['gender']),
            models.Index(fields=['is_active']),
        ]
