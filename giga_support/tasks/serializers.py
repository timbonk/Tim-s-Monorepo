from rest_framework import serializers
from tasks.models import Task

class TaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = '__all__'

    created_at = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()

    def get_created_at(self, obj: Task):
        return int(obj.created_at.timestamp() * 1000)

    def get_updated_at(self, obj: Task):
        return int(obj.updated_at.timestamp() * 1000)