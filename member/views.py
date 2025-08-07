from django.contrib.auth import get_user_model, login
from django.core import signing
from django.core.signing import TimestampSigner, SignatureExpired
from django.http import HttpResponseRedirect, Http404
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import FormView, DetailView

from member.forms import SignupForm, LoginForm
from member.models import UserFollowing
from utils.email import send_email
from django.urls import reverse

User = get_user_model()
class SignupView(FormView):
    template_name = 'auth/signup.html'
    form_class = SignupForm
    # success_url = reverse_lazy('signup_done')

    def form_valid(self, form):
        user = form.save()
        # 이메일 발송
        signer = TimestampSigner()
        # 암호화는 sign() 한번만 사용합니다.
        signed_user_email = signer.sign(user.email)

        url = f'{self.request.scheme}://{self.request.META["HTTP_HOST"]}/verify/?code={signed_user_email}'
        subject = '[Pystargram]이메일 인증을 완료해주세요'
        # f-string을 사용하여 message에 url을 올바르게 포함시킵니다.
        message = f'다음 링크를 클릭해주세요. <br> <a href="{url}">인증하기</a>'

        send_email(subject, message, user.email)

        return render(
            self.request,
            'auth/signup_done.html',
            {'user': user}
        )

def verify_email(request):
    code = request.GET.get('code', '')

    signer = TimestampSigner()
    try:
        # 암호화가 한번만 되었으므로, unsign()으로 한번만 풉니다.
        # 유효시간을 30분(1800초)으로 넉넉하게 설정합니다.
        email = signer.unsign(code, max_age=1800)
    except (TypeError,SignatureExpired):
        return render(request, 'auth/not_verified.html')

    user = get_object_or_404(User, email=email, is_active=False)
    user.is_active = True
    user.save()

    return redirect(reverse('main'))
    # return  render(request, 'auth/email_verified_done.html', {'user' : user})


class LoginView(FormView):
    template_name = 'auth/login.html'
    form_class = LoginForm
    success_url = reverse_lazy('main')

    def form_valid(self, form):
        user = form.user
        login(self.request, user)

        next_page = self.request.GET.get('next')
        if next_page:
            return HttpResponseRedirect(next_page)

        return HttpResponseRedirect(self.get_success_url())



class UserProfileView(DetailView):
    model = User
    template_name = 'profile/detail.html'
    slug_field = 'nickname'
    slug_url_kwarg = 'slug'
    queryset = (User.objects.all()
        .prefetch_related('post_set', 'post_set__images','following', 'followers'))
    # __로 포리너키 알아서 가져오게하기


    def get_context_data(self, **kwargs):
        data = super().get_context_data(**kwargs)
        if self.request.user.is_authenticated:
            data['is_follow'] = UserFollowing.objects.filter(
                to_user=self.request.user,
                from_user=self.request.user,
            )
        return data


class UserFollowingView(View):

    def post(self, *args, **kwargs):
        pk = kwargs.get('pk',0)
        to_user = get_object_or_404(User, pk=pk)

        if to_user == self.request.user:
            raise Http404()
        #만일 이미 팔로우가 되어있다면 팔로우 취소 => UUserFollowing row 삭제
        # 팔로우가 안 돼있다면 팔로수를 시작 => UserFollowing row 생성

        following, created = UserFollowing.objects.get_or_create(
            to_user=to_user,
            from_user=self.request.user,
        )
        if not created:
            following.delete()
        return HttpResponseRedirect(
            reverse('profile:detail', kwargs={'slug': to_user.nickname})
        )
