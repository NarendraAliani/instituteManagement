from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView

class CustomTokenSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)

        # Inject tenant context into the JWT token payload
        if hasattr(user, 'institute') and user.institute:
            token['institute_id'] = str(user.institute.id)
        
        token['role'] = getattr(user, 'role', 'STUDENT')

        return token

class CustomTokenView(TokenObtainPairView):
    serializer_class = CustomTokenSerializer
