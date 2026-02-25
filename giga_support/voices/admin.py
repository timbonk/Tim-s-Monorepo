from django.contrib import admin
from django.urls import path, reverse
from django.http import HttpResponseRedirect
from django.utils.html import format_html
from shared.utils.s3_client import S3Client
from voices.constants import AUDIO_SAMPLES_BUCKET_NAME
from .models import Voice

@admin.register(Voice)
class VoiceAdmin(admin.ModelAdmin):
    list_display = ('name', 'provider', 'provider_voice_id', 'gender', 'is_active', 'org_id', 'has_sample', 'regenerate_sample_button')
    list_filter = ('provider', 'gender', 'is_active')
    search_fields = ('name', 'provider_voice_id', 'description')
    readonly_fields = ('id', 'created_at', 'updated_at', 'preview_audio')
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'name', 'description', 'is_active')
        }),
        ('Voice Details', {
            'fields': ('provider', 'provider_voice_id', 'gender')
        }),
        ('Sample Audio', {
            'fields': ('sample_audio_url', 'preview_audio')
        }),
        ('Organization', {
            'fields': ('org_id',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                '<uuid:voice_id>/regenerate-sample/',
                self.admin_site.admin_view(self.regenerate_sample_view),
                name='voice-regenerate-sample',
            ),
        ]
        return custom_urls + urls
    
    def regenerate_sample_view(self, request, voice_id):
        voice = Voice.objects.get(id=voice_id)
        try:
            # Generate sample audio
            sample_audio, content_type = voice.generate_sample_audio()
            if sample_audio:
                # Upload to S3
                s3_url = voice.upload_to_s3(sample_audio, content_type)
                if s3_url:
                    voice.sample_audio_url = s3_url
                    voice.save(update_fields=['sample_audio_url'])
                    self.message_user(request, f"Successfully generated sample for {voice.name}")
                else:
                    self.message_user(request, f"Failed to upload sample to S3 for {voice.name}", level='error')
        except Exception as e:
            self.message_user(request, f"Error generating sample: {str(e)}", level='error')
        
        return HttpResponseRedirect(reverse('admin:voices_voice_change', args=[voice.id]))
    
    def has_sample(self, obj):
        return bool(obj.sample_audio_url)
    has_sample.boolean = True
    has_sample.short_description = 'Has Sample'
    
    def regenerate_sample_button(self, obj):
        if obj.id:
            return format_html(
                '<a class="button" href="{}">{}</a>',
                reverse('admin:voice-regenerate-sample', args=[obj.id]),
                'Regenerate Sample'
            )
        return ""
    regenerate_sample_button.short_description = 'Actions'
    
    def preview_audio(self, obj):
        if obj.sample_audio_url:
            # Use shared S3Client for presigned URLs
            url_lc = obj.sample_audio_url.lower()
            if url_lc.endswith('.wav'):
                mime = 'audio/wav'
            elif url_lc.endswith('.ogg'):
                mime = 'audio/ogg'
            else:
                mime = 'audio/mpeg'
            s3_client = S3Client(AUDIO_SAMPLES_BUCKET_NAME)
            url = s3_client.get_presigned_url_sync(obj.sample_audio_url) or obj.sample_audio_url
            return format_html(
                '<audio controls><source src="{}" type="{}"></audio>',
                url,
                mime
            )
        return "No sample available"
    preview_audio.short_description = 'Preview'
