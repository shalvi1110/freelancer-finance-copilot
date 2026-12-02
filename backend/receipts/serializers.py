from rest_framework import serializers
from .models import Receipt


class ReceiptSerializer(serializers.ModelSerializer):
    class Meta:
        model = Receipt
        fields = [
            'id', 'file', 'status', 'raw_text',
            'extracted_json', 'error', 'created_at',
        ]
        read_only_fields = [
            'id', 'status', 'raw_text', 'extracted_json',
            'error', 'created_at',
        ]
