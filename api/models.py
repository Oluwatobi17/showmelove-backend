from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone

class User(AbstractUser):
    email = models.EmailField(unique=True);
    total_revenue = models.DecimalField(default=0.0, max_digits=15, decimal_places=2); #USD
    available_balance = models.DecimalField(default=0.0, max_digits=15, decimal_places=2); #USD
    total_revenue_ngn = models.DecimalField(default=0.0, max_digits=15, decimal_places=2); #NGN
    available_balance_ngn = models.DecimalField(default=0.0, max_digits=15, decimal_places=2); #NGN
    about_you = models.TextField(default="");
    
    def __str__(self):
        return self.email;

class Transaction(models.Model):
    TRANSACTION_TYPE = (
        ('W', 'Withdrawal'),
        ('G', 'Gift'),
    )

    STATUS_TYPE = (
        ('S', 'Success'),
        ('P', 'Pending'),
        ('F', 'Failed'),
    )

    PAYMENT_TYPE = (
        ('CRYPTO', 'CRYPTO'),
        ('PAYSTACK', 'PAYSTACK'),
        ('INTERSWITCH', 'INTERSWITCH'),
        ('REMITA', 'REMITA'),
    )

    transaction_type = models.CharField(choices=TRANSACTION_TYPE,max_length=15);
    amount = models.DecimalField(max_digits=15, decimal_places=2);
    currency = models.CharField(max_length=5,default='USD');
    status = models.CharField(choices=STATUS_TYPE,max_length=15,default='P');
    payment_method = models.CharField(choices=PAYMENT_TYPE,max_length=20);
    receiving_details = models.TextField(default="");
    narration = models.CharField(blank=True,max_length=100);
    benefactor = models.CharField(blank=False,max_length=50);
    make_secret = models.BooleanField(default=False);
    message = models.TextField(default=""); #stores wallet's network in the case of Withdraw
    date = models.DateTimeField(auto_now_add=True);
    user = models.ForeignKey(User, on_delete=models.CASCADE);

    def __str__(self):
        return self.benefactor;
