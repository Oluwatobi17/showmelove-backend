from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from django.urls import path
from django.views.decorators.csrf import csrf_exempt
from . import views
from django.contrib.auth import views as auth_views

urlpatterns = [
    path("signup/", views.CreateUserView.as_view(), name="register"),
    path("token/", TokenObtainPairView.as_view(), name="get_token"),
    path("token/refresh/", TokenRefreshView.as_view(), name="refresh"),
    
    path("password-reset/", views.PasswordResetRequestView.as_view(), name="password_reset"),
    path("password-reset/confirm/", views.PasswordResetConfirmView.as_view(), name="password_reset_confirm"),
    path("lovers-transactions/", views.LoversTransactionsView.as_view(), name="get_lovers_transactions"),
    path("lovers-transactions/public/<str:username>/", views.PublicLoversTransactionsView.as_view(), name="public_lovers_transactions"),
    path("withdraw/", views.WithdrawView.as_view(), name="withdraw"),
    path("update-about/<int:pk>/", views.UpdateAboutYouView.as_view(), name="update_about"),
    path("withdrawal-history/", views.RecentWithdrawalView.as_view(), name="get_withdrawal_history"),
    path("user/<int:pk>/", views.UserInfoView.as_view(), name="get_user_information"),
    path("get-user/<str:username>/", views.UserPublicInfoView.as_view(), name="user_public_information"),
    path("changepassword/<int:pk>/", views.UpdatePasswordView.as_view(), name="update_password"),
    path("support/crypto/", views.nowpayments_ipn_webhook, name="nowpayments_ipn"),
    path("crypto/payout/<int:pk>/", views.nowpayments_payout_ipn, name="nowpayments_payout_ipn"),
    path("paystack/confirmpayment/", views.paystack_webhook, name="paystack-webhook"),
    
    # path("merge-profit/", views.MergeProfitView, name="merge_profit"),
    # path("deposit-history/", views.RecentDepositView.as_view(), name="get_deposit_history"),
    # path("deposit/gateway/", views.nowpayments_ipn_webhook, name="nowpayments_ipn"),
    # path("contactus/", views.ContactUs, name="contact_us"),
    # path("refered/", views.ReferedView.as_view(), name="get_refered"),
    
    # path("notifications/", views.NotificationView.as_view(), name="get_notifications"),
    

    # path("admin/allusers/", views.AllUsersView.as_view(), name="get_all_user_information"),
    # path("admin/withdrawals/", views.WithdrawalRequestsView.as_view(), name="withdrawal_requests"),
    # path("admin/profit-share/", views.ProfitShareView.as_view(), name="profit_share"),
    # path("admin/profit-history/", views.ProfitHistoryView.as_view(), name="profit_history"),
    # path("admin/withdrawals/service/<int:pk>/", views.ServiceWithdrawalView.as_view(), name="service_withdrawal"),
    # path("admin/user/topup/<int:pk>/", views.TopupUserView.as_view(), name="user_topup"),
    # path("admin/user/earning-status/<int:pk>/", views.EditEarningStatusView, name="edit_earning_status"),
]