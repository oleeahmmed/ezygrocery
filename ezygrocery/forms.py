"""
Custom Forms for EzyGrocery
"""
from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth import get_user_model
import re


User = get_user_model()


class CustomerProfileForm(forms.ModelForm):
    """Customer Profile Edit Form"""
    
    class Meta:
        from .models import Customer, Moholla, Shop
        model = Customer
        fields = [
            'phone', 'alt_phone', 'gender', 'date_of_birth', 'avatar', 'bio',
            'default_moholla', 'default_shop', 'address', 'address_label',
            'city', 'postal_code', 'latitude', 'longitude',
            'preferred_payment', 'notification_enabled', 'sms_enabled', 'email_enabled'
        ]
        widgets = {
            'phone': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition',
                'placeholder': '01XXXXXXXXX'
            }),
            'alt_phone': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition',
                'placeholder': '01XXXXXXXXX (ঐচ্ছিক)'
            }),
            'gender': forms.Select(attrs={
                'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition'
            }),
            'date_of_birth': forms.DateInput(attrs={
                'type': 'date',
                'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition'
            }),
            'avatar': forms.FileInput(attrs={
                'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition',
                'accept': 'image/*'
            }),
            'bio': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition',
                'rows': 3,
                'placeholder': 'আপনার সম্পর্কে কিছু লিখুন...'
            }),
            'default_moholla': forms.Select(attrs={
                'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition'
            }),
            'default_shop': forms.Select(attrs={
                'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition'
            }),
            'address': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition',
                'rows': 3,
                'placeholder': 'আপনার সম্পূর্ণ ঠিকানা লিখুন...'
            }),
            'address_label': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition',
                'placeholder': 'যেমন: বাসা, অফিস'
            }),
            'city': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition',
                'placeholder': 'শহর'
            }),
            'postal_code': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition',
                'placeholder': 'পোস্টাল কোড'
            }),
            'latitude': forms.NumberInput(attrs={
                'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition',
                'placeholder': 'অক্ষাংশ',
                'step': '0.0000001'
            }),
            'longitude': forms.NumberInput(attrs={
                'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition',
                'placeholder': 'দ্রাঘিমাংশ',
                'step': '0.0000001'
            }),
            'preferred_payment': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition',
                'placeholder': 'যেমন: COD, bKash, Nagad'
            }),
            'notification_enabled': forms.CheckboxInput(attrs={
                'class': 'w-4 h-4 text-primary-600 bg-gray-100 border-gray-300 rounded focus:ring-primary-500'
            }),
            'sms_enabled': forms.CheckboxInput(attrs={
                'class': 'w-4 h-4 text-primary-600 bg-gray-100 border-gray-300 rounded focus:ring-primary-500'
            }),
            'email_enabled': forms.CheckboxInput(attrs={
                'class': 'w-4 h-4 text-primary-600 bg-gray-100 border-gray-300 rounded focus:ring-primary-500'
            }),
        }
        labels = {
            'phone': 'ফোন নম্বর',
            'alt_phone': 'বিকল্প ফোন',
            'gender': 'লিঙ্গ',
            'date_of_birth': 'জন্মতারিখ',
            'avatar': 'প্রোফাইল ছবি',
            'bio': 'বায়ো',
            'default_moholla': 'ডিফল্ট মহল্লা',
            'default_shop': 'ডিফল্ট দোকান',
            'address': 'ঠিকানা',
            'address_label': 'ঠিকানার লেবেল',
            'city': 'শহর',
            'postal_code': 'পোস্টাল কোড',
            'latitude': 'অক্ষাংশ (Latitude)',
            'longitude': 'দ্রাঘিমাংশ (Longitude)',
            'preferred_payment': 'পছন্দের পেমেন্ট পদ্ধতি',
            'notification_enabled': 'নোটিফিকেশন চালু রাখুন',
            'sms_enabled': 'SMS চালু রাখুন',
            'email_enabled': 'ইমেইল চালু রাখুন',
        }
    
    def clean_phone(self):
        phone = self.cleaned_data.get('phone', '')
        if phone:
            # Remove spaces and dashes
            phone = re.sub(r'[\s\-]', '', phone)
            # Validate BD phone number
            if not re.match(r'^01[3-9]\d{8}$', phone):
                raise forms.ValidationError('সঠিক ফোন নম্বর দিন (01XXXXXXXXX)')
        return phone
    
    def clean_alt_phone(self):
        alt_phone = self.cleaned_data.get('alt_phone', '')
        if alt_phone:
            # Remove spaces and dashes
            alt_phone = re.sub(r'[\s\-]', '', alt_phone)
            # Validate BD phone number
            if not re.match(r'^01[3-9]\d{8}$', alt_phone):
                raise forms.ValidationError('সঠিক ফোন নম্বর দিন (01XXXXXXXXX)')
        return alt_phone
