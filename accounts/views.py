from django.shortcuts import render, redirect
from django.http import HttpResponse
from django.contrib import messages, auth
from django.contrib.auth.decorators import login_required
from django.contrib.sites.shortcuts import get_current_site
from django.template.loader import render_to_string
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMessage
from django.urls import reverse
from django.conf import settings

from .forms import RegistrationForm
from .models import Account

# --- Registration, Login, Logout, Dashboard ---------------------------------

def register(request):
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            first_name = form.cleaned_data['first_name']
            last_name = form.cleaned_data['last_name']
            phone_number = form.cleaned_data['phone_number']
            email = form.cleaned_data['email']
            password = form.cleaned_data['password']
            username = email.split('@')[0]

            user = Account.objects.create_user(
                first_name=first_name,
                last_name=last_name,
                email=email,
                username=username,
                password=password
            )
            user.phone_number = phone_number
            user.is_active = True  # enable immediately; use verification flow if preferred
            user.save()

            messages.success(request, 'Account created successfully. Please log in.')
            return redirect('accounts:login')   # redirect to login after register

    else:
        form = RegistrationForm()

    return render(request, 'register.html', {'form': form})


def login(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')

        # Try email-based authenticate (if backend supports it) or fallback to username
        user = auth.authenticate(request, email=email, password=password)
        if user is None:
            # fallback: try using username equal to email or lookup username from email
            try:
                u = Account.objects.get(email__iexact=email)
                user = auth.authenticate(request, username=u.username, password=password)
            except Account.DoesNotExist:
                user = auth.authenticate(request, username=email, password=password)

        if user is not None:
            if getattr(user, "is_active", True):
                auth.login(request, user)
                return redirect('home')
            else:
                messages.error(request, "Account is inactive.")
                return render(request, 'login.html', {'email': email})
        else:
            messages.error(request, 'Invalid credentials')
            return render(request, 'login.html', {'email': email})

    return render(request, 'login.html')


@login_required(login_url='accounts:login')
def logout(request):
    auth.logout(request)
    messages.success(request, 'You are logged out.')
    return redirect('accounts:login')


@login_required(login_url='accounts:login')
def dashboard(request):
    return render(request, 'dashboard.html')


# --- Forgot password (send reset email) ------------------------------------

def forgotpassword(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        if Account.objects.filter(email__iexact=email).exists():
            user = Account.objects.get(email__iexact=email)

            current_site = get_current_site(request)
            mail_subject = 'Reset your password'

            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)

            # build absolute url for reset confirm view
            reset_url = request.build_absolute_uri(
                reverse('accounts:resetpassword_validate', kwargs={'uidb64': uid, 'token': token})
            )

            message = render_to_string('reset_password_email.html', {
                'user': user,
                'domain': current_site.domain,
                'reset_url': reset_url,
                'uid': uid,
                'token': token,
            })

            from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', None)
            if from_email is None:
                from_email = 'noreply@' + current_site.domain

            email_message = EmailMessage(mail_subject, message, from_email, [email])
            email_message.content_subtype = 'html'  # so HTML template renders
            email_message.send(fail_silently=False)

            messages.success(request, 'Password reset email has been sent to your email.')
            return redirect('accounts:login')
        else:
            messages.error(request, 'Account with this email does not exist.')
            return redirect('accounts:forgotpassword')   # or to register

    return render(request, 'forgotpassword.html')



def reset_password_confirm(request, uidb64, token):
    
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = Account.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, Account.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        if request.method == 'POST':
            new_password = request.POST.get('password')
            confirm_password = request.POST.get('confirm_password')
            if new_password and new_password == confirm_password:
                user.set_password(new_password)
                user.save()
                messages.success(request, 'Password reset successful. You can log in now.')
                return redirect('accounts:login')
            else:
                messages.error(request, 'Passwords do not match.')
                return render(request, 'reset_password_confirm.html', {'validlink': True})
        else:
            return render(request, 'reset_password_confirm.html', {'validlink': True})
    else:
        messages.error(request, 'The reset link is invalid or has expired.')
        return render(request, 'reset_password_confirm.html', {'validlink': False})
