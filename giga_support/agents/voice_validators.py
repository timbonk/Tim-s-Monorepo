from logger import Backend
import requests
from shared.utils.vault import get_secret
import traceback
from rest_framework import serializers

class VoiceValidators:
    def validate_elevenlabs_voice_id(voice_id: str) -> bool:
        """
        Validates if an Eleven Labs voice ID exists in the user's library.
        If not, attempts to add it.
        """
        api_key = get_secret("ELEVEN_API_KEY")
        headers = {
            "xi-api-key": api_key,
            "Content-Type": "application/json"
        }

        # First check if voice exists in library
        check_url = f"https://api.elevenlabs.io/v1/voices/{voice_id}"        
        response = requests.get(check_url, headers=headers)

        if response.status_code == 200:
            Backend.info(f"Successfully validated voice ID {voice_id}")
            return True

        error_msg = f"Invalid Elevenlabs voice ID: {voice_id}"
        Backend.error(f"{error_msg}, text: {response.text}, traceback: {traceback.format_exc()}")
        raise serializers.ValidationError([error_msg])

    def validate_cartesia_voice_id(voice_id: str) -> bool:
        """
        Validates if a Cartesia voice ID exists.
        """
        api_key = get_secret("CARTESIA_API_KEY")
        headers = {
            "Cartesia-Version": "2024-06-10",
            "X-API-Key": f"{api_key}"
        }

        # Check if voice exists
        check_url = f"https://api.cartesia.ai/voices/{voice_id}"
        
        response = requests.get(check_url, headers=headers)

        if response.status_code == 200:
            Backend.info(f"Successfully validated Cartesia voice ID {voice_id}")
            return True

        error_msg = f"Invalid Cartesia voice ID: {voice_id}"
        Backend.error(f"{error_msg}, {response.text}, traceback: {traceback.format_exc()}")
        raise serializers.ValidationError([error_msg]) 