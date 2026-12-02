from rest_framework import serializers
from .models import Invoice, InvoiceItem
from clients.models import Client
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError



class InvoiceItemSerializer(serializers.ModelSerializer):
    
    class Meta:
        model = InvoiceItem
        fields = ['id', 'description', 'quantity', 'unit_price']
        read_only_fields = ['id']

class InvoiceSerializer(serializers.ModelSerializer):
    items = InvoiceItemSerializer(many=True)
    total_amount = serializers.FloatField(read_only=True)
    total_paid = serializers.FloatField(read_only=True)
    balance_due = serializers.FloatField(read_only=True)

    class Meta:
     model = Invoice
     fields = '__all__'
     read_only_fields = [
         'user', 'risk_score', 'risk_label', 'predicted_pay_date',
         'total_amount', 'total_paid', 'balance_due',
     ]

    def validate_client(self, client):
     request = self.context.get('request')

     if client.user != request.user:
        raise serializers.ValidationError(
            "You cannot create an invoice for another user's client."
        )

     return client
  
  
    def create(self, validated_data):
        items_data = validated_data.pop('items')

        invoice = Invoice.objects.create(**validated_data)

        for item in items_data:
            InvoiceItem.objects.create(invoice=invoice, **item)

        return invoice

    def update(self, instance, validated_data):
        items_data = validated_data.pop('items', None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()

        if items_data is not None:
            instance.items.all().delete()
            for item in items_data:
                InvoiceItem.objects.create(invoice=instance, **item)

        return instance