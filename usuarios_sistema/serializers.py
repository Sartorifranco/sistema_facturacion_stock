# usuarios_sistema/serializers.py
from rest_framework import serializers
from .models import UsuarioSistema

class UsuarioSistemaSerializer(serializers.ModelSerializer):
    class Meta:
        model = UsuarioSistema
        fields = '__all__' # Incluye todos los campos del modelo
        # fields = ['id', 'nombre_usuario', 'rol'] # O especifica los campos que quieres exponer
        # La contraseña nunca se devuelve; el modelo la guarda hasheada al hacer save().
        extra_kwargs = {'contraseña_hash': {'write_only': True, 'style': {'input_type': 'password'}}}