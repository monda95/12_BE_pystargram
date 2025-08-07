



from urllib.parse import urlencode
from django.contrib.auth.models import BaseUserManager
import requests
from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.core import signing
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.crypto import get_random_string
from django.views.generic import RedirectView

from member.forms import NicknameForm

User = get_user_model()

NAVER_CALLBACK_URL = '/oauth/naver/callback/'
NAVER_STATE = 'naver_login'
NAVER_LOGIN_URL = 'https://nid.naver.com/oauth2.0/authorize'
NAVER_TOKEN_URL = 'https://nid.naver.com/oauth2.0/token'
NAVER_PROFILE_URL = 'https://openapi.naver.com/v1/nid/me'


GITHUB_CALLBACK_URL = '/oauth/github/callback/'
GITHUB_STATE = 'github_login'
GITHUB_LOGIN_URL = 'https://github.com/login/oauth/authorize'
GITHUB_TOKEN_URL = 'https://github.com/login/oauth/access_token'
GITHUB_PROFILE_URL = 'https://api.github.com/user'

class NaverLoginRedirectView(RedirectView):
    def get_redirect_url(self, *args, **kwargs):
        domain = self.request.scheme + '://' + self.request.get_host()
        callback_url = domain + NAVER_CALLBACK_URL
        state = signing.dumps(NAVER_STATE)

        params = {
            'response_type': 'code',
            'client_id': settings.NAVER_CLIENT_ID,
            'redirect_uri': callback_url,
            'state': state,
        }

        return f'{NAVER_LOGIN_URL}?{urlencode(params)}'


def naver_callback(request):
    code = request.GET.get('code')
    state = request.GET.get('state')

    if not code or not state:
        raise Http404()

    try:
        original_state = signing.loads(state)
    except signing.BadSignature:
        raise Http404()

    if original_state != NAVER_STATE:
        raise Http404()

    access_token = get_naver_access_token(code, state)
    if not access_token:
        raise Http404()

    profile = get_naver_profile(access_token)
    if not profile:
        raise Http404()

    email = profile.get('email')
    if not email:
        raise Http404()

    user = User.objects.filter(email=email).first()

    if user:
        if not user.is_active:
            user.is_active = True
            user.save()

        login(request, user)
        return redirect('main')

    return redirect(
        reverse('oauth:nickname') + f'?access_token={access_token}'
    )

class GithubLoginRedirectView(RedirectView):

    def get_redirect_url(self, *args, **kwargs):
        domain = self.request.scheme + '://' + self.request.get_host()
        callback_url = domain + GITHUB_CALLBACK_URL
        state = signing.dumps(GITHUB_STATE)

        params = {
            'client_id': settings.GITHUB_CLIENT_ID,
            'redirect_uri': callback_url,
            'state': state,
        }

        return f'{GITHUB_LOGIN_URL}?{urlencode(params)}'

def github_callback(request):
    code = request.GET.get('code')
    state = request.GET.get('state')

    if GITHUB_STATE != signing.loads(state):
        raise Http404

    access_token = get_github_access_token(code, state)
    profile = get_github_profile(access_token)

    email = profile.get('email')

    user = User.objects.filter(email=email).first()

    if user:
        if not user.is_active:
            user.is_active = True
            user.save()

        login(request, user)
        return redirect('main')

    return redirect(
        reverse('oauth:nickname') + f'?access_token={access_token}&provider=github'
    )

def get_github_primary_email(access_token):
    headers = {'Authorization': f'token {access_token}'}
    response = requests.get('https://api.github.com/user/emails', headers=headers)
    if response.status_code != 200:
        return None
    emails = response.json()
    for email_obj in emails:
        if email_obj.get('primary') and email_obj.get('verified'):
            return email_obj.get('email')
    return None

def oauth_nickname(request):
    access_token = request.GET.get('access_token')
    provider = request.GET.get('provider')

    if not access_token or not provider:
        return redirect('login')

    form = NicknameForm(request.POST or None)
    error_message = None

    if form.is_valid():
        user = form.save(commit=False)

        if provider == 'naver':
            profile = get_naver_profile(access_token)
            email = profile.get('email')

        elif provider == 'github':
            profile = get_github_profile(access_token)
            email = profile.get('email')

            if not email:
                email = get_github_primary_email(access_token)

        else:
            raise Http404()

        if not email:
            error_message = '이메일 정보를 가져올 수 없습니다.'

        elif User.objects.filter(email=email).exists():
            error_message = '이미 존재하는 이메일입니다.'

        if error_message:
            # 에러 메시지와 함께 폼 다시 렌더링
            return render(request, 'auth/nickname.html', {'form': form, 'error': error_message})

        user.email = email
        user.is_active = True
        user.set_password(get_random_string(length=12))
        user.save()

        login(request, user)
        return redirect('main')

    return render(request, 'auth/nickname.html', {'form': form})





def get_naver_access_token(code, state):
    params = {
        'grant_type': 'authorization_code',
        'client_id': settings.NAVER_CLIENT_ID,
        'client_secret': settings.NAVER_CLIENT_SECRET,  # 오탈자 수정됨
        'code': code,
        'state': state,
    }

    response = requests.get(NAVER_TOKEN_URL, params=params)
    if response.status_code != 200:
        return None

    try:
        result = response.json()
    except ValueError:
        return None

    return result.get('access_token')


def get_naver_profile(access_token):
    headers = {
        'Authorization': f'Bearer {access_token}'
    }

    response = requests.get(NAVER_PROFILE_URL, headers=headers)
    if response.status_code != 200:
        return None

    try:
        result = response.json()
        return result.get('response')
    except ValueError:
        return None


def get_github_access_token(code, state):
    headers = {'Accept': 'application/json'}  # GitHub 권장
    data = {
        'client_id': settings.GITHUB_CLIENT_ID,
        'client_secret': settings.GITHUB_CLIENT_SECRET,
        'code': code,
        'state': state,
    }


    response = requests.post(GITHUB_TOKEN_URL, data=data, headers=headers)
    if response.status_code != 200:
        return None

    try:
        result = response.json()
    except ValueError:
        return None

    return result.get('access_token')


def get_github_profile(access_token):
    headers = {
        'Authorization': f'Bearer {access_token}'
    }

    response = requests.get(GITHUB_PROFILE_URL, headers=headers)
    if response.status_code != 200:
        return None

    result = response.json()
    if not result.get('email'):
        result['email'] = f'{result["login"]}@id.github.com'

    return result

