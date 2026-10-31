from django.urls import path
from .views import ConversationDetail, ConversationList, MessageList, OfferList, OfferResponse

urlpatterns = [
    path('', ConversationList.as_view()),
    path('<int:pk>/', ConversationDetail.as_view()),
    path('<int:conversation_id>/messages/', MessageList.as_view()),
    path('<int:conversation_id>/offers/', OfferList.as_view()),
    path('<int:conversation_id>/offers/<int:offer_id>/<str:action>/', OfferResponse.as_view()),
]
