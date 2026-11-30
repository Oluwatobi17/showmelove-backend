from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.conf import settings

def send_custom_email(subject, context, recipient_list):
    html_message = render_to_string("forgetpassword.html", context);
    plain_message = strip_tags(html_message);

    message = EmailMultiAlternatives(subject=subject,body=plain_message,from_email=settings.EMAIL_HOST_USER,to=recipient_list);
    message.attach_alternative(html_message, "text/html");
    message.send();