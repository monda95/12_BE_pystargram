from . import comment_views as views
from django.urls import path
from django.views.generic.edit import CreateView, UpdateView, DeleteView



app_name = 'comment'





urlpatterns = [
    path('create/<int:post_pk>', views.CommentCreateView.as_view(), name='create'),

]