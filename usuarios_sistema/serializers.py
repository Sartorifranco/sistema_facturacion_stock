# usuarios_sistema/serializers.py
from rest_framework import serializers
from .models import UsuarioSistema

class UsuarioSistemaSerializer(serializers.ModelSerializer):
    # Requerida para reemplazar contraseña_hash en una fila existente.
    contraseña_actual = serializers.CharField(write_only=True, required=False, trim_whitespace=False)

    class Meta:
        model = UsuarioSistema
        fields = '__all__' # Incluye todos los campos del modelo
        # fields = ['id', 'nombre_usuario', 'rol'] # O especifica los campos que quieres exponer
        extra_kwargs = {'contraseña_hash': {'write_only': True}} # Hace que la contraseña no se muestre en las respuestas

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance is not None and 'contraseña_hash' in self.fields:
            self.fields['contraseña_hash'].required = False

    def create(self, validated_data):
        validated_data.pop('contraseña_actual', None)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        validated_data.pop('contraseña_actual', None)
        return super().update(instance, validated_data)


class LoginSerializer(serializers.Serializer):
    nombre_usuario = serializers.CharField()
    contraseña = serializers.CharField(trim_whitespace=False)
