from django.shortcuts import render, get_object_or_404
from rest_framework import generics, serializers
from rest_framework.permissions import IsAuthenticated, AllowAny
from .serializers import UserSerializer,PasswordResetConfirmSerializer,PasswordResetRequestSerializer,PublicUserInfoSerializer,AboutUpdateSerializer,PasswordUpdateSerializer,LoversTransactionsSerializer,WithdrawalSerializer,UserInformationSerializer,RecentTransactionsSerializer
from .models import User, Transaction
from .email_utils import send_custom_email
from rest_framework.throttling import AnonRateThrottle
from django.utils.http import urlsafe_base64_encode
from django.contrib.auth.tokens import default_token_generator
from django.utils.encoding import force_bytes
from rest_framework.views import APIView
from django.http import HttpResponse, JsonResponse, HttpResponseBadRequest, HttpResponseForbidden
from rest_framework.response import Response
from rest_framework import status
from decimal import Decimal
import os
import requests
import hmac
import hashlib
import json
import logging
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

            context = {"username": user.username, "reset_link": reset_link}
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
        return Transaction.objects.filter(user=user,transaction_type='G').order_by('-date');

class PublicLoversTransactionsView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = LoversTransactionsSerializer

    def get_queryset(self):
        user = get_object_or_404(User, username=self.kwargs.get('username'));
        return Transaction.objects.filter(user=user,transaction_type='G',status='S').order_by('-date'); #make_secret=False

class UserInfoView(generics.RetrieveAPIView):
    queryset = User.objects.all()
    permission_classes = [IsAuthenticated]
    serializer_class = UserInformationSerializer

class UserPublicInfoView(generics.RetrieveAPIView):
    queryset = User.objects.all()
    lookup_field = 'username';
    permission_classes = [AllowAny]
    serializer_class = PublicUserInfoSerializer

class WithdrawView(generics.CreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = WithdrawalSerializer
    
    def perform_create(self, serializer):
        if serializer.is_valid():
            amount = Decimal(serializer.validated_data['amount']);
            user = User.objects.get(email=self.request.user)

            if(amount<=0 or amount>user.available_balance):
                return;

            response = requests.post('https://api.nowpayments.io/v1/auth', json={
                "email": os.environ['NOWPAYMENT_EMAIL'],
                "password": os.environ['NOWPAYMENT_PASSWORD']
            },headers={
                "Content-Type": "application/json"
            },timeout=20);

            if response.status_code==200 or response.status_code==201:
                token = response.json().get('token');

                trans = Transaction.objects.create(user=user,benefactor='SML',amount=amount,receiving_details=self.request.data.get('receiving_details'),payment_method=self.request.data.get('payment_method'),message=self.request.data.get('network'),transaction_type='W',status='P');
                trans.save();

                response2 = requests.post('https://api.nowpayments.io/v1/payout', json={
                    "ipn_callback_url": "https://showmelove-backend.vercel.app/api/crypto/payout/"+trans.pk+"/",
                    "withdrawals": [{
                        "address": self.request.data.get('receiving_details'),
                        "currency": self.request.data.get('network'),
                        "fiat_amount": amount,
                        "fiat_currency": "usd",
                        "ipn_callback_url": "https://showmelove-backend.vercel.app/api/crypto/payout/"+trans.pk+"/"
                    }]
                },headers={
                    "Authorization": "Bearer "+token,
                    "x-api-key": os.environ['NOWPAYMENT_API_KEY'],
                    "Content-Type": "application/json"
                },timeout=20);

                if response2.status_code==201 or response2.status_code==200:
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

        user = get_object_or_404(User, email=self.request.user);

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
        "x-api-key": getattr(settings, 'NOWPAYMENT_API_KEY', '')
    });

    if response.status_code==201 or response.status_code==200:
        payment_details = response.json();
        data = json.loads(payment_details.get("order_description"));
        
        good_to_go = payment_details.get("payment_status")=="finished"; #payment_details.payment_status=="confirming" or payment_details.payment_status=="confirmed" or payment_details.payment_status=="sending" or 
        
        user = get_object_or_404(User, username=data['creator']);

        if good_to_go:
            # trans = Transaction.objects.create(user=user,transaction_type='G',status='S',amount=payment_details.get("outcome_amount"),payment_method="CRYPTO",narration=payment_id,benefactor=data['benefactor'],make_secret=data['make_secret'],message=data['message']);
            trans = Transaction.objects.get(narration=payment_id);
            trans.status = 'S';
            trans.save();
            
            user.total_revenue = user.total_revenue + payment_details.get("outcome_amount");
            user.available_balance = user.available_balance + payment_details.get("outcome_amount");
            user.save();
        else:
            status = 'P';
            if payment_details.get("payment_status")=="failed" or payment_details.get("payment_status")=="expired":
                status = 'F';

            if Transaction.objects.filter(narration=payment_id).exists()==False:
                trans = Transaction.objects.create(user=user,transaction_type='G',status=status,amount=payment_details.get("outcome_amount"),payment_method="CRYPTO",narration=payment_id,benefactor=data['benefactor'],make_secret=data['make_secret'],message=data['message']);
                trans.save();
            else:
                trans = Transaction.objects.get(narration=payment_id);
                trans.status = status;
                trans.save();

        return True;
    else:
        return False;

@csrf_exempt
@require_POST
def paystack_webhook(request):
    paystack_signature = request.headers.get("x-paystack-signature")
    if not paystack_signature:
        return HttpResponse(status=400)

    computed_hmac = hmac.new(
        key=settings.PAYSTACK_SECRET_KEY.encode("utf-8"),
        msg=request.body,
        digestmod=hashlib.sha512,
    ).hexdigest()

    if not hmac.compare_digest(computed_hmac, paystack_signature):
        return HttpResponse(status=401)

    try:
        payload = json.loads(request.body)
    except json.JSONDecodeError:
        return HttpResponse(status=400)

    event = payload.get("event")
    data = payload.get("data", {})
    metadata = data.get("metadata", {})

    # 3. Handle successful charges
    if event == "charge.success":
        reference = data.get("reference")
        # amount = round(int(metadata.get('custom_fields')[0].get('value')))     # In cents (for USD) or kobo (for NGN)
        amount = Decimal(data.get("amount")/100);
        # currency = data.get("currency")  # e.g., "USD"
        creator = metadata.get('custom_fields')[1].get('value')
        message = metadata.get('custom_fields')[2].get('value')
        benefactor = metadata.get('custom_fields')[3].get('value')
        make_secret = metadata.get('custom_fields')[4].get('value')

        # Fetch your order by `reference`
        user = get_object_or_404(User, username=creator);
        user.available_balance_ngn = user.available_balance_ngn + amount;
        user.total_revenue_ngn = user.total_revenue_ngn + amount;
        user.save();
        trans = Transaction.objects.create(user=user,message=message,currency='NGN',make_secret=make_secret,narration=reference,amount=amount,transaction_type='G',status='S',payment_method='PAYSTACK',benefactor=benefactor)
        trans.save();

    # 4. Always return 200 OK quickly so Paystack stops retrying
    return HttpResponse(status=200)


class UpdateAboutYouView(generics.UpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = AboutUpdateSerializer
    queryset = User.objects.all();

    def perform_update(self, serializer):
        if(serializer.is_valid==False):
            print("Got here ooo")
            raise serializers.ValidationError({
                "status": 400,
                "message": serializer.errors
            });

        serializer.save();
        return Response(
            {"detail": "Update successfully!"},
            status=status.HTTP_200_OK,
        )

logger = logging.getLogger(__name__)

def valid_signature(data, received):
    message = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    expected = hmac.new(
        settings.NOWPAYMENTS_IPN_SECRET.strip().encode(),
        message.encode(),
        hashlib.sha512,
    ).hexdigest()
    return hmac.compare_digest(expected.encode(), received.encode())

@csrf_exempt
@require_POST
def nowpayments_payout_ipn(request):
    try:
        data = json.loads(request.body)
    except ValueError:
        return HttpResponseBadRequest("Invalid JSON")

    if not isinstance(data, dict):
        return HttpResponseBadRequest("Invalid payload")

    if not valid_signature(data, request.headers.get("x-nowpayments-sig", "")):
        logger.warning("Invalid NOWPayments IPN signature")
        return HttpResponseForbidden("Invalid signature")

    status = str(data.get("status", "")).lower()

    transaction = (
        Transaction.objects.select_for_update()
        .filter(pk=str(self.kwargs.get('pk')))
        .first()
    )
    if transaction is None:
        logger.warning("Unknown payout id: %s", data.get("id"))
        return HttpResponse(status=404)

    if status=="finished":
        transaction.status = 'S';
        transaction.save();
    elif status=="failed" or status=="rejected":
        status = "F";
        user = get_object_or_404(User, email=transaction.user);
        user.available_balance = user.available_balance + transaction.amount;
        user.save();

    return HttpResponse("OK")