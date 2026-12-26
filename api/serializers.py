from rest_framework import serializers
from .models import User, Transaction
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode

User = get_user_model()

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["email", "username", "password", "about_you"]
        extra_kwargs = {"password": {"write_only": True}}

    def create(self, validated_data):
        user = User.objects.create_user(**validated_data);
        return user

class LoversTransactionsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields = ["id","transaction_type","make_secret","amount","date","status","payment_method","benefactor","message"]

class WithdrawalSerializer(serializers.ModelSerializer):
    network = serializers.CharField(required=True,write_only=True);

    class Meta:
        model = Transaction
        fields = ["amount","payment_method","receiving_details", "network"]

class RecentTransactionsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields = ["id","transaction_type", "amount", "date", "status", "payment_method", "user","receiving_details","message"]

class UserInformationSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id","username","email","first_name","last_name","total_revenue","available_balance","about_you"]
        extra_kwargs = {"email": {"read_only": True},"username": {"read_only": True},"first_name": {"read_only": True},"last_name": {"read_only": True},"available_balance": {"read_only": True}, "total_revenue": {"read_only": True}}

class PublicUserInfoSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["username","about_you"]
        extra_kwargs = {"about_you": {"read_only": True},"username": {"read_only": True}}

class PasswordUpdateSerializer(serializers.ModelSerializer):
    old_password = serializers.CharField(required=True, write_only=True)
    new_password = serializers.CharField(required=True, write_only=True, validators=[validate_password])

    class Meta:
        model = User
        fields = ["old_password", "new_password"]
        extra_kwargs = {"password": {"write_only": True}}
    
class AboutUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["about_you"]

# class ProfitHistorySerializer(serializers.ModelSerializer):
#     class Meta:
#         model = Transaction
#         fields = ["date", "narration"]

# class DepositSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = Transaction
#         fields = ["narration", "receiving_wallet"]

# class NotificationSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = Notification
#         fields = ["message", "date", "status"]

# class TopUpSerializer(serializers.ModelSerializer):
#     amount = serializers.DecimalField(required=True,max_digits=15, decimal_places=2, write_only=True);
#     passcode = serializers.CharField(required=True, write_only=True);

#     class Meta:
#         model = User
#         fields = ["email", "amount", "passcode"]

# class ReferedSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = User
#         fields = ["first_name","last_name","date_joined", "earning_status"]
#         extra_kwargs = {"first_name": {"read_only": True},"last_name": {"read_only": True},"date_joined": {"read_only": True},"earning_status": {"read_only": True},}

# class PasswordResetRequestSerializer(serializers.Serializer):
#     email = serializers.EmailField()

# class PasswordResetConfirmSerializer(serializers.Serializer):
#     uid = serializers.CharField()
#     token = serializers.CharField()
#     new_password = serializers.CharField(write_only=True)
#     confirm_password = serializers.CharField(write_only=True)

#     def validate(self, attrs):
#         if attrs["new_password"] != attrs["confirm_password"]:
#             raise serializers.ValidationError(
#                 {"confirm_password": "Passwords do not match."}
#             )

#         try:
#             user_id = force_str(urlsafe_base64_decode(attrs["uid"]))
#             user = User.objects.get(pk=user_id)
#         except (TypeError, ValueError, OverflowError, User.DoesNotExist):
#             raise serializers.ValidationError({"uid": "Invalid reset link."})

#         if not default_token_generator.check_token(user, attrs["token"]):
#             raise serializers.ValidationError(
#                 {"token": "Reset link is invalid or has expired."}
#             )

#         # Runs Django's AUTH_PASSWORD_VALIDATORS
#         validate_password(attrs["new_password"], user)

#         attrs["user"] = user
#         return attrs

#     def save(self):
#         user = self.validated_data["user"]
#         user.set_password(self.validated_data["new_password"])
#         user.save()
#         return user

# class WithdrawalRequestSerializer(serializers.ModelSerializer):
#     user = UserInformationSerializer(read_only=True);

#     class Meta:
#         model = Transaction
#         fields = ["user", "date", "amount", "status", "id"]

# class ProfitShareSerializer(serializers.ModelSerializer):
#     passcode = serializers.CharField(required=True, write_only=True);
#     interest = serializers.CharField(required=True, write_only=True);
#     drawdown = serializers.CharField(required=True, write_only=True);

#     class Meta:
#         model = Transaction
#         fields = ["passcode", "interest", "drawdown"]
#         # fields = ["transaction_type", "amount", "status", "payment_method", "user","narration"]