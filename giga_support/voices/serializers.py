from rest_framework import serializers
from voices.models import Voice
from shared.utils.s3_client import S3Client
from voices.constants import AUDIO_SAMPLES_BUCKET_NAME


class VoiceSerializer(serializers.ModelSerializer):
    sample_audio_presigned_url = serializers.SerializerMethodField()

    class Meta:
        model = Voice
        fields = '__all__'

    def get_sample_audio_presigned_url(self, obj):
        """Generate a presigned URL for the sample audio if it exists."""
        if not obj.sample_audio_url:
            return None

        # Use the fixed audio samples bucket
        s3_client = S3Client(AUDIO_SAMPLES_BUCKET_NAME)
        return s3_client.get_presigned_url_sync(obj.sample_audio_url)