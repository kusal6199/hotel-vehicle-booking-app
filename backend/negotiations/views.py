from rest_framework import generics, permissions, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import ConversationSerializer, CreateConversationSerializer, MessageSerializer, OfferSerializer
from .services import conversation_for, create_message, create_offer, initiate, resolve_offer, visible_conversations


class Pagination(PageNumberPagination):
    page_size = 50


class ConversationList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ConversationSerializer
    pagination_class = Pagination

    def get_queryset(self):
        return visible_conversations(self.request.user).select_related('booking__customer', 'booking__vehicle', 'owner').order_by('-id')

    def post(self, request):
        form = CreateConversationSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        conversation = initiate(request.user, form.validated_data['booking_id'])
        return Response(ConversationSerializer(conversation).data, status=status.HTTP_200_OK)


class ConversationDetail(generics.RetrieveAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ConversationSerializer

    def get_queryset(self):
        return visible_conversations(self.request.user).select_related('booking__customer', 'booking__vehicle', 'owner')


class MessageList(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = MessageSerializer
    pagination_class = Pagination

    def get_queryset(self):
        return conversation_for(self.request.user, self.kwargs['conversation_id']).messages.select_related('sender').order_by('-id')

    def perform_create(self, serializer):
        obj = create_message(self.request.user, self.kwargs['conversation_id'], serializer.validated_data['text'])
        serializer.instance = obj


class OfferList(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = OfferSerializer
    pagination_class = Pagination

    def get_queryset(self):
        return conversation_for(self.request.user, self.kwargs['conversation_id']).offers.select_related('sender').order_by('-id')

    def perform_create(self, serializer):
        obj = create_offer(self.request.user, self.kwargs['conversation_id'], serializer.validated_data['amount'])
        serializer.instance = obj


class OfferResponse(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, conversation_id, offer_id, action):
        from rest_framework.exceptions import NotFound
        if action not in ('accept', 'reject'):
            raise NotFound('Action not found.')
        offer = resolve_offer(request.user, conversation_id, offer_id, action == 'accept')
        return Response(OfferSerializer(offer).data)
