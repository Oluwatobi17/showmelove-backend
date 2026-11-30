from django.shortcuts import render, get_object_or_404
from rest_framework import generics, serializers
from rest_framework.permissions import IsAuthenticated, AllowAny
from .serializers import UserSerializer,PasswordUpdateSerializer,LoversTransactionsSerializer,WithdrawalSerializer,UserInformationSerializer,RecentTransactionsSerializer
from .models import User, Transaction
from .email_utils import send_custom_email
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from django.http import HttpResponse, JsonResponse
from decimal import Decimal
import requests
import hmac
import hashlib
import json
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

class CreateUserView(generics.CreateAPIView):
    queryset = User.objects.all()
    permission_classes = [AllowAny]
    serializer_class = UserSerializer

class PasswordResetThrottle(AnonRateThrottle):
    scope = "password_reset"

class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [PasswordResetThrottle]

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]

        user = User.objects.filter(email__iexact=email, is_active=True).first()

        if user:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            reset_link = f"{settings.FRONTEND_URL}/reset-password?uid={uid}&token={token}"

            context = {"first_name": user.first_name, "reset_link": reset_link}
            send_custom_email("Show Me Love: Forgot Password",context, [email]);

        # Same response whether or not the email exists (prevents account enumeration)
        return Response(
            {"detail": "If an account with that email exists, a reset link has been sent."},
            status=status.HTTP_200_OK,
        )


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {"detail": "Password has been reset successfully."},
            status=status.HTTP_200_OK,
        )

class LoversTransactionsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = LoversTransactionsSerializer

    def get_queryset(self):
        user = self.request.user;
        return Transaction.objects.filter(user=user,transaction_type='G',status='S').order_by('-date');

class PublicLoversTransactionsView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = LoversTransactionsSerializer

    def get_queryset(self):
        user = self.request.user;
        return Transaction.objects.filter(user=user,transaction_type='G',status='S',make_secret=False).order_by('-date');

class UserInfoView(generics.RetrieveAPIView):
    queryset = User.objects.all()
    permission_classes = [IsAuthenticated]
    serializer_class = UserInformationSerializer

class WithdrawView(generics.CreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = WithdrawalSerializer
    
    def perform_create(self, serializer):
        if serializer.is_valid():
            amount = Decimal(serializer.validated_data['amount']);
            user = User.objects.get(username=self.request.user)

            if(amount<=0 or amount>user.available_balance):
                return;

            serializer.save(user=self.request.user, transaction_type='W',status='P');
            
            user.available_balance = user.available_balance - amount;
            user.save();

class RecentWithdrawalView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = RecentTransactionsSerializer

    def get_queryset(self):
        user = self.request.user;
        return Transaction.objects.filter(user=user,transaction_type='W').order_by('-date');

class UpdatePasswordView(generics.UpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = PasswordUpdateSerializer
    queryset = User.objects.all();

    def perform_update(self, serializer):
        if(serializer.is_valid==False):
            raise serializers.ValidationError({
                "status": 400,
                "message": serializer.errors
            });

        user = get_object_or_404(User, username=self.request.user);

        if(user.check_password(serializer.validated_data['old_password'])):
            user.set_password(serializer.validated_data['new_password']);
            user.save();
        else:
            raise serializers.ValidationError({
                "status": 400,
                "message": "Invalid Password"
            })

def verify_nowpayments_signature(payload_dict, signature_header, ipn_secret):
    if not signature_header or not ipn_secret:
        return False

    sorted_payload = json.dumps(payload_dict, separators=(',', ':'), sort_keys=True)

    expected_signature = hmac.new(
        ipn_secret.encode('utf-8'),
        sorted_payload.encode('utf-8'),
        hashlib.sha512
    ).hexdigest()

    return hmac.compare_digest(expected_signature, signature_header)


@csrf_exempt
@require_POST
def nowpayments_ipn_webhook(request):
    signature = request.headers.get('x-nowpayments-sig')

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    ipn_secret = getattr(settings, 'NOWPAYMENTS_IPN_SECRET', '')
    if not verify_nowpayments_signature(data, signature, ipn_secret):
        return JsonResponse({'error': 'Invalid signature'}, status=403)

    payment_status = data.get('payment_status')
    order_id = data.get('order_id')
    payment_id = data.get('payment_id')

    UpdateDeposit(payment_id);

    # Always return a 200 OK so NOWPayments knows you received the webhook
    return HttpResponse(status=200);

def UpdateDeposit(payment_id):
    response = requests.get('https://api.nowpayments.io/v1/payment/{}'.format(payment_id), headers={
        "x-api-key": getattr(settings, 'NOWPAYMENTS_IPN_SECRET', '')
    });

    if response.status_code==201 or response.status_code==200:
        payment_details = response.json();
        
        good_to_go = payment_details.get("payment_status")=="finished"; #payment_details.payment_status=="confirming" or payment_details.payment_status=="confirmed" or payment_details.payment_status=="sending" or 
        pay_type = "BTC";
        # if payment_details.get("pay_currency")=="usdterc20": pay_type = "ERC20";
        # elif payment_details.get("pay_currency")=="usdttrc20": pay_type = "TRC20";

        user = get_object_or_404(User, email=payment_details.get("order_description"));

        if good_to_go:
            if Transaction.objects.filter(narration=payment_details.get("order_description")).exists()==False:
                trans = Transaction.objects.create(user=user,transaction_type='D',status='S',amount=payment_details.get("pay_amount"),payment_method=pay_type,receiving_wallet=payment_details.get("pay_address"),narration=payment_details.get("order_description"));
                trans.save();
            else:
                trans = get_object_or_404(Transaction, narration=payment_details.get("order_description"));
                trans.status = 'S';
                trans.save();

            no_of_trans = len(Transaction.objects.filter(status='S',transaction_type='D',user=user));
            if no_of_trans==0: # In-case this is the user's first deposit
                user.earning_status = True;

            user.available_balance = user.available_balance + payment_details.get("pay_amount");
            user.portfolio_value = user.portfolio_value + payment_details.get("pay_amount");
            user.save();
        else:
            status = 'P';
            if payment_details.get("payment_status")=="failed" or payment_details.get("payment_status")=="expired":
                status = 'F';

            if Transaction.objects.filter(narration=payment_details.get("order_description")).exists()==False:
                trans = Transaction.objects.create(user=user,transaction_type='D',status=status,amount=payment_details.get("pay_amount"),payment_method=pay_type,receiving_wallet=payment_details.get("pay_address"),narration=payment_details.get("order_description"));
                trans.save();
            else:
                trans = Transaction.objects.get(narration=payment_details.get("order_description"));
                trans.status = status;
                trans.save();

        return True;
    else:
        return False;