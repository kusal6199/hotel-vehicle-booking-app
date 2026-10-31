from django.urls import path
from .administration import Overview, UserDetail, Users

urlpatterns = [path('overview/', Overview.as_view()), path('users/', Users.as_view()), path('users/<int:pk>/', UserDetail.as_view())]
