# usuarios_sistema/serializers.py
from rest_framework import serializers
from .models import UsuarioSistema

class UsuarioSistemaSerializer(serializers.ModelSerializer):
    class Meta:
        model = UsuarioSistema
        fields = '__all__' # Incluye todos los campos del modelo
        # fields = ['id', 'nombre_usuario', 'rol'] # O especifica los campos que quieres exponer
        extra_kwargs = {'contraseña_hash': {'write_only': True}} # Hace que la contraseña no se muestre en las respuestas